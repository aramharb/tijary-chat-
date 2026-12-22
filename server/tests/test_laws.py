"""Checks on the law texts themselves (data/laws.json)."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ARTICLES = json.loads((ROOT / "data/laws.json").read_text(encoding="utf-8"))
DECREE = "أمر الأنشطة الخاضعة لترخيص"
SELF_EMPLOYED = "مرسوم المبادر الذاتي"
COMMERCIAL = "المجلة التجارية"


def of(law):
    return {a["article"]: a for a in ARTICLES if a["law"] == law}


def test_first_221_articles_never_change():
    """Bookmarks, saved chats and the FAQ point to these ids."""
    first = [[a["id"], a["law"], a["article"], a["text"]] for a in ARTICLES[:221]]
    assert [a[0] for a in first] == list(range(1, 222))
    digest = hashlib.sha256(json.dumps(first, ensure_ascii=False).encode()).hexdigest()
    assert digest == "be68e30cec0bce2dd65518e33e00c9e97e05f389579238d0af3759996d1c6871"


def test_app_ships_the_same_laws():
    assert (ROOT / "app/assets/laws.json").read_bytes() == (ROOT / "data/laws.json").read_bytes()


def test_number_of_entries_per_law():
    assert list(Counter(a["law"] for a in ARTICLES).items()) == [
        ("قانون الاستثمار", 36),
        ("قانون المؤسسات الناشئة", 20),
        ("مجلة الشركات التجارية", 490),
        ("قانون السجل الوطني للمؤسسات", 64),
        (SELF_EMPLOYED, 12),
        (DECREE, 245),
        (COMMERCIAL, 575),
    ]


def test_labels_are_unique_in_each_law():
    assert max(Counter((a["law"], a["article"]) for a in ARTICLES).values()) == 1


def test_every_article_says_its_version_and_only_real_check_dates():
    unchecked = {"قانون الاستثمار", "قانون المؤسسات الناشئة"}
    for a in ARTICLES:
        assert a["version"]
        assert a["lastChecked"] == (None if a["law"] in unchecked else "2026-12-22")


def test_self_employed_law_has_the_2022_amounts():
    law = of(SELF_EMPLOYED)
    amounts = law["الفصل 7"]["text"]
    assert "200" in amounts and "100" in amounts
    assert not any(re.search(r"0[.,]5|نصف بالمائة", a["text"]) for a in law.values())
    assert not {"الفصل 9", "الفصل 12", "الفصل 13"} & law.keys()


@pytest.mark.parametrize("annex, items", [
    (1, "10 11 17 18 37 38 41 46 49 51 54 55 93"),
    (3, "2 13 24 25 26 27 28 29 30 31 32 33 34 41 42 52 70 88 106 113 116"),
])
def test_licences_removed_or_replaced_in_2022_are_not_shown(annex, items):
    law = of(DECREE)
    assert not [i for i in items.split() if f"النشاط عدد {i} بالملحق عدد {annex}" in law]


def test_annex_2_was_abolished():
    assert not [a for a in of(DECREE) if a.endswith("بالملحق عدد 2")]


def test_licences_with_missing_conditions_show_only_their_title():
    law = of(DECREE)
    marked = {k for k, a in law.items() if "licenceConditionsMissing" in a["notes"]}
    assert marked == {f"النشاط عدد {i} بالملحق عدد 1" for i in ("32", "19 مكرر", "49 مكرر")}
    assert all("\n" not in law[k]["text"] and len(law[k]["text"]) < 200 for k in marked)


def test_incomplete_list_is_said_on_the_decree_and_annex_3():
    for label, a in of(DECREE).items():
        concerned = label.startswith("الفصل") or label.endswith("بالملحق عدد 3")
        assert ("licenceListIncomplete" in a["notes"]) == concerned


def test_commercial_code_has_no_repealed_article():
    law = of(COMMERCIAL)
    gone = [351, *range(359, 371), 406, 456, 465]
    assert not [n for n in gone if f"الفصل {n}" in law]
    assert "الفصل 410 سابعا مكرر" in law and "الفصل 410 ثامنا مكرر" in law
    assert "\n" not in law["الفصل 377"]["text"]  # its second paragraph was repealed


def test_amendment_notes_are_kept_out_of_the_new_texts():
    for a in ARTICLES[221:]:
        assert not re.match(r"\((?:نقح|نقّح|أضيف|ألغي)", a["text"]), a["id"]
