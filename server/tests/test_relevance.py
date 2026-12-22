import pytest

from app.llm import RESET
from app.glossary import expand
from app.main import create_app
from app.prompt import NO_EVIDENCE
from app.relevance import EvidenceFilter, OUT_OF_SCOPE, in_scope
from app.retrieval import Retriever
from test_api import ask, events


@pytest.mark.parametrize("text", [
    "كم يلزم رأس مال لفتح شركة؟", "شنوّة شروط الSARL؟", "شنية شروط الباتيندة؟",
    "Comment obtenir le label startup ?", "How do I register a company in Tunisia?",
    "ما هي حقوق الشريك عند الطلاق؟", "أنا مقيم في فرنسا وأريد بعث شركة تونسية",
    "اشرح الفصل ١٥ مكرّر من قانون الاستثمار", "كيف أفتح محلا؟", "كيف أفتح حسابا بالعملة الأجنبية؟",
])
def test_business_intent(text):
    assert in_scope(text)


@pytest.mark.parametrize("text", [
    "كم درجة الحرارة؟", "من فاز في مباراة كرة القدم؟", "كيف نعمل كعكة؟",
    "ما هي شروط الطلاق؟", "كيف أؤسس شركة في فرنسا؟", "ما هو قانون نيوتن؟",
    "What is the capital of Italy?", "Quelle est la météo ?", "Write a poem about a startup",
    "اكتبلي شعار لشركة", "حل المعادلة 2+2", "من هو رئيس تونس؟",
    "ما شروط رخصة السياقة؟", "من هو مؤسس الدولة التونسية؟", "اكتب كود بايثون لإدارة شركة",
])
def test_unrelated_intent(text):
    assert not in_scope(text)


@pytest.mark.parametrize("text", [
    "اشرح الفصل 6 من المجلة الجزائية", "ما هو الفصل 1 من الدستور؟",
    "الفصل 10 من مجلة الأحوال الشخصية", "الفصل 3 من قانون العقوبات",
])
def test_numbered_articles_outside_collection(text):
    assert not in_scope(text)


def test_english_question_has_arabic_evidence_terms():
    query = "What is the procedure to register a company?"
    assert "الضريبة" not in expand(query)
    assert "الضريبة" in expand("Taux IS")
    row = dict(id=1, article="الفصل 1", text="ترسيم الشركة في السجل")
    assert EvidenceFilter([row]).select(query, [(row, .75)]) == [(row, .75)]


def test_scope_gate_does_not_call_retrieval_or_provider(cfg, monkeypatch):
    def forbidden(*args):
        pytest.fail("unrelated input left the local gate")

    monkeypatch.setattr(Retriever, "search", forbidden)
    monkeypatch.setattr(Retriever, "search_for_chat", forbidden)
    client = create_app(cfg, llm=type("Forbidden", (), {"stream": forbidden})()).test_client()
    query = "من فاز بكأس العالم؟"
    reply = events(ask(client, query, history=[{"role": "user", "content": "ما شروط تأسيس شركة؟"}]))
    assert reply == [{"type": "delta", "text": OUT_OF_SCOPE},
                     {"type": "sources", "sources": []}, {"type": "done"}]
    assert client.post("/api/search", json={"query": query}).json == {"results": []}


def test_filter_keeps_only_supported_distinct_candidates():
    first = dict(id=1, article="الفصل 1", law="قانون الاستثمار", text="الاستثمار حر")
    duplicate = dict(first, id=2, text="الاستثمار  حر")
    weak = dict(first, id=3, text="إجراءات الاستثمار")
    unrelated = dict(first, id=4, text="اجتماع الجلسة العامة")
    check = EvidenceFilter([first, duplicate, weak, unrelated])
    assert check.select("الاستثمار", [(first, .9), (duplicate, .85), (weak, .15)]) == [(first, .9)]
    assert check.select("الاستثمار", [(first, .01), (unrelated, .98)]) == []


def test_empty_evidence_stops_before_provider(cfg):
    class Forbidden:
        def stream(self, messages):
            pytest.fail("no evidence should mean no LLM call")

    client = create_app(cfg, llm=Forbidden()).test_client()
    q = "اشرح الفصل 99999 من قانون الاستثمار"
    ev = events(ask(client, q))
    assert ev[0]["text"] == NO_EVIDENCE
    assert ev[-2]["sources"] == []
    assert ev[-1]["type"] == "done"


def test_exact_citation_reaches_model_alone(cfg):
    class Check:
        def stream(self, messages):
            prompt = messages[-1]["content"]
            assert prompt.count("النص القانوني:") == 1
            yield "**الفصل 15 مكرر من قانون الاستثمار**"

    client = create_app(cfg, llm=Check()).test_client()
    ev = events(ask(client, "اشرح الفصل ١٥ مكرّر من قانون الاستثمار"))
    assert [s["id"] for s in ev[-2]["sources"]] == [677]


def test_source_cards_only_track_final_answer(cfg, monkeypatch):
    rows = [(dict(id=n, article=f"الفصل {n}", law="قانون الاستثمار", text=f"الاستثمار {n}"), .8)
            for n in (1, 2, 3)]

    def retrieve(self, query, previous, count, *limits):
        assert count == 5
        return rows

    class Retry:
        def stream(self, messages):
            yield "**الفصل 1 من قانون الاستثمار**"
            yield RESET
            yield "**الفصل 2 من "
            yield "قانون الاستثمار**"

    monkeypatch.setattr(Retriever, "search_for_chat", retrieve)
    client = create_app(cfg, llm=Retry()).test_client()
    reply = events(ask(client, "ما هو الاستثمار؟"))
    assert [s["id"] for s in reply[-2]["sources"]] == [2]


def test_exact_reference_can_fall_back_to_text_but_not_legal_advice(cfg):
    class Abstain:
        def stream(self, messages):
            yield NO_EVIDENCE

    client = create_app(cfg, llm=Abstain()).test_client()
    reply = events(ask(client, "اشرح الفصل ١٥ مكرر من قانون الاستثمار"))
    article = client.get("/api/articles/677").json
    assert article["text"] in reply[-3]["text"]
    assert reply[-2]["sources"][0]["id"] == 677
    other = events(ask(client, "هل الفصل 15 مكرر من قانون الاستثمار يسمح ببيع الأسهم؟"))
    assert other[-2]["sources"] == []
