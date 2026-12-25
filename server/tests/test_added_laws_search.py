"""Search and refusals once the Commercial Code and the licences are in the data."""
import json
from pathlib import Path

import pytest

from app.embedder import HashEmbedder
from app.main import chat_search
from app.relevance import EvidenceFilter
from app.retrieval import Retriever

DATA = Path(__file__).resolve().parents[2] / "data"
ARTICLES = json.loads((DATA / "laws.json").read_text(encoding="utf-8"))
NEW_QUESTIONS = json.loads((DATA / "eval/questions-new-laws.json").read_text(encoding="utf-8"))
REPEALED = {a["id"] for a in ARTICLES if a.get("repealedBy")}


@pytest.fixture(scope="module")
def search():
    return Retriever(ARTICLES, HashEmbedder())


def test_no_question_on_the_new_laws_is_refused_as_off_topic():
    assert [q["question"] for q in NEW_QUESTIONS if chat_search(q["question"], []) is None] == []


@pytest.mark.parametrize("question", [
    "ماذا يقول الفصل 9 من مرسوم المبادر الذاتي؟",
    "الفصل 12 من مرسوم المبادر الذاتي",
    "الفصل 13 من مرسوم المبادر الذاتي",
    *(a["text"][:200] for a in ARTICLES if a["id"] in REPEALED),
])
def test_repealed_articles_are_never_sent_even_when_cited(search, question):
    assert not REPEALED & {a["id"] for a, _ in search.search(question, 20)}
    assert not REPEALED & {a["id"] for a, _ in search.search_for_chat(question)}


@pytest.mark.parametrize("question, law", [
    ("ما هي مسؤولية الناقل عن ضياع البضاعة؟", "المجلة التجارية"),
    ("ما هي عقوبة إصدار شيك بدون رصيد؟", "المجلة التجارية"),
    ("كيف يتم رهن الأصل التجاري؟", "المجلة التجارية"),
    ("ما هي شروط الترخيص لفتح صيدلية؟", "الأمر الحكومي عدد 417 لسنة 2018"),
])
def test_questions_naming_a_new_subject_reach_its_law(search, question, law):
    assert law in {a["law"] for a, _ in search.search(question, 3)}


@pytest.mark.parametrize("question", [
    "كم عدد الشركاء في الشركة ذات المسؤولية المحدودة؟", "كيف يعزل وكيل الشركة؟", "ما هو نظام المبادر الذاتي؟",
])
def test_other_questions_are_not_crowded_by_the_new_laws(search, question):
    assert all(a["id"] <= 689 for a, _ in search.search(question, 5))


def test_a_licence_is_found_by_its_label(search):
    question = "ما هي شروط النشاط عدد 32 بالملحق عدد 1؟"
    kept = EvidenceFilter(ARTICLES).select(question, search.search_for_chat(question))
    assert kept[0][0]["article"] == "النشاط عدد 32 بالملحق عدد 1"
