"""Checks on the law texts themselves (data/laws.json)."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import pytest

from app.prompt import format_articles

ROOT = Path(__file__).resolve().parents[2]
ARTICLES = json.loads((ROOT / "data/laws.json").read_text(encoding="utf-8"))
DECREE = "الأمر الحكومي عدد 417 لسنة 2018"
SELF_EMPLOYED = "مرسوم المبادر الذاتي"
COMMERCIAL = "المجلة التجارية"


def of(law):
    return {a["article"]: a for a in ARTICLES if a["law"] == law}


# Articles of the self-employed law rewritten in 2026: finance laws 2023 and 2025 merged.
UPDATED = {614, 616, 617, 619, 620, 622, 623}


def test_ids_1_to_689_keep_their_law_label_and_text():
    """Bookmarks, saved chats and the FAQ point to these ids. laws_1_689.json holds a
    fingerprint of each article as it was before the Commercial Code and the licences."""
    before = json.loads((ROOT / "server/tests/laws_1_689.json").read_text(encoding="utf-8"))
    now = {
        str(a["id"]): hashlib.sha256("\n".join((a["law"], a["article"], a["text"])).encode()).hexdigest()[:16]
        for a in ARTICLES if a["id"] <= 689
    }
    assert now.keys() == before.keys() == {str(i) for i in range(1, 690)}
    assert {int(i) for i in now if now[i] != before[i]} == UPDATED
    labels = {a["id"]: (a["law"], a["article"]) for a in ARTICLES}
    assert labels[614] == (SELF_EMPLOYED, "الفصل 2") and labels[623] == (SELF_EMPLOYED, "الفصل 11")


def test_ids_of_the_added_texts():
    ids = [a["id"] for a in ARTICLES if a["id"] > 689]
    assert sorted(ids) == list(range(690, 1510))
    assert {a["law"] for a in ARTICLES if 690 <= a["id"] <= 1265} == {COMMERCIAL}
    assert all(a["law"] == DECREE and a["article"].startswith("النشاط عدد") for a in ARTICLES if a["id"] >= 1266)


def test_app_ships_the_same_laws():
    assert (ROOT / "app/assets/laws.json").read_bytes() == (ROOT / "data/laws.json").read_bytes()


def test_number_of_entries_per_law():
    assert list(Counter(a["law"] for a in ARTICLES).items()) == [
        ("قانون الاستثمار", 38),
        ("قانون المؤسسات الناشئة", 20),
        ("مجلة الشركات التجارية", 492),
        ("قانون السجل الوطني للمؤسسات", 64),
        (SELF_EMPLOYED, 16),
        (DECREE, 12 + 233 + 11),
        ("قانون تحسين مناخ الاستثمار", 38),
        ("الأمر الرئاسي عدد 317 لسنة 2022", 9),
        (COMMERCIAL, 576),
    ]


def test_labels_are_unique_in_each_law():
    assert max(Counter((a["law"], a["article"]) for a in ARTICLES).values()) == 1


def test_every_article_says_its_version_and_only_real_check_dates():
    unchecked = {"قانون الاستثمار", "قانون المؤسسات الناشئة", "قانون تحسين مناخ الاستثمار"}
    for a in ARTICLES:
        assert a["version"]
        expected = None if a["law"] in unchecked else "2026-12-25" if a["law"] == SELF_EMPLOYED else "2026-12-22"
        assert a["lastChecked"] == expected


def test_self_employed_law_has_the_current_amounts():
    law = of(SELF_EMPLOYED)
    amounts = law["الفصل 7"]["text"]
    assert "200 دينار" in amounts and "100 دينار" in amounts and "الصحفيين" in amounts
    assert "ابتداء من غرة جانفي من السنة الموالية لسنة الترسيم" not in amounts
    assert not re.search(r"0[.,]5|نصف بالمائة", amounts)
    assert "منذ مدة تساوي أو تفوق 10 سنوات" in law["الفصل 2"]["text"]
    assert law["الفصل 10"]["text"].endswith("ابتداء من غرة جانفي من السنة الموالية لسنة الشطب.")
    assert "2020" not in law["الفصل 7"]["text"] and "النص الأصلي" not in law["الفصل 7"]["lawTitle"]


def test_updated_articles_name_every_text_that_amended_them():
    by_id = {a["id"]: a for a in ARTICLES}
    for i in UPDATED:
        assert "عدد 79 لسنة 2022" in by_id[i]["amendedBy"]
        assert ("عدد 48 لسنة 2024" in by_id[i]["amendedBy"]) == (i in (614, 619, 622))
        assert not re.search(r"^[~!@]", by_id[i]["text"], re.M)


def test_original_2020_wording_stays_in_the_sources_only():
    original = (ROOT / "data/sources/auto.txt").read_text(encoding="utf-8")
    assert re.search(r"0[.,]5", original)


def test_repealed_and_not_yet_applicable_articles_are_marked():
    assert {a["id"] for a in ARTICLES if a.get("repealedBy")} == {621, 624, 625}
    assert {a["id"]: a["inForceFrom"] for a in ARTICLES if a.get("inForceFrom")} == {680: "2027-01-01"}


@pytest.mark.parametrize("annex, items", [
    (1, "10 11 17 18 37 38 41 46 49 51 54 55 93"),
    (3, "2 13 41 42 52 70 88 106 113 116"),
])
def test_licences_removed_in_2022_are_not_shown(annex, items):
    law = of(DECREE)
    assert not [i for i in items.split() if f"النشاط عدد {i} بالملحق عدد {annex}" in law]


def test_annex_2_was_abolished():
    assert not [a for a in of(DECREE) if a.endswith("بالملحق عدد 2")]


def test_licences_replaced_in_2022_have_their_conditions():
    law = of(DECREE)
    replaced = [f"النشاط عدد {i} بالملحق عدد 1" for i in ("32", "19 مكرر", "49 مكرر")]
    replaced += [f"النشاط عدد {i} بالملحق عدد 3" for i in range(24, 35)]
    for label in replaced:
        assert "317 لسنة 2022" in law[label]["amendedBy"], label
        assert "\nالشروط والوثائق المطلوبة:\n" in law[label]["text"], label
        assert "\nالمراجع القانونية:\n" in law[label]["text"], label


def test_only_the_annex_with_a_gap_says_it_is_incomplete():
    gaps = {"1": ("licenceAnnex1Incomplete", "عدد 38"), "3": ("licenceListIncomplete", "عدد 42")}
    app = json.loads((ROOT / "app/lib/l10n/app_ar.arb").read_text(encoding="utf-8"))
    for a in ARTICLES:
        annex = a["article"][-1] if a["article"].startswith("النشاط") else None
        assert a.get("notes", []) == ([gaps[annex][0]] if annex in gaps else []), a["article"]
    for annex, (key, missing) in gaps.items():
        article = next(a for a in ARTICLES if a.get("notes") == [key])
        for text in (app[key], format_articles([(article, 1.0)])):
            assert missing in text and "غير كاملة" in text
            assert "32" not in text.split("النص القانوني")[0].replace("عدد 32 بالملحق", "")


def test_commercial_code_has_no_repealed_article():
    law = of(COMMERCIAL)
    gone = [351, *range(359, 371), 406, 465]
    assert not [n for n in gone if f"الفصل {n}" in law]
    assert "الفصل 410 سابعا مكرر" in law and "الفصل 410 ثامنا مكرر" in law
    assert "\n" not in law["الفصل 377"]["text"]  # its second paragraph was repealed


def test_article_456_is_in_and_465_is_out():
    """Law 2016-71 repeals article 465, and says nothing of 456."""
    repeal = next(a["text"] for a in ARTICLES if a["law"] == "قانون الاستثمار" and a["article"] == "الفصل 36")
    assert "الفصل 465 من المجلة التجارية" in repeal and "456" not in repeal
    labels = [a["article"] for a in ARTICLES if a["law"] == COMMERCIAL]
    at = labels.index("الفصل 456")
    assert labels[at - 1: at + 2] == ["الفصل 455", "الفصل 456", "الفصل 457"]
    text = of(COMMERCIAL)["الفصل 456"]["text"].split("\n")
    assert len(text) == 6
    assert text[0].startswith("لا تقضي المحكمة بالمصادقة على برنامج مواصلة النشاط إلا إذا وافق عليه الدائنون")
    assert text[-1].endswith("أو التي كانت موضوع حلول أو دفعت من الغير.")


def test_every_licence_left_out_as_unclear_is_named():
    named = ["annex 1 no. 38", "annex 3 no. 42"]
    missing = json.loads((ROOT / "data/sources/manifest.json").read_text(encoding="utf-8"))["notFound"]
    assert all(any(n in m["why"].lower() for m in missing) for n in named)


def test_amendment_notes_are_kept_out_of_the_new_texts():
    for a in (a for a in ARTICLES if a["id"] > 689):
        assert not re.match(r"\((?:نقح|نقّح|أضيف|ألغي)", a["text"]), a["id"]
