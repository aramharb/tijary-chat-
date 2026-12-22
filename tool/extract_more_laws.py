"""Makes data/sources/*.txt for the laws added after the first three.

Reads the official PDFs with tool/pdf_layout.py, puts each article back
together, and merges the amendments whose text is known, word for word from the
amending text. It never writes law text of its own: every line comes from a PDF.

    python tool/extract_more_laws.py <folder with the PDFs>

Output format (read by tool/build_laws.py): see that file. A "~" line names the
amending text, a "!" line gives the key of a note the app shows.
"""
import re
import sys
from collections import OrderedDict
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pdf_layout import Line, glyph_names, glyphs, inside, lines  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "data" / "sources"

ORD = ("الأوّ?ل|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع|العاشر|الحادي عشر|"
       "الثاني عشر|الثالث عشر")
HEAD = re.compile(rf"^(الكتاب|العنوان|الباب|الفرع|القسم)\s+({ORD})(?!\s+عشر)(?=$|\s|:)\s*[–:-]?\s*(.*)$")
SUFFIX = r"(?:مُ?كرّ?ر|ثالثا|رابعا|خامسا|سادسا|سابعا|ثامنا)(?: مُ?كرّ?ر)?"
ARTICLE = re.compile(rf"^ا?لفصل\s*(\d+|الأوّ?ل)(?:\s+\(?({SUFFIX})\)?)?(?=[\s.:(–-]|$)\s*(.*)$")
MARKER = re.compile(r"^(?:[-–−•٭*]|\d{1,2}\s?[).-](?!\d)|[أ-ي]\s?[).-](?=\s|$)|\([أ-ي]\)|[IVX]+\s?[.)-]|أوّ?لا\s?:|ثانيا?ً?ا?\s?:)")
VERB = r"(?:نقّ?ح|أضيف|اضيف|ألغي|الغي|عوّ?ض|تمّ?م)"
NOTE = re.compile(rf"\s*\((?=[^()]{{0,3}}{VERB})((?:[^()]|\([^()]*\))*)\)\.?")


def clean(t: str) -> str:
    t = re.sub(r"\s+([،؛.:])", r"\1", t)
    t = re.sub(r"\(\s+", "(", re.sub(r"\s+\)", ")", t))
    return re.sub(r"\s{2,}", " ", t).strip()


def first_word_width(l: Line) -> float:
    gs = sorted(l.glyphs, key=lambda g: -g.x1)
    left = gs[0].x0
    for g in gs[1:]:
        if left - g.x1 > 0.13 * l.size:
            break
        left = min(left, g.x0)
    return l.x1 - left


def paragraphs(ls: list[Line], left: float, right: float) -> list[str]:
    """Joins printed lines into paragraphs from the page's own layout: an
    indented line, a wider gap, a list mark, or a line that stopped before the
    margin although the next word would have fitted."""
    out: list[str] = []
    prev = None
    pitches = sorted(b.y - a.y for a, b in zip(ls, ls[1:]) if a.page == b.page and 5 < b.y - a.y < 30)
    pitch = pitches[len(pitches) // 4] if pitches else 14
    for l in ls:
        new = prev is None or bool(MARKER.match(l.text))
        if not new:
            room = prev.x0 - left > first_word_width(l) + 3
            # A ragged line in the middle of a sentence is not the end of one.
            new = room and (re.search(r"[.:؛،]\)?$", prev.text) is not None 
                            or (abs(l.x1 - prev.x1) > 5 and right - l.x1 > 5))
            if prev.page == l.page:
                new = new or l.y - prev.y > pitch * 1.3 or (l.x1 < right - 8 and prev.x1 > right - 5)
            if l.x1 < right - 8 and re.search(r"[.:؛]$", prev.text):
                new = True
        out.append(l.text) if new else out.__setitem__(-1, out[-1] + " " + l.text)
        prev = l
    return out


class Article:
    def __init__(self, label: str, heads: list):
        self.label, self.heads = label, heads
        self.lines: list[Line] = []
        self.paras: list[str] = []
        self.amended: list[str] = []
        self.notes: list[str] = []
        self.footnotes: list[str] = []
        self.pages: set[int] = set()
        self.refs: list[tuple[int, str]] = []  # footnote marks: (page, number)
        self.repealed = False


def label_of(num: str, suffix: str | None) -> str:
    n = num if num.isdigit() else "1"
    suffix = re.sub("[\u064b-\u0652]", "", suffix or "")
    return f"الفصل {n}" + (f" {suffix}" if suffix else "")


def number_of(label: str) -> int:
    return int(re.search(r"\d+", label)[0])


def split_articles(ls: list[Line], left: float, right: float, expect: int = 1,
                   heading_size: float = 0, indented: bool = False) -> "OrderedDict[str, Article]":
    """Cuts lines into articles, keeping the headings above each one."""
    arts: OrderedDict[str, Article] = OrderedDict()
    heads: list[list] = []  # [kind, ordinal, title]
    title_open = False
    current = None
    for l in ls:
        centred = l.x0 - left > 25 and right - l.x1 > 25 and abs((l.x0 + l.x1) - (left + right)) < 24
        h = HEAD.match(l.text)
        if h and (centred or h[3] == "" or l.size > heading_size > 0) and len(l.text) < 130:
            heads.append([h[1], re.sub("[\u064b-\u0652]", "", h[2]), h[3]])
            title_open = True
            current = None
            continue
        sub = indented and re.match(r"^(?:[أبت]|\d)\s?-\s?(.+?)\s?:?$", l.text)
        if sub and l.x1 > right - 3 and l.x0 > left + 100:  # "ب- في وساطة العميل", under the last heading
            base = next(h for h in reversed(heads) if len(h) == 3)
            heads.append([base[0], base[1], f"{base[2]} - {sub[1]}", "sub"])
            title_open, current = False, None
            continue
        a = ARTICLE.match(l.text)
        if a:
            label = label_of(a[1], a[2])
            n = number_of(label)
            follows = n in (expect, expect + 1) or (a[2] and n == expect - 1)
            if follows and (l.x1 < right - 8 or (right - l.x1 < 3 and not indented)) and label not in arts:
                if n > expect:
                    print(f"  gap before {label}", file=sys.stderr)
                current = arts[label] = Article(label, [tuple(h[:3]) for h in heads])
                expect = n + 1
                title_open = False
                rest = re.sub(r"^[\s.:–-]+", "", a[3])
                current.pages.add(l.page)
                if rest:
                    gs = l.glyphs
                    current.lines.append(Line(l.y, l.x0, l.x1, rest, l.size, l.font, l.page, gs))
                continue
        if current is None:
            if title_open and heads:
                heads[-1][2] = (heads[-1][2] + " " + l.text).strip()
            continue
        current.lines.append(l)
        current.pages.add(l.page)
    return arts


def take_footnotes(ls: list[Line]) -> tuple[list[Line], dict[tuple[int, str], str]]:
    """Separates the notes at the foot of each page: "(1)" at the start of a
    line, in the lower part of the page, up to the end of the page."""
    body: list[Line] = []
    notes: dict[tuple[int, str], str] = {}
    for page in sorted({l.page for l in ls}):
        on = [l for l in ls if l.page == page]
        body_size = sorted(l.size for l in on)[len(on) // 2]
        first = next((i for i, l in enumerate(on) if re.match(r"^_?\(1\)?(?:\s*$|\s*\D)", l.text)
                      and all(k.size < body_size - 0.8 for k in on[i:])), len(on))
        body += on[:first]
        text = " ".join(l.text for l in on[first:])
        for m in re.finditer(r"\((\d)\)?\s*(.*?)(?=\s\(\d\)\s*[^\W\d]|$)", text):
            notes[(page, m[1])] = clean(m[2]).rstrip(".")
    return body, notes


def add_footnotes(a: "Article", notes: dict[tuple[int, str], str]) -> None:
    for ref in a.refs:
        if re.search(VERB, notes.get(ref, "")) and "إصلاح غلط" not in notes[ref]:
            a.amended.append(notes[ref])


def in_force(arts) -> list["Article"]:
    for a in arts:
        if a.repealed:
            print(f"  left out, repealed: {a.label} ({'; '.join(a.amended)})")
        elif not a.paras:
            raise ValueError(f"no text: {a.label}")
    return [a for a in arts if not a.repealed]


def pull_notes(a: Article) -> None:
    """Moves "(نقح بالقانون ...)" out of the law text into the amendment note."""
    joined: list[str] = []
    for p in a.paras:  # a note printed over two lines is one note
        if joined and re.search(rf"\((?:{VERB})[^()]*$", joined[-1]) and re.match(r"^[^()]*\)", p):
            joined[-1] += " " + p
        else:
            joined.append(p)
    paras = []
    for p in joined:
        before = p

        def take(m: re.Match) -> str:
            a.amended.append(clean(m[1]))
            return " "
        p = clean(re.sub(r"^[\s.–-]+(?=[^\s.–-])", lambda m: m[0] if "-" in m[0] or "–" in m[0] else "",
                         NOTE.sub(take, p)))
        if not paras and NOTE.match(before):  # "الفصل 412 (نقح ...).- يعاقب"
            p = re.sub(r"^[\s.–-]+", "", p)
        if p.strip(" .–-"):
            paras.append(p)
    if paras and (m := re.match(rf"^\(({VERB}.* \d{{4}})$", paras[0])):  # bracket never closed
        a.amended.append(clean(m[1]))
        paras = paras[1:]
    a.paras = paras
    for kind, ordinal, title in a.heads:
        for m in re.finditer(r"\(((?:أضيف|نقح)(?:[^()]|\([^()]*\))*)\)", title):
            a.amended.append(clean(m[1]))
    a.heads = [(k, o, clean(re.sub(r"\((?:أضيف|نقح)(?:[^()]|\([^()]*\))*\)", "", t))) for k, o, t in a.heads]
    a.repealed = not paras and any(re.match(r"^(?:ألغي|الغي)", n) for n in a.amended)


def amended_text(notes: list[str]) -> str | None:
    """The amending texts of one article, each followed by what it changed."""
    out = []
    for n in notes:
        what = ""
        for part in re.split(r"\s+و\s?(?=(?:نقّ?ح|أضيف|ألغي)\S* (?:على|بالفصل|بالقانون|بالمرسوم)|بالقانون|بالمرسوم)", n):
            m = re.match(r"^(.*?)\s*(?:بمقتضى\s+|ب)((?:الفصل \S+ من )?(?:القانون|المرسوم|الأمر).*)$", part)
            if not m:
                out.append(part)
                continue
            what = m[1].strip().lstrip(") (") or what
            out.append(m[2] + ("" if what in ("", "نقح", "نقّح", "نقحت", "عوض", "عوضت") else f" ({what})"))
    return re.sub(r"(?<=في)(?=\d)", " ", "، ".join(dict.fromkeys(out))) or None


def write(name: str, arts: list[Article]) -> None:
    out, open_heads = [], []
    for a in arts:
        if a.heads != open_heads:
            same = 0
            while same < min(len(a.heads), len(open_heads)) and a.heads[same] == open_heads[same]:
                same += 1
            for k, o, t in a.heads[same:]:
                out.append(f"@ {k} {o} | {clean(t)}")
            open_heads = a.heads
        out.append(a.label)
        if (t := amended_text(a.amended)):
            out.append(f"~ {t}")
        out.extend(f"! {n}" for n in a.notes)
        out.extend(a.paras)
    (OUT / name).write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"{len(arts):4d} entries  {name}")


# ---------------------------------------------------------------- companies code

def companies(folder: Path) -> list[Article]:
    doc = pymupdf.open(folder / "companies-code.pdf")
    ls: list[Line] = []
    for p in doc:
        ls += [l for l in lines(glyphs(p), p.number + 1) if l.y < 790]
    start = next(i for i, l in enumerate(ls) if re.match(r"^الكتاب الرابع$", l.text))
    ls, footnotes = take_footnotes(ls[start:])
    arts = split_articles(ls, 60, 485, expect=160)
    for a in arts.values():
        for l in a.lines:  # footnote marks: 'شركات أم"(1)' and "الإحتياطي(1)"
            def mark(m: re.Match) -> str:
                page = next((p for p in range(l.page, l.page - 4, -1) if (p, m[1]) in footnotes), None)
                if page is None:
                    raise ValueError(f"footnote mark without a note: {l.text}")
                a.refs.append((page, m[1]))
                return ""
            l.text = re.sub(r"(?<=[\"\u0621-\u064a]{2})\((\d)\)", mark, l.text)
        a.paras = [clean(p) for p in paragraphs(a.lines, 60, 485)]
        pull_notes(a)
        add_footnotes(a, footnotes)
        a.heads = [(k, o, re.sub(r"\(\d\)$", "", t)) for k, o, t in a.heads]
    return in_force(arts.values())


# --------------------------------------------------------------- 2018-52

def register(folder: Path) -> list[Article]:
    doc = pymupdf.open(folder / "rne-2018-52.pdf")
    ls: list[Line] = []
    for p in doc:
        ls += [l for l in lines(glyphs(p), p.number + 1, mirror=False)
               if not re.match(r"^(/?\s?\d+ ?/? ?\d*$|قاعدة البيانات$|النصوص القانونية المنظمة لقطاع|"
                               r"إمكانية النفاذ إلى القوانين|www\.)", l.text)]
    start = next(i for i, l in enumerate(ls) if l.text.startswith("الباب الأوّل"))
    arts = split_articles(ls[start:], 57, 525, heading_size=0)
    last = list(arts.values())[-1]
    last.lines = [l for l in last.lines if not re.match(r"^تونس في|^ينشر هذا القانون", l.text)]
    for a in arts.values():
        a.paras = [clean(p) for p in paragraphs(a.lines, 57, 525)]
    return list(arts.values())


def two_columns(doc, pages=None, mid: float = 297.6) -> list[Line]:
    """An Official Journal page: right column first. Lines keep the column's own
    right margin moved to the same place, so both columns read alike."""
    out: list[Line] = []
    for p in doc:
        if pages and p.number + 1 not in pages:
            continue
        gs = [g for g in glyphs(p) if g.y < 765]
        for k, (a, b) in enumerate(((mid, p.rect.width), (0, mid))):
            for l in lines(inside(gs, a, b), (p.number + 1) * 2 + k):
                shift = 0 if k == 0 else 269.5
                l.x0 += shift
                l.x1 += shift
                for g in l.glyphs:
                    g.x0 += shift
                    g.x1 += shift
                out.append(l)
    return out


def one_column(doc, pages) -> list[Line]:
    return [l for p in doc if p.number + 1 in pages for l in lines([g for g in glyphs(p) if g.y < 765], p.number + 1)]


def between(ls: list[Line], start: str, stop: str) -> list[Line]:
    i = next(i for i, l in enumerate(ls) if re.match(start, l.text))
    j = next((j for j in range(i + 1, len(ls)) if re.match(stop, ls[j].text)), len(ls))
    return ls[i:j]


# --------------------------------------------------------------- 2020-33

def self_employed(folder: Path) -> list[Article]:
    ls = two_columns(pymupdf.open(folder / "auto-2020-33.pdf"))
    ls = ls[next(i for i, l in enumerate(ls) if l.text.startswith("يصدر المرسوم الآتي")) + 1:]
    ls = ls[:next(i for i, l in enumerate(ls) if l.text.startswith("تونس في 10 جوان"))]
    arts = split_articles(ls, 312, 553)
    for a in arts.values():
        a.paras = [clean(p) for p in paragraphs(a.lines, 312, 553)]

    fin = one_column(pymupdf.open(folder / "finance-law-2023.pdf"), {13, 14, 15})
    ops = paragraphs(between(fin, r"^الفصل 52 -", r"^الفصل 55 -"), 43, 553)
    ops = [clean(p) for p in ops]
    by: dict[tuple[int, int], list[str]] = {}
    art = item = 0
    for p in ops:
        if m := re.match(r"^الفصل (5[234]) -", p):
            art, item = int(m[1]), 0
            continue
        if m := re.match(r"^(\d)\) ", p):
            item = int(m[1])
        by.setdefault((art, item), []).append(p)

    def new_text(art: int, item: int, says: str) -> list[str]:
        head, *body = by[(art, item)]
        assert says in head, (art, item, head)
        return body

    name = "المرسوم عدد 79 لسنة 2022 المؤرخ في 22 ديسمبر 2022"

    def mark(label: str, what: str, by_article: int) -> Article:
        a = arts[label]
        a.amended.append(f"{what} بالفصل {by_article} من {name}")
        return a

    for n, item in ((2, 1), (5, 2), (7, 3), (11, 6)):
        mark(f"الفصل {n}", "نقح", 52).paras = new_text(52, item, f"تلغى أحكام الفصل {n} من المرسوم")
    a = mark("الفصل 8", "نقحت الفقرة الثالثة", 52)
    assert a.paras[2].startswith("ويرفع مبلغ المساهمة الوحيدة")
    a.paras[2:3] = new_text(52, 4, "تلغى أحكام الفقرة الثالثة من الفصل 8")
    a = arts["الفصل 10"]
    i = next(i for i, p in enumerate(a.paras) if p.startswith("باستثناء الحالتين"))
    a.paras[i:i + 1] = new_text(52, 5, "تلغى أحكام الفقرة الثانية من الفصل 10")
    fifth = [i for i, p in enumerate(a.paras) if p.startswith("-")][4]
    assert "تلغى أحكام المطة الخامسة من الفقرة الأولى من الفصل 10" in by[(54, 1)][0]
    assert a.paras[fifth].startswith("- تحقيق رقم معاملات يتجاوز")
    del a.paras[fifth]
    a.paras += new_text(53, 4, "تضاف إلى الفصل 10")
    mark("الفصل 10", "نقحت الفقرة الثانية", 52)
    mark("الفصل 10", "أضيفت فقرتان", 53)
    mark("الفصل 10", "ألغيت المطة الخامسة من الفقرة الأولى", 54)
    a = mark("الفصل 4", "أضيفت مطة وفقرة", 53)
    fourth = [i for i, p in enumerate(a.paras) if p.startswith("-")][3]
    assert a.paras[fourth].startswith("- استخلاص معلوم المساهمة")
    a.paras[fourth + 1:fourth + 1] = new_text(53, 1, "تضاف بعد المطة الرابعة الواردة بالفصل 4")
    a.paras += new_text(53, 2, "تضاف إلى الفصل 4")
    body = new_text(53, 3, "يضاف بعد الفصل 7")
    assert body[0] == "الفصل 7 مكرر:"
    bis = Article("الفصل 7 مكرر", [])
    bis.paras = body[1:]
    bis.amended.append(f"أضيف بالفصل 53 من {name}")
    assert "تلغى أحكام الفصول 9 و12 و13" in by[(54, 2)][0]
    out = []
    for a in arts.values():
        if a.label in ("الفصل 9", "الفصل 12", "الفصل 13"):
            continue
        out.append(a)
        if a.label == "الفصل 7":
            out.append(bis)
    return out


# --------------------------------------------------------------- 2018-417

COLUMNS = ("الشروط والوثائق المطلوبة", "الإجراءات", "الآجال", "المراجع القانونية")
# Annex rows whose cells cover several licences (seen on pages 1503-1504 and 1604
# of the Official Journal): first item -> last item.
SHARED = {(1, 27): 31, (3, 21): 23}
ITEM = re.compile(r"^(\d{1,3})\s*[.-]\s*(.*)$")


def _rules(page) -> tuple[list[float], list[float]]:
    """Column edges and full-width row lines of the page's table."""
    v: dict[int, float] = {}
    h: list[tuple[float, float, float]] = []
    for d in page.get_drawings():
        if d.get("fill") and min(d["fill"]) > 0.5:
            continue  # shading behind the text
        for it in d["items"]:
            r = it[1] if it[0] == "re" else pymupdf.Rect(it[1], it[2]).normalize() if it[0] == "l" else None
            if r is None or r.y0 > 757:
                continue
            if r.height > 8 and r.width < 3:
                v[round(r.x0)] = v.get(round(r.x0), 0) + r.height
            elif r.width > 8 and r.height < 3:
                h.append((r.y0, r.x0, r.x1))
    xs: list[float] = []
    for x in sorted(v):
        near = sum(length for k, length in v.items() if abs(k - x) <= 3)
        if near > 60 and (not xs or x - xs[-1] > 6):
            xs.append(x)
    ys: list[float] = []
    for y in sorted({round(a, 1) for a, _, _ in h}):
        spans = [(b, c) for a, b, c in h if abs(a - y) < 1.6]
        covered = sum(1 for x in range(int(xs[0]) + 3, int(xs[-1]) - 3, 3) if any(b - 2 <= x <= c + 2 for b, c in spans))
        if covered * 3 >= 0.93 * (xs[-1] - xs[0]) and (not ys or y - ys[-1] > 3):
            ys.append(y)
    return xs, ys


def licences(folder: Path) -> tuple[list[Article], list[tuple[int, int, str]]]:
    """Every row of annexes 1, 3 and 4, as printed in 2018."""
    doc = pymupdf.open(folder / "decree-2018-417-with-annexes.pdf")
    items: list[Article] = []
    cells: dict[int, list[list[Line]]] = {}
    heads: list[tuple] = []
    annex = 0
    current: Article | None = None
    expect = 1
    dropped: list[tuple[int, int, str]] = []
    for page in doc:
        n = page.number + 1
        if n < 4:
            continue
        xs, ys = _rules(page)
        gs = [g for g in glyphs(page) if g.y < 765]
        header = next((l for l in lines(inside(gs, xs[-2], xs[-1] + 4)) if l.text == "قائمة التراخيص"), None)
        if header is None:
            raise ValueError(f"no table header on page {n}")
        ys = [header.y + 4, *[y for y in ys if y > header.y + 20], 765]
        title = lines([g for g in gs if g.y < header.y - 6], n)
        for l in title:
            if m := re.match(r"^ملحق (?:عدد )?(\d)$", l.text):
                annex, heads, expect = int(m[1]), [["الملحق", m[1], ""]], 1
                current = None
            elif m := re.match(r"^(\d+)\. (قائمة .*)$", l.text):
                heads = heads[:1] + [["القائمة", m[1], m[2]]]
            elif heads:
                heads[-1][2] = (heads[-1][2] + " " + l.text).strip()
        # List marks "I" and "II" of the second column, printed over its right edge.
        over = [g for g in gs if g.text == "I" and xs[-2] <= (g.x0 + g.x1) / 2 < xs[-2] + 14]
        gs = [g for g in gs if g not in over]
        cols = list(zip(xs[:-1], xs[1:]))[::-1]  # right to left
        for top, bottom in zip(ys, ys[1:]):
            row = [lines(inside(gs, a, b + (4 if b == xs[-1] else 0), top, bottom)
                         + (inside(over, 0, 600, top, bottom) if k == 1 else []), n, gap=0.12)
                   for k, (a, b) in enumerate(cols)]
            if not any(row):
                continue
            first = " ".join(l.text for l in row[0])
            # One row can hold several licences that share all the other cells.
            groups: list[list[Line]] = []
            for l in row[0]:
                m = ITEM.match(l.text)
                if not groups or (annex != 4 and m and int(m[1]) == expect + len(groups)):
                    groups.append([])
                groups[-1].append(l)
            m = ITEM.match(first)
            starts = bool(m and int(m[1]) == expect) if annex != 4 else bool(first)
            if starts:
                if len(groups) > 1 and annex != 2 and (annex, expect) not in {*SHARED, (1, 30)}:
                    raise ValueError(f"page {n}: several licences in one row from no. {expect}")
                shared = [[] for _ in cols[1:]]
                if any(annex == k and start < expect <= end for (k, start), end in SHARED.items()):
                    shared = cells[id(current)][1:]
                for group in groups:
                    current = Article(f"{annex}/{expect}", [tuple(h) for h in heads])
                    expect += 1
                    items.append(current)
                    cells[id(current)] = [group, *shared]
                    current.pages.add(n)
                row[0] = []
            if current is None:
                raise ValueError(f"row before any item on page {n}: {first[:60]}")
            current.pages.add(n)
            for k, ls in enumerate(row):
                if k >= len(cells[id(current)]):
                    raise ValueError(f"column count changed on page {n}")
                for l in ls:  # same column edges on every page
                    l.x0 -= cols[k][0]
                    l.x1 -= cols[k][0]
                    l.width = cols[k][1] - cols[k][0]
                    for g in l.glyphs:
                        g.x0 -= cols[k][0]
                        g.x1 -= cols[k][0]
                cells[id(current)][k] += ls
    out = []
    for a in items:
        cs = cells[id(a)]
        annex_no, item = map(int, a.label.split("/"))
        title = clean(" ".join(l.text for l in cs[0]))
        if annex_no != 4:
            title = clean(ITEM.match(title)[2])
        if annex_no == 2:  # licences the decree itself abolishes (its article 4)
            dropped.append((2, item, title))
            continue
        a.annex, a.item, a.title = annex_no, item, title
        a.label = f"النشاط عدد {item} بالملحق عدد {annex_no}"
        a.paras = [title]
        names = COLUMNS if len(cs) == 5 else ("المراجع القانونية",)
        for name, ls in zip(names, cs[1:]):
            if ls:
                width = max(l.width for l in ls)
                right = max(l.x1 for l in ls)
                a.paras.append(f"{name}:")
                a.paras += [clean(p) for p in cell_paragraphs(ls, right)]
        out.append(a)
    return out, dropped


def cell_paragraphs(ls: list[Line], right: float) -> list[str]:
    for a, b in zip(ls, ls[1:]):
        if a.text == "2" and re.search(r"م\.?$", b.text) and b.y - a.y < 8:  # "2000 م²", the 2 is raised
            a.text, b.text = "", re.sub(r"م(\.?)$", r"م²\1", b.text)
    ls = [l for l in ls if l.text not in ("", ".")]
    left = min(l.x0 for l in ls)
    out: list[str] = []
    prev = None
    for l in ls:
        new = (prev is None or MARKER.match(l.text) or re.match(r"^(?:الشروط|الوثائق المطلوبة|الإجراءات المعتمدة)\s?:", l.text)
               or prev.x0 - left > first_word_width(l) + 3)
        if prev is not None and re.fullmatch(r"\d{1,2}\s?[).]{0,2}", l.text):
            new = False  # the end of "(الفصل 7)", not a list mark
        out.append(l.text) if new else out.__setitem__(-1, out[-1] + " " + l.text)
        prev = l
    return out


# Decree 2022-317 removes these two for some cases only (no. 38 of annex 1 for
# "prudent investors", no. 42 of annex 3 below 1 MW). Their 2018 text does not
# tell the cases apart, so the merge is not clear and they are left out.
UNCLEAR = {(1, 38), (3, 42)}


def _reason(annex: int, n: int, article: int) -> str:
    return (f"UNCLEAR, removed for some cases only by decree 2022-317, art. {article}" if (annex, n) in UNCLEAR
            else f"removed by decree 2022-317, art. {article}")


def _numbers(text: str) -> list[int]:
    return [int(n) for n in re.findall(r"عدد\s*(\d+)", text)]


def licence_decree(folder: Path) -> list[Article]:
    doc = pymupdf.open(folder / "decree-2018-417-with-annexes.pdf")
    ls = two_columns(doc, {1, 2, 3})
    ls = ls[next(i for i, l in enumerate(ls) if l.text.startswith("يصدر الأمر الحكومي الآتي")) + 1:]
    ls = ls[:next(i for i, l in enumerate(ls) if l.text.startswith("تونس في 11 ماي"))]
    arts = list(split_articles(ls, 312, 553).values())
    for a in arts:
        a.paras = [clean(p) for p in paragraphs(a.lines, 312, 553)]
    items, dropped = licences(folder)
    print(f"  left out, annex 2 (abolished by art. 4 of the decree): {len(dropped)}")

    # Decree 2022-317.
    d317 = pymupdf.open(folder / "decree-2022-317-no-annexes.pdf")
    raw = [l for p in d317 for l in lines(glyphs(p), p.number + 1, mirror=False)
           if not re.match(r"^(\d ?/|/ ?\d|قاعدة البيانات$|النصوص القانونية المنظمة)", l.text)]
    text = {n: " ".join(l.text for l in between(raw, rf"^الفصل {o}(?: |$)", rf"^الفصل {p}(?: |$)"))
            for n, o, p in ((1, "الأول", 2), (2, 2, 3), (3, 3, 4), (4, 4, 5), (5, 5, 6), (6, 6, 7), (7, 7, 8))}
    by_key = {(a.annex, a.item): a for a in items}
    name = "الأمر الرئاسي عدد 317 لسنة 2022 المؤرخ في 8 أفريل 2022"

    def same(a: Article, wanted: str) -> bool:
        def words(t):
            return {w for w in re.sub(r"[^\w\s]", " ", re.sub("[\u064b-\u0652]", "", t)).split() if len(w) > 3}
        x, y = words(a.title), words(wanted)
        return len(x & y) >= 0.6 * min(len(x), len(y))

    # Art. 3: annex 3 no. 24 to 34 replaced by an annex that was not found.
    replaced = [n for n in _numbers(text[3].split("من الملحق")[0])]
    assert replaced == list(range(24, 35)), replaced
    for n in replaced:
        items.remove(by_key[(3, n)])
        print(f"  left out, annex 3 no. {n} (replaced by decree 2022-317, art. 3): {by_key[(3, n)].title}")
    # Art. 5: licences removed from annex 1, with the title given for each.
    lists = re.split(r"قائمة التراخيص المتعلقة ب", text[5])[2:]
    for part in lists:
        head, _, body = part.partition(":")
        nums, titles = re.split(r"والمتعلّ?ق", body, maxsplit=1)
        numbers = _numbers(nums)
        names = [t for t in re.split(r"[،.:] ?- ?|، ?- ?|: ?- ?", titles) if len(t) > 8]
        for n in numbers:
            a = by_key[(1, n)]
            if n in (94, 95):
                continue  # see art. 2 below
            assert any(same(a, t) for t in names), (n, a.title, names)
            items.remove(a)
            print(f"  left out, annex 1 no. {n} ({_reason(1, n, 5)}): {a.title}")
    numbers = _numbers(text[6].split("الواردة بالملحق")[0])
    names = re.split(r" ?- ?", text[6].split("والمتعلقة ب", 1)[1])
    for n in numbers:
        a = by_key[(3, n)]
        assert any(same(a, t) for t in names if len(t) > 5), (n, a.title, names)
        items.remove(a)
        print(f"  left out, annex 3 no. {n} ({_reason(3, n, 6)}): {a.title}")
    names = [t for t in re.split(r" ?- ?", text[7]) if len(t) > 30][1:]
    for t in names:
        hit = [a for a in items if a.annex == 4 and same(a, t)]
        if len(hit) > 1:  # two licences for light aircraft: keep the one that has the whole wording
            hit = [a for a in hit if re.sub(r"\W", "", t) in re.sub(r"\W", "", a.title)]
        assert len(hit) == 1, (t, [a.title for a in hit])
        items.remove(hit[0])
        print(f"  left out, annex 4 (removed by decree 2022-317, art. 7): {hit[0].title}")
    # Art. 1 and 4: only the titles are known, the annex with the conditions is not.
    a = by_key[(1, 32)]
    title = re.search(r"المتعلّ?ق ب(ممارسة نشاط الصرف اليدوي عن طريق فتح مكاتب صرف)", text[1])[1]
    a.paras, a.notes = [title], ["licenceConditionsMissing"]
    a.amended.append(f"نقح بالفصل 1 من {name}")
    for after, n, title in ((19, "19 مكرر", re.search(r"19 مكرّ?ر ?- ?([^.]+)\.", text[4])[1]),
                            (48, "49 مكرر", re.search(r"49 مكرّ?ر ?- ?([^.]+)\.", text[4])[1])):
        host = by_key[(1, after)]
        b = Article(f"النشاط عدد {n} بالملحق عدد 1", host.heads)
        b.annex, b.item, b.title = 1, n, title
        b.paras, b.notes = [clean(title)], ["licenceConditionsMissing"]
        b.amended.append(f"أضيف بالفصل 4 من {name}")
        items.insert(items.index(host) + 1, b)
    # Art. 2: new titles of no. 94 and 95.
    m = re.search(r"94 ?\. ?(.*?السياحية\.) ?95 ?\. ?(.*?السياحية\.)\s*$", text[2])
    for n, title in ((94, m[1]), (95, m[2])):
        a = by_key[(1, n)]
        a.paras[0] = clean(title)
        a.amended.append(f"نقح العنوان بالفصل 2 من {name}")
    for a in items:
        if a.annex == 3:
            a.notes.append("licenceListIncomplete")
    for a in arts:
        a.notes.append("licenceListIncomplete")
    return arts + items


# --------------------------------------------------------------- Commercial Code

LAW_41 = "القانون عدد 41 لسنة 2024 المؤرخ في 2 أوت 2024"


def law_2024_41(folder: Path) -> dict[str, list[str]]:
    """The articles written by articles 1 and 2 of law 2024-41, by label."""
    ls = [l for l in two_columns(pymupdf.open(folder / "law-2024-41.pdf"), set(range(1, 8))) if l.size > 11.5]
    ls = ls[next(i for i, l in enumerate(ls) if l.text.startswith("الفصل 410 (جديد)")):]
    ls = ls[:next(i for i, l in enumerate(ls) if l.text.startswith("الفصل 3 -"))]
    start = re.compile(rf"^(?:الفصل (\d{{3}})(?: ({SUFFIX}))?(?: \(جديد\))? ?: ?|مطة (رابعة|خامسة) \(جديدة\): )(.*)$")
    parts: dict[str, list[Line]] = {}
    current: list[Line] = []
    for l in ls:
        if m := start.match(l.text.replace("الفصل 412: مطة", "مطة")):
            label = f"412 {m[3]}" if m[3] else label_of(m[1], m[2])
            assert label not in parts, label
            current = parts[label] = []
            l.text = m[4]
        if l.text.startswith("الفصل 2 -"):
            current = []
        current.append(l)
    return {k: [clean(p) for p in paragraphs(v, 312, 553)] for k, v in parts.items()}


def commercial(folder: Path) -> list[Article]:
    doc = pymupdf.open(folder / "commercial-code-2017.pdf")
    names = glyph_names(doc)
    ls: list[Line] = []
    footnotes: list[str] = []
    for p in doc:
        n = p.number + 1
        if not 7 <= n <= 173:  # the promulgating law and the contents table
            continue
        page = [l for l in lines(glyphs(p, names), n) if not (l.y > 515 and re.fullmatch(r"\d+", l.text))]
        cut = next((i for i, l in enumerate(page) if l.y > 420 and 8.4 < l.size < 10.6 and re.match(r"^\([\d*]\)", l.text)),
                   len(page))
        footnotes += [f"p. {n}: {l.text}" for l in page[cut:]]
        ls += [l for l in page[:cut] if not re.fullmatch(r"\([\d*]\)", l.text)]
    book_2 = next(i for i, l in enumerate(ls) if l.text == "الكتاب الثاني")  # articles 14 to 188 are repealed
    arts = split_articles(ls[:book_2], 42, 326, indented=True)
    arts |= split_articles(ls[book_2:], 42, 326, expect=189, indented=True)
    book_4 = "عوض بالفصل الأول من القانون عدد 36 لسنة 2016 المؤرخ في 29 أفريل 2016"  # note on page 89
    for a in arts.values():
        a.paras = [clean(p) for p in paragraphs(a.lines, 42, 326)]
        pull_notes(a)
        a.heads = [(k, o, t.strip('" ')) for k, o, t in a.heads]
        if [h[1] for h in a.heads if h[0] == "الكتاب"][-1] == "الرابع":
            a.amended.append(book_4)

    new = law_2024_41(folder)
    replaced = ["410", "410 مكرر", "410 ثالثا", "410 ثالثا مكرر", "410 رابعا", "410 خامسا", "410 سادسا", "411",
                "411 خامسا", "411 سابعا", "412 ثالثا", "412 رابعا", "732"]
    added = ["410 سابعا", "410 سابعا مكرر", "410 ثامنا", "410 ثامنا مكرر"]
    assert sorted(new) == sorted([f"الفصل {n}" for n in replaced + added] + ["412 رابعة", "412 خامسة"]), sorted(new)
    for n in replaced:
        a = arts[f"الفصل {n}"]
        a.paras, a.amended, a.repealed = new[a.label], [f"نقح بالفصل الأول من {LAW_41}"], False
    a = arts["الفصل 412"]
    dashes = [i for i, p in enumerate(a.paras) if p.startswith("-")]
    assert len(dashes) == 5 and dashes[-1] == len(a.paras) - 1, a.paras
    a.paras[dashes[3]:] = ["- " + p for k in ("412 رابعة", "412 خامسة") for p in new[k]]
    a.amended = [n for n in a.amended if "المطتان" not in n] + [f"نقحت المطتان الرابعة والخامسة بالفصل الأول من {LAW_41}"]
    a = arts["الفصل 377"]
    print("  art. 377 para. 2 repealed:", a.paras[1], "| kept:", len(a.paras) - 1)
    del a.paras[1]
    a.amended.append(f"ألغيت الفقرة الثانية بالفصل 3 من {LAW_41}")
    out = []
    for a in arts.values():
        n = number_of(a.label)
        if n in (351, 406) or 359 <= n <= 370:
            print(f"  left out, repealed by law 2024-41, art. 3: {a.label}")
        elif n == 456:
            print("  left out, 456: the owner lists it as repealed by law 2016-71; the source and that law name 465")
        else:
            out.append(a)
        if a.label == "الفصل 410 سادسا":
            for k in added:
                b = Article(f"الفصل {k}", a.heads)
                b.paras, b.amended = new[b.label], [f"أضيف بالفصل 2 من {LAW_41}"]
                out.append(b)
    for f in footnotes:
        print("  footnote not in the text,", f)
    return in_force(out)


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    which = sys.argv[2:] or ["companies", "register", "self", "licences", "commercial"]
    if "companies" in which:
        write("commercial_companies_code_4_5.txt", companies(folder))
    if "register" in which:
        write("business_register_2018_52.txt", register(folder))
    if "self" in which:
        write("self_employed_2020_33.txt", self_employed(folder))
    if "licences" in which:
        write("licences_2018_417.txt", licence_decree(folder))
    if "commercial" in which:
        write("commercial_code.txt", commercial(folder))
