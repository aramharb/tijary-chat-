"""Builds data/laws.json from the web app's laws.json.

Adds a numeric id (the article label is not unique), renames the Arabic keys
to English ones, strips footnote marks like "[4]" and trims spaces.
Run: python3 -I tool/build_laws.py <path to old laws.json> data/laws.json
"""
import json
import re
import sys

FOOTNOTE = re.compile(r"\[\d+\]")


def clean(value):
    if value is None:
        return None
    value = FOOTNOTE.sub("", str(value)).strip()
    return value or None


def main(src, dst):
    with open(src, encoding="utf-8") as f:
        rows = json.load(f)
    out = []
    for i, row in enumerate(rows, start=1):
        out.append({
            "id": i,
            "article": clean(row.get("فصل")),
            "chapter": clean(row.get("باب")),
            "section": clean(row.get("قسم")),
            "text": clean(row.get("النص القانوني")),
            "chapterExplanation": clean(row.get("تفسير_الباب")),
            "sectionExplanation": clean(row.get("تفسير_القسم")),
        })
    missing = [r["id"] for r in out if not r["article"] or not r["text"]]
    if missing:
        raise SystemExit(f"rows without article or text: {missing}")
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"{len(out)} articles written to {dst}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
