"""Checks data/glossary.json against the article texts in data/laws.json.

Makes sure that:
- the file is what tool/build_glossary.py writes today (no hand edits, no stale copy);
- the app copy is the same file;
- ids are unique, categories and "see" links exist;
- every term is found in at least one article, and every article id exists;
- each definition is short and plain (no links).

Run: python3 tool/check_glossary.py  (exit code 1 on any problem)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_glossary import build  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MAX_DEFINITION = 400


def main():
    laws = {a["id"] for a in json.loads((ROOT / "data/laws.json").read_text(encoding="utf-8"))}
    data_text = (ROOT / "data/glossary.json").read_text(encoding="utf-8")
    app_text = (ROOT / "app/assets/glossary.json").read_text(encoding="utf-8")
    data = json.loads(data_text)
    problems = []
    if app_text != data_text:
        problems.append("app/assets/glossary.json differs from data/glossary.json")
    if data != build():
        problems.append("data/glossary.json is stale: run python3 tool/build_glossary.py")

    cats = {c["id"] for c in data["categories"]}
    ids = [t["id"] for t in data["terms"]]
    for dup in {i for i in ids if ids.count(i) > 1}:
        problems.append(f"{dup}: duplicate id")
    known = set(ids)
    for t in data["terms"]:
        tid = t["id"]
        if t["category"] not in cats:
            problems.append(f"{tid}: unknown category {t['category']}")
        if not t["articleIds"]:
            problems.append(f"{tid}: not found in any article")
        for a in t["articleIds"]:
            if a not in laws:
                problems.append(f"{tid}: unknown article id {a}")
        for s in t.get("see", []):
            if s not in known or s == tid:
                problems.append(f"{tid}: bad see link {s}")
        d = t["definition"]
        if not d or len(d) > MAX_DEFINITION:
            problems.append(f"{tid}: definition empty or longer than {MAX_DEFINITION}")
        if "http" in d or "http" in t.get("example", ""):
            problems.append(f"{tid}: link in text")

    linked = {a for t in data["terms"] for a in t["articleIds"]}
    if missing := set(laws) - linked:
        problems.append(f"articles without terms: {sorted(missing)}")
    for p in problems:
        print(p)
    print(f"{len(data['terms'])} terms checked, {len(linked)} articles linked, {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
