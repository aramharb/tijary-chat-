"""Builds data/laws.json and the app copy from historical legal texts.

Input: data/sources/manifest.json lists each law, its official title, the address
of the source, the corresponding transcription
(data/sources/<file>, UTF-8), and short explanations of its parts written for
the app.

In a text file, "@ <heading> | <title>" starts a part (الكتاب، العنوان،
الباب، الفرع، القسم), a line that is only "الفصل <n>" (with مكرر, ثالثا...)
starts an article, and the lines after it are the article's paragraphs. The
first kind of heading in a law is its chapter; deeper headings make the section.
Explanations are keyed by heading labels joined with " / ", for example
"الكتاب الثالث / العنوان الثاني". Run: python tool/build_laws.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "data" / "sources"
OUTPUTS = [ROOT / "data" / "laws.json", ROOT / "app" / "assets" / "laws.json"]

ARTICLE = re.compile(r"^الفصل (\d+)(?: (مكرر|ثالثا|رابعا|خامسا|سادسا|سابعا|ثامنا))?$")
PART = re.compile(r"^@ (\S+ \S+) \| (.*)$")


def parse(text: str) -> list[dict]:
    """Returns each article with its label, body and the headings above it."""
    heads: list[tuple[str, str]] = []  # (label, title) from top to bottom
    kinds: list[str] = []  # heading kinds in the order they first appear
    out: list[dict] = []
    for line in text.splitlines():
        if m := PART.match(line):
            label, title = m[1], m[2].strip()
            kind = label.split()[0]
            if kind not in kinds:
                kinds.append(kind)
            rank = kinds.index(kind)
            heads = [h for h in heads if kinds.index(h[0].split()[0]) < rank]
            heads.append((label, title))
            continue
        if m := ARTICLE.match(line):
            out.append({"article": line, "heads": list(heads), "lines": []})
        elif out and line.strip():
            out[-1]["lines"].append(line.strip())
    return out


def _name(head: tuple[str, str]) -> str:
    return f"{head[0]}: {head[1]}"


def build() -> list[dict]:
    manifest = json.loads((SOURCES / "manifest.json").read_text(encoding="utf-8"))
    articles: list[dict] = []
    labels = set()
    ids = set()
    versions = dict(manifest.get("articleNotes", {}))
    for law in manifest["laws"]:
        path = SOURCES / law["file"]
        if not path.exists():
            raise SystemExit(f"missing: {path.name} ({law['law']})")
        found = parse(path.read_text(encoding="utf-8"))
        if len(found) != law["count"]:
            raise SystemExit(f"unexpected article count in {path.name}: {len(found)}")
        notes = law.get("explanations", {})
        used: set[str] = set()
        for article_id, a in enumerate(found, law["firstId"]):
            label = (law["law"], a["article"])
            if label in labels or article_id in ids or not a["lines"]:
                raise SystemExit(f"duplicate ID, duplicate article or empty body: {article_id} {label}")
            labels.add(label)
            ids.add(article_id)
            heads = a["heads"]
            chapter_key = heads[0][0] if heads else None
            section_key = " / ".join(h[0] for h in heads) if len(heads) > 1 else None
            used.update(k for k in (chapter_key, section_key) if k)
            articles.append({
                **versions.pop(str(article_id), {}),
                "id": article_id,
                "law": law["law"],
                "lawTitle": law["lawTitle"],
                "source": law["source"],
                "article": a["article"],
                "chapter": _name(heads[0]) if heads else None,
                "section": " / ".join(_name(h) for h in heads[1:]) or None,
                "text": "\n".join(a["lines"]),
                "chapterExplanation": notes.get(chapter_key) if chapter_key else None,
                "sectionExplanation": notes.get(section_key) if section_key else None,
            })
        missing = sorted(used - notes.keys())
        if missing:
            print(f"{law['law']}: no explanation for {missing}", file=sys.stderr)
    if versions:
        raise SystemExit(f"unknown article IDs in version notes: {list(versions)}")
    # Article IDs are persistent bookmarks and FAQ references, independent of display order.
    laws = list(dict.fromkeys(a["law"] for a in articles))
    return sorted(articles, key=lambda a: (
        laws.index(a["law"]), int(a["article"].split()[1]), len(a["article"].split())
    ))


def main() -> None:
    articles = build()
    if not articles:
        raise SystemExit("no articles built")
    data = json.dumps(articles, ensure_ascii=False, indent=1) + "\n"
    for out in OUTPUTS:
        out.write_text(data, encoding="utf-8")
    per_law: dict[str, int] = {}
    for a in articles:
        per_law[a["law"]] = per_law.get(a["law"], 0) + 1
    for name, count in per_law.items():
        print(f"{count:4d}  {name}")
    print(f"{len(articles):4d}  total")


if __name__ == "__main__":
    main()
