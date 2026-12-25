"""Writes data/glossary.json (and the app copy) from tool/glossary_entries.py.

The explanations are hand-written. This script only adds, for each term, the
list of articles whose text contains one of its forms (tool/glossary_match.py),
so the app can open those articles. Terms found in more than COMMON_FRACTION of the
articles are marked "common": the article screen doesn't list them, since they would
show up almost everywhere.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from glossary_entries import CATEGORIES, ENTRIES  # noqa: E402
from glossary_match import articles_for  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUTPUTS = [ROOT / "data" / "glossary.json", ROOT / "app" / "assets" / "glossary.json"]
# Share of the articles: of all of them, or of those that were there before the
# Commercial Code and the licences (ids 1 to FIRST_IDS), so that adding large texts
# does not bring those words back.
FIRST_IDS = 689
COMMON_FRACTION = 0.14
VERIFIED_ON = "2026-12-22"


def build():
    laws = json.loads((ROOT / "data/laws.json").read_text(encoding="utf-8"))
    terms = []
    for e in ENTRIES:
        ids = articles_for(e["forms"], laws)
        term = {
            "id": e["id"],
            "term": e["term"],
            "fr": e["fr"],
            "category": e["cat"],
            "definition": e["definition"],
            "articleIds": ids,
        }
        if e["example"]:
            term["example"] = e["example"]
        if e["see"]:
            term["see"] = e["see"]
        if (len(ids) > COMMON_FRACTION * len(laws)
                or sum(i <= FIRST_IDS for i in ids) > COMMON_FRACTION * FIRST_IDS):
            term["common"] = True
        terms.append(term)
    return {"verifiedOn": VERIFIED_ON, "categories": CATEGORIES, "terms": terms}


def main():
    data = build()
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    for out in OUTPUTS:
        out.write_text(text, encoding="utf-8")
    print(f"{len(data['terms'])} terms written to " + ", ".join(str(o.relative_to(ROOT)) for o in OUTPUTS))
    print("Now run: python3 tool/check_glossary.py")


if __name__ == "__main__":
    main()
