"""Checks data/faq.json against the article texts in data/laws.json.

Every FAQ answer is written by hand. This script makes sure that:
- each item cites only articles listed in its articleIds, and cites all of them;
- each «quote» is copied word for word from an article cited on the same line;
- ids are unique and every theme exists.

Run: python3 tool/check_faq.py  (exit code 1 on any problem)
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAWS = "|".join((
    "قانون الاستثمار", "قانون المؤسسات الناشئة", "مجلة الشركات التجارية", "قانون السجل الوطني للمؤسسات",
    "مرسوم المبادر الذاتي", "أمر الأنشطة الخاضعة لترخيص", "المجلة التجارية",
))
LABEL = r"النشاط عدد \d+(?: مكرر)? بالملحق عدد \d+|الفصل \d+(?: (?!من )[^\s()«»]+){0,2}"
CITE = re.compile(rf"({LABEL}) من ({LAWS})")
QUOTE = re.compile(r"«([^»]+)»")


def main():
    laws = json.loads((ROOT / "data/laws.json").read_text(encoding="utf-8"))
    faq = json.loads((ROOT / "data/faq.json").read_text(encoding="utf-8"))
    by_id = {a["id"]: a for a in laws}
    by_cite = {}
    for a in laws:
        by_cite.setdefault((a["article"], a["law"]), a)

    problems = []
    themes = {t["id"] for t in faq["themes"]}
    seen = set()
    for item in faq["items"]:
        iid = item["id"]
        if iid in seen:
            problems.append(f"{iid}: duplicate id")
        seen.add(iid)
        if item["theme"] not in themes:
            problems.append(f"{iid}: unknown theme {item['theme']}")
        refs = item["articleIds"]
        for r in refs:
            if r not in by_id:
                problems.append(f"{iid}: unknown article id {r}")
        cited_ids = set()
        for line in item["answer"].split("\n"):
            cites = []
            for m in CITE.finditer(line):
                # "الفصل 3 من هذا القانون" style words are not citations.
                label, law = m.group(1), m.group(2)
                art = by_cite.get((label, law))
                if art is None:
                    problems.append(f"{iid}: no article {label} in {law}")
                    continue
                cites.append(art)
                cited_ids.add(art["id"])
            for q in QUOTE.findall(line):
                if len(q) < 8:
                    continue
                if not any(q in a["text"] for a in cites):
                    problems.append(f"{iid}: quote not found in cited article(s) on its line: «{q}»")
        for r in refs:
            if r in by_id and r not in cited_ids:
                problems.append(f"{iid}: article id {r} ({by_id[r]['article']}) listed but never cited")
        for c in cited_ids - set(refs):
            problems.append(f"{iid}: cites article id {c} ({by_id[c]['article']}) not in articleIds")

    for p in problems:
        print(p)
    print(f"{len(faq['items'])} questions checked, {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
