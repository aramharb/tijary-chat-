"""Builds data/laws.json (and the app copy) from official texts.

Input: data/sources/manifest.json lists each law, its official title, the address
of the official text, the text file copied from it (data/sources/<file>, UTF-8,
copied word for word), which articles to keep, and the parts (chapters and
sections) with short explanations written for the app.

Each article starts on a line beginning with "الفصل" and its number
("الفصل الأول", "الفصل 2", "الفصل 13 مكرر"). Run: python tool/build_laws.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "data" / "sources"
OUTPUTS = [ROOT / "data" / "laws.json", ROOT / "app" / "assets" / "laws.json"]

ORDINALS = {"الأول": 1, "الاول": 1, "الثاني": 2, "الثالث": 3, "الرابع": 4, "الخامس": 5,
            "السادس": 6, "السابع": 7, "الثامن": 8, "التاسع": 9, "العاشر": 10}
HEAD = re.compile(
    r"^\s*(?:ال)?فصل\s+(?P<num>\d+|" + "|".join(ORDINALS) + r")"
    r"(?P<suffix>\s+(?:مكرر|ثالثا|رابعا|خامسا|سادسا))?\s*[-–ـ:.]?\s*(?P<rest>.*)$"
)
FOOTNOTE = re.compile(r"\[\d+\]|\(\d+\)(?=\s|$)")


def split_articles(text: str) -> list[tuple[int, str, str]]:
    """Returns (number, label, body) for each article, in order."""
    out: list[list] = []
    for line in text.splitlines():
        m = HEAD.match(line)
        if m:
            raw = m["num"]
            num = int(raw) if raw.isdigit() else ORDINALS[raw]
            suffix = (m["suffix"] or "").strip()
            label = f"الفصل {num}" + (f" {suffix}" if suffix else "")
            out.append([num, label, m["rest"].strip()])
        elif out:
            out[-1][2] += "\n" + line.strip()
    return [(n, label, _clean(body)) for n, label, body in out]


def _clean(body: str) -> str:
    body = FOOTNOTE.sub("", body)
    body = re.sub(r"[ \t]+", " ", body)
    body = re.sub(r"\n{2,}", "\n", body)
    return body.strip()


def part_for(num: int, parts: list[dict]) -> dict:
    for p in parts:
        if p["from"] <= num <= p["to"]:
            return p
    return {}


def build() -> list[dict]:
    manifest = json.loads((SOURCES / "manifest.json").read_text(encoding="utf-8"))
    articles: list[dict] = []
    for law in manifest["laws"]:
        path = SOURCES / law["file"]
        if not path.exists():
            print(f"missing: {path.name} ({law['law']})", file=sys.stderr)
            continue
        keep = law.get("keep")  # [[from, to], ...] or absent for all
        found = split_articles(path.read_text(encoding="utf-8"))
        if not found:
            raise SystemExit(f"no articles found in {path.name}")
        for num, label, body in found:
            if keep and not any(a <= num <= b for a, b in keep):
                continue
            if not body:
                continue
            part = part_for(num, law.get("parts", []))
            articles.append({
                "id": len(articles) + 1,
                "law": law["law"],
                "lawTitle": law["lawTitle"],
                "source": law["source"],
                "article": label,
                "chapter": part.get("chapter"),
                "section": part.get("section"),
                "text": body,
                "chapterExplanation": part.get("chapterExplanation"),
                "sectionExplanation": part.get("sectionExplanation"),
            })
    return articles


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
