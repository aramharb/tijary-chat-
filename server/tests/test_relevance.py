import json

import pytest

from app.llm import RESET, LlmError
from app.glossary import expand
from app.config import Config
from app.main import chat_search, create_app
from app.prompt import NO_EVIDENCE, SECOND_LOOK
from app.relevance import EvidenceFilter, OUT_OF_SCOPE, in_scope, is_follow_up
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


# ---------- follow-ups that name no business term ----------

TOPIC = "ما هي منحة المؤسسة الناشئة؟"
# Off-topic follow-ups that name no subject on the refusal list.
KNOWN_PASSES = {"et combien coûte un iPhone ?", "وكيف أتعلم الإنجليزية؟", "and can you help with my homework?"}


def eval_pairs(name):
    return json.loads((Config().laws_path.parent / "eval" / name).read_text(encoding="utf-8"))


def users(*questions):
    """A history with an answer after each question."""
    return [t for q in questions for t in ({"role": "user", "content": q}, {"role": "assistant", "content": "جواب"})]


def test_follow_ups_once_refused_are_searched_with_their_topic():
    pairs = [p for p in eval_pairs("followups.json") if p["kind"] == "follow_up" and not in_scope(p["question"])]
    assert len(pairs) == 8
    for p in pairs:
        assert chat_search(p["question"], users(p["previous"])) == (f"{p['question']} {p['previous']}", "")


@pytest.mark.parametrize("text", [
    "وشكون يخلصها؟", "و كم تدوم؟", "فهل يمكن الرفض؟", "فما هي المدة؟", "وقداش تكلّف؟", "وللأجانب؟", "ولو رفضوا؟",
    "ما هي الوثائق؟", "وفي أي يوم تنعقد؟", "et pour les étrangers ?", "et les délais, merci ?",
    "and if they refuse?", "What about foreigners?",
    # "ما هي" in one word
    "وماهي المدة؟", "وماهو الأجل؟", "ماهي الوثائق؟", "وماهي مدة مهمته؟",
    # a filler first
    "باهي وقداش تكلف؟", "طيب وكم المدة؟", "ok et combien ça coûte ?", "So how much does it cost?",
    "Mais s'il y a des dettes ?", "ولكن ماذا إن رفضوا؟",
    # dialect connectors
    "وشحال ياخذ وقت؟", "وينجم يعملها وحدو؟", "وتنجم تعاونني؟", "ونجم نعملها وحدي؟", "ولازم نمشي للنوتير؟",
    "ويلزم حضوره؟", "وعلاه؟", "وفما استثناءات؟", "وماذا لو كان أجنبيا؟",
    # very short
    "علاش؟", "لماذا؟", "كيفاش؟", "كيف؟", "متى؟", "Pourquoi ?", "why?", "how?", "Comment ?", "quand ?", "when?",
    "ثم ماذا؟", "اشرح أكثر", "أعطني مثالا", "explique", "un exemple", "give me an example",
    "شكون يدفع؟", "combien ça coûte ?", "how much does it cost?", "قداش تكلف؟",
    # who pays, and people from abroad
    "وعلى نفقة من؟", "وإذا كان إيطاليا مقيما في ألمانيا؟", "and foreigners living in Germany?",
    "وفي ليبيا للتونسيين؟",
])
def test_follow_up_wording(text):
    assert is_follow_up(text)


@pytest.mark.parametrize("text", [
    "وصفة سهلة؟", "وزير المالية؟", "وقت الصلاة؟", "والدي مريض", "والله لا أعرف", "وفاة شخص", "فما مطعم باهي هنا؟",
    "étranger ?", "android ou iPhone ?", "شكرا", "et merci", "ومن هو رئيس الجمهورية؟",
    "وفي فرنسا؟", "وما هي شروط الطلاق؟", "وهل يعاقب عليه قانون العقوبات؟",
    "وهل يمكن له أن يرفض ذلك إذا طلبت منه الموافقة؟",  # too long
    "من فاز بكأس العالم؟", "ok", "باهي", "merci", "s'il vous plaît", "ok et merci", "باهي ومن فاز في الماتش؟",
    "لماذا السماء زرقاء؟", "how to learn English?", "كيف حالك؟",
])
def test_not_a_follow_up(text):
    assert not is_follow_up(text)


def test_chain_of_follow_ups_keeps_its_topic():
    assert chat_search("وكم تدوم؟", users(TOPIC, "وشكون يخلصها؟")) == (f"وكم تدوم؟ {TOPIC}", "")
    # The nearest business question wins.
    newer = "كيف يعزل الوكيل؟"
    assert chat_search("وكم تدوم؟", users(TOPIC, newer, "وشكون يقرر؟"))[0].endswith(newer)
    # An unrelated question in between ends the topic.
    for between in ("من فاز بكأس العالم؟", "وكم درجة الحرارة؟"):
        assert chat_search("وكم تدوم؟", users(TOPIC, between)) is None


@pytest.mark.parametrize("text", [
    "شكرا", "merci", "thanks", "باهي", "ok", "ما فهمتش", "لم أفهم", "ok, merci !",
])
def test_small_talk_keeps_the_topic_but_is_no_question(text):
    assert chat_search("وكم تدوم؟", users(TOPIC, text)) == (f"وكم تدوم؟ {TOPIC}", "")
    assert chat_search(text, users(TOPIC)) is None


def test_question_about_a_foreign_partner_is_accepted():
    assert chat_search("وإذا كان الشريك إيطالي؟", users(TOPIC))


def test_follow_up_without_a_business_topic_is_refused():
    for history in ([], users("كيف نعمل كعكة؟"), users("وكم تدوم؟"), [{"role": "assistant", "content": TOPIC}]):
        assert chat_search("وشكون يخلصها؟", history) is None


def test_off_topic_follow_ups_are_refused():
    pairs = eval_pairs("followups-off-topic.json")
    assert len(pairs) >= 15 and all(in_scope(p["previous"]) for p in pairs)
    passed = {p["question"] for p in pairs if chat_search(p["question"], users(p["previous"]))}
    assert passed <= KNOWN_PASSES


def test_accepted_follow_up_reaches_the_model_with_its_topic(cfg):
    prompts = []

    class Keep:
        def stream(self, messages):
            prompts.append(messages[-1]["content"])
            yield "جواب"

    client = create_app(cfg, llm=Keep()).test_client()
    ask(client, "وشكون يخلصها؟", history=users(TOPIC)).get_data()
    assert f"سياق المتابعة: {TOPIC}" in prompts[0] and "النص القانوني:" in prompts[0]
    # The search page has no conversation, so it still refuses.
    body = {"query": "وشكون يخلصها؟", "messages": users(TOPIC)}
    assert client.post("/api/search", json=body).json == {"results": []}


class Scripted:
    """Plays one answer per call and keeps the prompts."""

    def __init__(self, *answers):
        self.answers, self.prompts = list(answers), []

    def stream(self, messages):
        self.prompts.append(messages[-1]["content"])
        for item in self.answers.pop(0):
            if isinstance(item, Exception):
                raise item
            yield item


CAPITAL = "ما هو الحد الأدنى لرأس مال الشركة ذات المسؤولية المحدودة؟"
ARTICLE_92 = "**الفصل 92 من مجلة الشركات التجارية** لا يحدد مبلغا."


def shown(reply):
    """What the user reads in the end."""
    text = ""
    for e in reply:
        text = "" if e["type"] == "reset" else text + e.get("text", "")
    return text


def test_refusal_gets_a_second_look_with_the_best_articles(cfg):
    llm = Scripted([NO_EVIDENCE[:9], NO_EVIDENCE[9:]], [ARTICLE_92])
    reply = events(ask(create_app(cfg, llm=llm).test_client(), CAPITAL))
    assert shown(reply) == ARTICLE_92
    assert all(NO_EVIDENCE[:9] not in e.get("text", "") for e in reply)  # the refusal never flashes by
    assert [s["id"] for s in reply[-2]["sources"]] == [154]
    first, second = llm.prompts
    assert SECOND_LOOK not in first and SECOND_LOOK in second
    assert second.count("النص القانوني: ") == 5 < first.count("النص القانوني: ")


@pytest.mark.parametrize("again", [
    [NO_EVIDENCE + " **الفصل 92 من مجلة الشركات التجارية**"], [LlmError("down")], [ARTICLE_92, LlmError("down")],
])
def test_second_refusal_or_failure_stays_a_refusal(cfg, again):
    llm = Scripted([NO_EVIDENCE], again)
    reply = events(ask(create_app(cfg, llm=llm).test_client(), CAPITAL))
    assert shown(reply) == NO_EVIDENCE and len(llm.prompts) == 2
    assert reply[-2]["sources"] == [] and reply[-1]["type"] == "done"


def test_an_answer_is_asked_for_once(cfg):
    llm = Scripted([" ", NO_EVIDENCE[:12], RESET, "النصوص ", ARTICLE_92])
    reply = events(ask(create_app(cfg, llm=llm).test_client(), CAPITAL))
    assert shown(reply) == "النصوص " + ARTICLE_92 and len(llm.prompts) == 1
    assert [s["id"] for s in reply[-2]["sources"]] == [154]


@pytest.mark.parametrize("words", [
    "النصوص القانونية المتاحة لا تكفي للإجابة عن سؤالك. يرجى مراجعة الرائد الرسمي.",
    "النصوصف المتاحة لا تكفي للإجابة عن سؤالك.",
    "النصوص المتاحة لا تكفي للإجابة على هذا السؤال",
    "النصوص المتاحة غير كافية للإجابة عن سؤالك.\nتنبيه عام.",
])
def test_reworded_refusal_gets_a_second_look(cfg, words):
    llm = Scripted(list(words), [ARTICLE_92])
    reply = events(ask(create_app(cfg, llm=llm).test_client(), CAPITAL))
    assert shown(reply) == ARTICLE_92 and len(llm.prompts) == 2
    assert all("النصو" not in e.get("text", "") for e in reply)


@pytest.mark.parametrize("words", [
    "النصوص المتاحة لا تكفي لتحديد مبلغ، لكن " + ARTICLE_92,
    "النصوص المتاحة لا تكفي للإجابة عن سؤالك كاملا، لكن " + ARTICLE_92,
    "النصوص المتاحة تترك التحديد للعقد. " + ARTICLE_92,
    "النص واضح. " + ARTICLE_92,
])
def test_partial_answer_is_not_a_refusal(cfg, words):
    llm = Scripted(list(words))
    reply = events(ask(create_app(cfg, llm=llm).test_client(), CAPITAL))
    assert shown(reply) == words and len(llm.prompts) == 1
    assert [s["id"] for s in reply[-2]["sources"]] == [154]
