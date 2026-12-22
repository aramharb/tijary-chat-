"""Reads Arabic PDF pages by the position of each printed letter.

pdftotext returns some Arabic PDFs with words cut, brackets reversed or marks in
the wrong place. Here every line is rebuilt from the coordinates of its
letters: sorted right to left, numbers kept left to right, a space wherever the
page shows one. No word is ever changed.

The Commercial Code PDF carries no usable character codes, but its embedded
fonts name each letter shape (afii62766 = medial ta). Those names are mapped to
characters by [glyph_char], so the text is decoded, not guessed.

Needs PyMuPDF, and fontTools for the Commercial Code.
"""
import io
import re
import unicodedata
from dataclasses import dataclass, field

import pymupdf

pymupdf.TOOLS.set_subset_fontnames(True)

# Private-use codes of the Official Journal's fonts (checked on the page images).
PRIVATE = {0xE825: "\u0651", 0xE821: "\u064f", 0xE820: "\u064e", 0xE828: "\u0651\u064e",
           0xE829: "\u0651\u064f", 0xF0B7: "•", 0xF0A7: "•", 0xF0FC: "•", 0xF025: "•"}
# List marks and numbers that decree 2018-417 prints as small pictures, by the
# digest of the picture (all eight checked on the page images).
PICTURES = {"5ba71359ca527a1fb9139cc2445518cc": "-", "ff89ce822b84fa496e2c05fc18b31303": "-",
            "a311ac5e56321d1ca43c5896e084b15d": "-", "027c689b66dbd497605c1baed8d22a83": "-",
            "9626d0fa15d4c45ebf74d77ebd77a6fa": "•", "9e0f84202cdbcac003d96ea5ef5d3d38": "3",
            "b60d567baa1f6eefe98d64b2a404e5cb": "101", "edcc70e4479b851535c2b70c8b986214": "102"}
MIRROR = str.maketrans("()[]«»{}", ")(][»«}{")
NO_SHADDA = set("ةءاأإآىئؤ .،؛:()\"-0123456789")  # a shadda drawn over these belongs to a neighbour
_LTR = re.compile(r"[0-9A-Za-z\u00c0-\u024f%]")
_JOIN = re.compile(r"[.,/:'’&@_°+-]")


@dataclass
class Glyph:
    x0: float
    x1: float
    y: float
    text: str
    size: float
    font: str
    mark: bool = False


@dataclass
class Line:
    y: float
    x0: float
    x1: float
    text: str
    size: float
    font: str
    page: int = 0
    glyphs: list = field(default_factory=list, repr=False)


# Arabic letter shapes named by AFII number, in the order of the fonts used.
_ISOLATED = dict(zip(range(57409, 57435), "ءآأؤإئابةتثجحخدذرزسشصضطظعغ"))
_ISOLATED |= dict(zip(range(57441, 57447), "فقكلمن"))
_ISOLATED |= {57447: "ه", 57448: "و", 57449: "ى", 57450: "ي", 57470: "ه", 57440: "\u0640",
              57388: "،", 57403: "؛", 57407: "؟", 57451: "\u064b", 57452: "\u064c", 57453: "\u064d",
              57454: "\u064e", 57455: "\u064f", 57456: "\u0650", 57457: "\u0651", 57458: "\u0652",
              52400: "آ", 57410: "ك"}  # these fonts use 52400 for آ and 57410 for initial kaf
_FORMS = dict(zip(range(62753, 62761), "آأؤإئئئا"))
_n = 62761
for _letter, _count in [("ب", 3), ("ة", 1), ("ت", 3), ("ث", 3), ("ج", 3), ("ح", 3), ("خ", 3), ("د", 1),
                        ("ذ", 1), ("ر", 1), ("ز", 1), ("س", 3), ("ش", 3), ("ص", 3), ("ض", 3), ("ط", 3),
                        ("ظ", 3), ("ع", 3), ("غ", 3), ("ف", 3), ("ق", 3), ("ك", 3), ("ل", 3), ("م", 3),
                        ("ن", 3), ("ه", 3), ("و", 1), ("ى", 1), ("ي", 3), ("لآ", 2), ("لأ", 2), ("لإ", 2),
                        ("لا", 2)]:
    for _ in range(_count):
        _FORMS[_n] = _letter
        _n += 1
assert _n == 62842


# Letter shapes named in words (title pages only).
_NAMED = {"arabicalef": "ا", "aleffinal": "ا", "jeemmedial": "ج", "laminitial": "ل", "lammedial": "ل",
          "meemmedial": "م", "reh": "ر", "tatweel": "\u0640", "tehmarbutafinal": "ة", "tehmedial": "ت",
          "yehinitial": "ي", "circle4": "•"}


def glyph_char(name: str) -> str | None:
    """The character a glyph name stands for, or None when unknown."""
    if name in _NAMED:
        return _NAMED[name]
    if m := re.match(r"afii(\d+)", name):
        n = int(m[1])
        return _ISOLATED.get(n) or _FORMS.get(n)
    from fontTools import agl
    return agl.toUnicode(name) or None


def glyph_names(doc) -> dict[tuple[str, int], str]:
    """(font, glyph number) -> glyph name for each embedded CFF font."""
    from fontTools.cffLib import CFFFontSet
    names: dict[tuple[str, int], str] = {}
    seen = set()
    for page in doc:
        for f in page.get_fonts(full=True):
            if f[0] in seen or f[1] != "cff":
                continue
            seen.add(f[0])
            cff = CFFFontSet()
            cff.decompile(io.BytesIO(doc.extract_font(f[0])[3]), None)
            try:
                charset = cff[0].charset
            except AttributeError:  # a font that only holds the space
                continue
            for gid, name in enumerate(charset):
                names[(f[3], gid)] = name
    return names


def _is_mark(text: str) -> bool:
    return bool(text) and all(unicodedata.category(c) == "Mn" for c in text)


def glyphs(page, names: dict | None = None) -> list[Glyph]:
    out: list[Glyph] = []
    for span in page.get_texttrace():
        if abs(span["dir"][0] - 1) > 0.01:
            continue  # the slanted watermark
        for ucs, gid, origin, box in span["chars"]:
            if names is not None and (span["font"], gid) in names:
                name = names[(span["font"], gid)]
                text = " " if name == "space" else glyph_char(name)
                if text is None:
                    raise ValueError(f"unknown glyph {name} on page {page.number + 1}")
            elif names is not None and ucs != 32:
                raise ValueError(f"undecoded letter on page {page.number + 1}")
            elif ucs in PRIVATE:
                text = PRIVATE[ucs]
            elif ucs == 0x336:
                text = "-"  # the dash used as a list mark
            else:
                text = unicodedata.normalize("NFKC", chr(ucs))
                if 0xFC5E <= ucs <= 0xFC63 or 0xFE70 <= ucs <= 0xFE7F:
                    text = text.strip()
                if 0xE000 <= ucs <= 0xF8FF:
                    raise ValueError(f"unknown code {ucs:x} on page {page.number + 1}")
            if gid == -1 and out:  # second letter of a lam-alef
                out[-1].text += text
                continue
            out.append(Glyph(origin[0], box[2], origin[1], text, span["size"], span["font"],
                             _is_mark(text)))
    for image in page.get_image_info(hashes=True):
        x0, _, x1, y1 = image["bbox"]
        if text := PICTURES.get(image["digest"].hex()):
            out.append(Glyph(x0, x1, y1 - 4, text, 9, "picture"))
        elif x1 - x0 < 20:
            raise ValueError(f"unknown small picture on page {page.number + 1}")
    return out


def _line(items: list[Glyph], page: int, gap: float, mirror: bool = True) -> Line | None:
    letters = sorted((g for g in items if not g.mark and g.text.strip("\u0640 \u00a0")
                      and g.text != "\u0640"), key=lambda g: (g.x0 + g.x1))
    if not letters:
        return None
    # False bold: the same letter printed twice, a fraction of a point apart.
    letters = [g for i, g in enumerate(letters)
               if not any(h.text == g.text and abs(h.x0 - g.x0) < 0.12 * g.size and abs(h.y - g.y) < 1
                          for h in letters[max(0, i - 3):i])]
    # A kashida inside a word is dropped; one standing alone is a dash.
    dashes = []
    for g in sorted((g for g in items if g.text == "\u0640"), key=lambda g: g.x0):
        if dashes and g.x0 - dashes[-1].x1 < 1:
            dashes[-1] = Glyph(dashes[-1].x0, g.x1, g.y, "\u0640", g.size, g.font)
        else:
            dashes.append(Glyph(g.x0, g.x1, g.y, "\u0640", g.size, g.font))
    for g in dashes:
        right = min((h.x0 - g.x1 for h in letters if h.x0 + h.x1 > g.x0 + g.x1), default=99)
        left = min((g.x0 - h.x1 for h in letters if h.x0 + h.x1 < g.x0 + g.x1), default=99)
        if min(right, left) > 0.1 * g.size or (max(right, left) > 0.1 * g.size and right > 0.1 * g.size):
            g.text = "-"
    marks = [g for g in items if g.mark]
    body = sorted(letters + dashes, key=lambda g: g.x0 + g.x1)
    text = {id(g): g.text for g in body}
    for m in sorted(marks, key=lambda g: g.x0):
        at = (m.x0 + m.x1) / 2
        carriers = [g for g in letters if g.text not in NO_SHADDA] if "\u0651" in m.text else letters
        if m.x1 - m.x0 < 0.2:  # a mark without width starts where its letter ends
            carriers = [g for g in carriers if abs(g.x0 - m.x0) <= 0.3] or carriers
        near = min(carriers or letters, key=lambda g: max(g.x0 - at, at - g.x1, 0) * 10 + abs((g.x0 + g.x1) / 2 - at) / 10)
        text[id(near)] += m.text
    # (text, is left-to-right) for each glyph or space, from right to left
    cells: list[tuple[str, bool]] = []
    size = max(g.size for g in letters)
    prev = None
    for g in reversed(body):
        if prev is not None and prev.x0 - g.x1 > gap * size:
            cells.append((" ", False))
        t = text[id(g)]
        cells.append((t, bool(_LTR.search(t))))
        prev = g
    out: list[str] = []
    i = 0
    while i < len(cells):
        if not cells[i][1]:
            out.append(cells[i][0].translate(MIRROR) if mirror else cells[i][0])
            i += 1
            continue
        j = i + 1  # end of the left-to-right run
        k = j
        while k < len(cells):
            if cells[k][1]:
                j = k + 1
                k += 1
            elif _JOIN.fullmatch(cells[k][0]) or (
                    cells[k][0] == " " and re.search("[A-Za-z]", cells[k - 1][0])
                    and k + 1 < len(cells) and re.search("[A-Za-z]", cells[k + 1][0])):
                k += 1
            else:
                break
        out.extend(c for c, _ in reversed(cells[i:j]))
        i = j
    s = "".join(out).replace("\u0640", "").replace("\u00ad", "")
    s = re.sub(r"\s+", " ", s).strip()
    if not s:
        return None
    ys = sorted(g.y for g in letters)
    return Line(ys[len(ys) // 2], min(g.x0 for g in letters), max(g.x1 for g in letters), s, size,
                max({g.font for g in letters}, key=lambda f: sum(g.font == f for g in letters)),
                page, letters)


def lines(items: list[Glyph], page: int = 0, gap: float = 0.13, step: float = 4.0,
          mirror: bool = True) -> list[Line]:
    """Groups glyphs into lines by their baseline, top to bottom.

    [mirror] is for PDFs that store the bracket shape printed on the page; Word
    exports store the logical bracket and need none.
    """
    rows: list[list[Glyph]] = []
    for g in sorted((g for g in items if g.text.strip()), key=lambda g: g.y):
        if rows and g.y - rows[-1][-1].y <= step and g.y - rows[-1][0].y <= step * 1.6:
            rows[-1].append(g)
        else:
            rows.append([g])
    return [l for r in rows if (l := _line(r, page, gap, mirror))]


def inside(items: list[Glyph], x0: float, x1: float, y0: float = 0, y1: float = 1e9) -> list[Glyph]:
    return [g for g in items if x0 <= (g.x0 + g.x1) / 2 < x1 and y0 <= g.y < y1]
