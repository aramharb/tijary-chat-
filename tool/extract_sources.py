"""Turns the official PDFs into the text files that tool/build_laws.py reads.

The PDFs come from the Tunisian Financial Market Council (cmf.tn), which
republishes the Official Journal (JORT) texts. pdftotext splits Arabic text in
known ways, so this script only re-lays the words out; it never rewrites them:

- JORT pages have two columns: each column is read on its own, right first.
- Page numbers, running headers and the "travaux préparatoires" footnote go.
- Numbers stuck to the next word ("71لسنة"), reversed brackets (") (3") and
  stray spaces around Arabic commas and full stops are put back in place.
- Hard-wrapped lines are joined into one line per paragraph.

Output lines: "@ <heading> | <title>" for each part (الكتاب، العنوان، الباب،
الفرع، القسم), "الفصل <n>" (with مكرر/ثالثا...) to start each article, then
its paragraphs. Run: python tool/extract_sources.py <folder with the PDFs>
"""
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "sources"

# file in data/sources, PDF name, columns, first line, line that ends the text,
# and word fixes where pdftotext glued two words (checked against the PDF).
SOURCES = [
    ("investment_2016_71.txt", "loi2016_71_ar.pdf", 2,
     r"^العنوان الأول$", r"^ينشر هذا القانون", {}),
    ("startups_2018_20.txt", "Loi2018_20 start up Arabe.pdf", 2,
     r"^الباب الأول$", r"^ينشر هذا القانون",
     {"رأسالمال": "رأس المال", "فيشركات": "في شركات"}),
    # Books 1 to 3 only (common rules, partnerships, SARL and SUARL).
    ("commercial_companies_code.txt", "Code des sociétés commerciales arabe.pdf", 1,
     r"^الكت[ـ]?اب الأول$", r"^الكت[ـ]?اب الرابع$", {"المذكورّ": "المذكور"}),
]

ORDINALS = ["الأول", "الثاني", "الثالث", "الرابع", "الخامس", "السادس", "السابع",
            "الثامن", "التاسع", "العاشر"]
HEADING = re.compile(r"^(الكت[ـ]?اب|العنوان|الباب|الفرع|القسم)\s+(" + "|".join(ORDINALS) + r")$")
SUFFIX = r"مكرر|ثالثا|رابعا|خامسا|سادسا|سابعا|ثامنا"
ARTICLE = re.compile(
    r"^الفصل\s*\)?\s*[-–]?\s*(?P<num>\d+|الأوّ?ل)\s*(?P<suf>" + SUFFIX + r")?"
    r"\s*[-–]?\s*(?P<rest>.*)$")
NOISE = re.compile(
    r"^(صفحة\s*\d+|عدد\s*\d+|\d+|الرائد الرسمي.*|.*––.*\d{4}|القوا|انين|"
    r"قانون عدد \d+ لسنة \d+.*|\)\s*\(\d+\s*عوضت.*)$")
AR = "\u0621-\u064a"


def pdf_text(pdf: Path, columns: int) -> str:
    def run(*args: str) -> str:
        return subprocess.run(["pdftotext", *args, str(pdf), "-"], capture_output=True,
                              text=True, check=True).stdout
    if columns == 1:
        text = run()
    else:
        info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
        pages = int(re.search(r"Pages:\s+(\d+)", info)[1])
        parts = []
        for p in range(1, pages + 1):
            size = subprocess.run(["pdfinfo", "-f", str(p), "-l", str(p), str(pdf)],
                                  capture_output=True, text=True).stdout
            m = re.search(rf"Page\s+{p} size:\s+([\d.]+) x ([\d.]+)", size)
            w, h = float(m[1]), float(m[2])
            half = int(w / 2)
            for x, width in ((half, int(w) - half), (0, half)):  # right column first
                parts.append(run("-f", str(p), "-l", str(p), "-x", str(x), "-y", "0",
                                 "-W", str(width), "-H", str(int(h) + 1)))
        text = "\n".join(parts)
    text = unicodedata.normalize("NFKC", text)
    return re.sub("[\u200e\u200f\u202a-\u202e\u2066-\u2069\u0640\u00ad]", "", text)


def _shadda(line: str) -> str:
    """pdftotext gives the shadda as a private-use glyph, sometimes after a space."""
    line = re.sub(r"\s+\ue825(?=\S)", "\u0651 ", line)
    return line.replace("\ue825", "\u0651")


def fix(line: str) -> str:
    line = re.sub(rf"(\d)(?=[{AR}])", r"\1 ", line)
    line = re.sub(rf"([A-Za-z])(?=[{AR}])", r"\1 ", line)
    line = re.sub(r"\)\s*\(([^()\s]+)", r"(\1)", line)
    line = re.sub(r"\s\.(\d{4})\b", r" \1.", line)
    line = re.sub(rf"\s+([،؛:])(?=[{AR}\d(])", r"\1 ", line)
    line = re.sub(rf"\s+\.(?=[{AR}])", ". ", line)
    line = re.sub(r"\s+([،؛])\s", r"\1 ", line)
    line = re.sub(r"(\S)\s+\u0651(\S)", "\\1\\2\u0651", line)  # "ت ّم" is "تمّ"
    line = re.sub(r"\s+\u0651(?=\s|$)", "", line)
    line = re.sub(r"([.،])\u0651", "\u0651\\1", line)  # "حر.ّ" is "حرّ."
    line = re.sub(r"\s+([،؛.:])$", r"\1", line)
    # footnote marks: "...")(1" and "الإحتياطي(1)" and a leading "(1) "
    line = re.sub(r'"\)([.،])\s*\(\d\s*', r'"\1 ', line).strip()
    line = re.sub(rf'(?<=[".{AR}])\s?\(\d\)', "", line)
    line = re.sub(r"^\(\d\)\s", "", line)
    # an amendment note inside a paragraph: ")ألغيت ... (2007 وإذا" ends that paragraph
    line = re.sub(r"\)\s*((?:ألغيت|نقحت|أضيفت|نقح|أضيف)[^()]*?)\s*\((\d{4})\s*",
                  r"(\1 \2)\n", line)
    line = re.sub(r"^-(\d+)\s", r"\1- ", line)  # "-1 لا" is "1- لا"
    return re.sub(r"[ \t]{2,}", " ", line).strip()


def lay_out(raw: str, start: str, end: str, words: dict[str, str]) -> str:
    raw_lines = [_shadda(l.rstrip()) for l in raw.splitlines()]
    lines = [l.strip() for l in raw_lines]
    first = next(i for i, l in enumerate(lines) if re.match(start, l))
    last = next(i for i, l in enumerate(lines) if i > first and re.match(end, l))
    out: list[str] = []
    para: list[str] = []
    skip_note = False
    expect = 1
    suffixed = False
    pending_title: list[str] | None = None
    note: list[str] | None = None

    def flush() -> None:
        if para:
            out.append(" ".join(para))
            para.clear()

    for raw_line, line in zip(raw_lines[first:last], lines[first:last]):
        if "الأعمال التحضيرية" in line:
            skip_note = True
        if skip_note:
            skip_note = bool(line)
            continue
        if not line or NOISE.match(line):
            continue
        for bad, good in words.items():
            line = line.replace(bad, good)
        h = HEADING.match(line)
        if h:
            flush()
            kind = h[1].replace("ـ", "")
            out.append(f"@ {kind} {h[2]} |")
            pending_title = []
            continue
        if note is not None:
            note.append(line)
            if _note_end(line):
                out.append(_note(note))
                note = None
            continue
        a = ARTICLE.match(line)
        if a:
            num = 1 if not a["num"].isdigit() else int(a["num"])
            ok = num == expect or (a["suf"] and num == expect - 1)
            if ok:
                flush()
                pending_title = None
                label = f"الفصل {num}" + (f" {a['suf']}" if a["suf"] else "")
                out.append(label)
                expect = num + 1
                rest = a["rest"].strip()
                if NOTE_START.match(rest):
                    note = [rest]
                    if _note_end(rest):
                        out.append(_note(note))
                        note = None
                elif rest:
                    para.append(rest)
                continue
        if pending_title is not None:
            out[-1] = (out[-1] + " " + fix(line)).replace("| ", "| ", 1)
            pending_title = None
            continue
        bullet = bool(re.match(rf"^ [{AR}]", raw_line))
        sub = re.match(rf"^\.\s*(?=[{AR}])", line)  # second-level dot bullet
        if sub:
            line = "• " + line[sub.end():]
        line = re.sub(rf"^\((\d+)\s*(?=[{AR}])", r"\1) ", line)  # "(1لم" is "1) لم"
        if bullet or sub or re.match(rf"^[-–ـ]\s|^\d+\)?\s+[{AR}]", line):
            flush()
        para.append(("- " if bullet else "") + line)
        if re.search(r"[.:؛]$", line):
            flush()
    flush()
    text = "\n".join(fix(l) if not l.startswith("@") else l for l in out)
    return clean_notes(text) + "\n"


def clean_notes(text: str) -> str:
    """Restore boundaries lost around RTL amendment notes in the CMF PDF."""
    text = (text.replace("الأداءاتوبمتوسط", "الأداءات وبمتوسط")
            .replace("الدنياالمشار", "الدنيا المشار").replace("تعيينه.يمكن", "تعيينه. يمكن"))
    text = re.sub(r"\)\.?\s*((?:كما تمّ تنقيحها|أضيفت|نقحت) بالقانون عدد 47 [^()\n]+الاستثمار)\(",
                  r" (\1)", text)
    return re.sub(r"(?m)^((?:أضيف|نقح)[^()\n]{1,180}?)\( *(20\d\d)? +", r"(\1\2)\n", text)


NOTE_START = re.compile(r"^[)\s–-]*(نقح|أضيف|ألغي|كما ت)")


def _note_end(line: str) -> bool:
    return bool(re.search(r"\(\s*\d{4}\s*\)?\.?$|\($", line))


def _note(lines: list[str]) -> str:
    """An amendment note such as ")– 3نقحت ... (2009", put back in brackets."""
    text = " ".join(lines)
    text = re.sub(r"^[)\s–-]+", "", text)
    text = re.sub(r"\s*\.?\(\s*(\d{4})\s*\)?\.?$", r" \1", text)
    text = re.sub(r"\($", "", text)
    return f"({text.strip()})"


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    folder = Path(sys.argv[1])
    for name, pdf, columns, start, end, words in SOURCES:
        text = lay_out(pdf_text(folder / pdf, columns), start, end, words)
        (OUT / name).write_text(text, encoding="utf-8")
        count = sum(1 for l in text.splitlines() if l.startswith("الفصل "))
        print(f"{count:4d} articles  {name}")


if __name__ == "__main__":
    main()
