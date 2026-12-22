"""Gemini first with a quick fallback, split texts, neighbours, follow-ups."""
import json
import logging
import time

import numpy as np
import pytest
import requests
from test_api import ask, events
from test_fallback import KEY, FakeResponse, FakeSession

from app import retrieval
from app.config import EMBEDDING_MODEL, Config
from app.data import load_articles
from app.embedder import EmbedError, HashEmbedder, OverBudget, RemoteEmbedder, SentenceTransformerEmbedder, TextBudget
from app.main import build_embedders, create_app
from app.providers import Route, embed_order, embed_route
from app.retrieval import (
    FAILED_BACKEND_REST_S,
    MAX_CHAT_CHARS,
    PART_CHARS,
    PART_SLACK,
    Retriever,
    add_neighbours,
    merge_follow_up,
    split_text,
)

ROUTE = Route("gemini", "https://g.example/v1", "gemini-embedding-001", KEY)
GEMINI = "gemini:gemini-embedding-001"


@pytest.fixture(scope="module")
def articles():
    return load_articles(Config().laws_path)


class Api:
    """A fake Gemini. After `indexed` is set, `on_question` answers instead."""

    def __init__(self, on_question=None):
        self.model = HashEmbedder(dims=64)
        self.on_question = on_question
        self.indexed = False
        self.sent = []

    def post(self, url, headers, json, timeout):  # noqa: A002 (same name as requests)
        self.sent.append(json["input"])
        if self.indexed and self.on_question:
            return self.on_question(timeout)
        rows = self.model.encode(json["input"]).tolist()
        return FakeResponse(payload={"data": [{"index": i, "embedding": r} for i, r in enumerate(rows)]})


class Clock:
    t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, seconds):
        self.t += seconds


class Local(HashEmbedder):
    """Stands for the sentence-transformers model."""

    name = "local-model"
    loads = 0

    def load(self):
        self.loads += 1


def with_gemini(articles, on_question=None, cache=None, **kw):
    clock, api = Clock(), Api(on_question)
    gemini = RemoteEmbedder(ROUTE, session=api, sleep=lambda s: None, **kw)
    r = Retriever(articles, [gemini, Local(), HashEmbedder()], cache, clock=clock, sleep=clock.sleep, spawn=lambda job: job())
    api.indexed = True
    api.sent.clear()
    clock.t += 100  # past the minute used by the index
    return r, api, clock


# ---------- Gemini first ----------


def test_default_order(monkeypatch):
    assert embed_order({}) == ["gemini", "local", "openrouter", "hash"]
    for key, first in (("k", GEMINI), ("", EMBEDDING_MODEL)):
        monkeypatch.setenv("FAKE_LLM", "1")
        monkeypatch.delenv("FAKE_EMBED", raising=False)
        monkeypatch.delenv("EMBED_PROVIDERS", raising=False)
        monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
        monkeypatch.setenv("GEMINI_API_KEY", key)
        assert build_embedders(Config.from_env())[0].name == first


def test_health_lists_gemini_first(tmp_path):
    cfg = Config(
        fake_llm=True, cache_dir=tmp_path, embed_order=("gemini", "hash"), embed_routes=(embed_route("gemini", {"GEMINI_API_KEY": KEY}),)
    )
    embedders = build_embedders(cfg)
    embedders[0]._http = Api()
    r = create_app(cfg, embedders).test_client().get("/api/health")
    assert r.json["embedders"][0] == GEMINI
    assert KEY not in r.get_data(as_text=True)


def test_the_local_model_is_ready_before_the_first_question(tmp_path, articles):
    r, _, _ = with_gemini(articles, cache=tmp_path)
    assert r.ready()[:2] == [GEMINI, "local-model"]
    again, api, _ = with_gemini(articles, cache=tmp_path)  # restart: vectors from the disk
    assert again.ready()[:2] == [GEMINI, "local-model"]
    assert again._backends[1].embedder.loads == 0  # only PRELOAD_LOCAL loads the model early


def test_missing_local_model_does_not_stop_the_server(tmp_path, articles):
    class Broken(Local):
        def encode(self, texts):
            raise EmbedError("no torch")

    r = Retriever(articles, [Broken(), HashEmbedder()], tmp_path)
    assert r.ready() == ["hash-3gram-512"]


@pytest.mark.parametrize(
    "answer,requests_sent",
    [
        (lambda timeout: FakeResponse(status=429), 1),
        (lambda timeout: FakeResponse(status=401), 1),
        (lambda timeout: FakeResponse(status=503), 2),
        (lambda timeout: (_ for _ in ()).throw(requests.ConnectionError()), 2),
    ],
)
def test_failing_gemini_falls_back_to_the_local_model(articles, answer, requests_sent):
    r, api, clock = with_gemini(articles, answer)
    assert r.search(articles[10]["text"][:300], 1)[0][0]["id"] == articles[10]["id"]
    assert r.last_backend == "local-model"
    assert len(api.sent) == requests_sent
    r.search("سؤال")
    assert len(api.sent) == requests_sent  # resting: the next question doesn't wait
    api.on_question = None
    clock.t += FAILED_BACKEND_REST_S
    r.search("سؤال")
    assert r.last_backend == GEMINI


def test_slow_gemini_falls_back_in_time(articles):
    def slow(timeout):
        assert timeout <= 0.3
        time.sleep(1)  # longer than the timeout, as a server that drips bytes would
        return FakeResponse(status=503)

    r, api, _ = with_gemini(articles, slow, question_timeout_s=0.3)
    started = time.monotonic()
    r.search("سؤال")
    assert time.monotonic() - started < 0.9
    assert r.last_backend == "local-model"
    time.sleep(1)
    assert len(api.sent) == 1  # no retry after the time is up


def test_default_wait_is_four_seconds_and_one_retry():
    e = RemoteEmbedder(ROUTE)
    assert (e.question_timeout_s, e.retries, e.timeout_s) == (4, 1, 20)


def test_real_local_embedder_loads_once(monkeypatch):
    import sys
    from types import SimpleNamespace

    made = []

    class Model:
        def __init__(self, name):
            made.append(name)

        def encode(self, texts, **kw):
            return np.ones((len(texts), 2))

    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=Model))
    e = SentenceTransformerEmbedder("m")
    e.load()
    e.encode(["x"])
    assert made == ["m"]


# ---------- the shared limit ----------


def test_questions_and_index_share_the_limit():
    clock = Clock()
    budget = TextBudget(100, clock, clock.sleep, index_limit=90)
    for _ in range(3):
        budget.take(30)
    assert clock.t == 0
    assert all(budget.try_take(2) for _ in range(5))
    assert not budget.try_take(1)  # a question never waits
    assert clock.t == 0
    budget.take(30)  # the index does
    assert clock.t >= 60


def test_question_over_the_limit_uses_the_local_model_without_rest(articles):
    r, api, clock = with_gemini(articles)
    used = [r.search("سؤال") and r.last_backend for _ in range(101)]
    assert used == [GEMINI] * 100 + ["local-model"]
    assert sum(map(len, api.sent)) == 100
    clock.t += 61
    r.search("سؤال")
    assert r.last_backend == GEMINI


def test_retries_count_in_the_limit():
    e = RemoteEmbedder(ROUTE, session=FakeSession(FakeResponse(status=503)), sleep=lambda s: None)
    room = iter([True, False])
    with pytest.raises(OverBudget):
        e.encode(["x"], allow=lambda n: next(room))


# ---------- split texts ----------


def test_split_loses_nothing_and_cuts_at_sentence_ends(articles):
    for a in articles:
        parts = split_text(a["text"])
        assert " ".join(" ".join(parts).split()) == " ".join(a["text"].split())
        assert all(0 < len(p) <= PART_CHARS for p in parts[:-1]) and len(parts[-1]) <= PART_CHARS + PART_SLACK
        if len(a["text"]) <= PART_CHARS:
            assert parts == [a["text"].strip()]


def test_split_rule_cases():
    line = "كلمة " * 100  # 500 characters
    assert split_text(f"{line.strip()}\n{line.strip()}\n{line.strip()}") == [line.strip()] * 3
    assert split_text(f"{line.strip()}. {line.strip()}. {line.strip()}.") == [line.strip() + "."] * 3
    assert split_text("") == [""]
    assert "".join(split_text("ا" * 1000)) == "ا" * 1000  # no space at all
    assert all(p.split() == ["كلمة"] * len(p.split()) for p in split_text("كلمة " * 300))  # never inside a word


def test_words_at_the_end_of_a_long_article_find_it(monkeypatch):
    monkeypatch.setattr(retrieval, "scoring_profile", lambda model: ((1.0, 0.0, 0.0, 0.0), retrieval.KEYWORD))
    filler = "تخضع هذه المؤسسة إلى مراقبة الوزارة المكلفة بالمالية وفق أحكام القانون الجاري به العمل. "
    long = {"id": 1, "text": filler * 18 + "يمنع استيراد الدراجات الهوائية المستعملة."}
    others = [{"id": i, "text": f"يمنع على الوكيل عدد {i} استيراد المعدات الصناعية بأموال الشركة."} for i in range(2, 9)]
    question = "هل يمنع استيراد الدراجات الهوائية المستعملة؟"
    new, old = (
        {a["id"]: (a, score) for a, score in Retriever([*others, long], HashEmbedder(), split=split).search(question, 8)}
        for split in (True, False)
    )
    assert len(new) == 8 and new[1][0] is long  # each once, whole
    assert new[1][1] > old[1][1] and all(new[i][1] == pytest.approx(old[i][1]) for i in range(2, 9))


def test_only_remote_models_search_split_texts(tmp_path, articles):
    r, _, _ = with_gemini(articles, cache=tmp_path)
    assert [b.split for b in r._backends] == [True, False, False]
    # The local indexes that come with the repository fit the data: nothing to rebuild.
    shipped = {p.name for p in Config().cache_dir.glob("embeddings-*.npz")}
    server = Retriever(articles, [SentenceTransformerEmbedder(EMBEDDING_MODEL), HashEmbedder()], Config().cache_dir)
    assert {server._path(b.embedder).name for b in server._backends} <= shipped


def test_new_splitting_rule_rebuilds_the_saved_index(tmp_path, articles, monkeypatch):
    Retriever(articles, HashEmbedder(), tmp_path, split=True)
    Retriever(articles, HashEmbedder(), tmp_path, split=True)
    assert len(list(tmp_path.glob("*.npz"))) == 1
    monkeypatch.setattr(retrieval.split_text, "__defaults__", (300, 100))
    Retriever(articles, HashEmbedder(), tmp_path, split=True)
    assert len(list(tmp_path.glob("*.npz"))) == 2


def test_repealed_articles_are_not_sent_as_neighbours(articles):
    r = Retriever(articles, HashEmbedder())
    repealed = {articles[i]["id"] for i in r.repealed}
    assert repealed
    for i in r.repealed:
        for n in (i - 1, i + 1):
            if n not in r.repealed:
                sent = {a["id"] for a, _ in r.search_for_chat(articles[n]["text"][:200])}
                assert not sent & repealed


def test_more_laws_can_be_added(articles):
    new = {**articles[0], "id": 5000, "law": "قانون جديد", "chapter": None, "section": None, "text": "تربية النحل في الواحات."}
    r = Retriever([*articles, new], HashEmbedder())
    assert r.search_for_chat("تربية النحل في الواحات", None)[0][0]["id"] == 5000


# ---------- neighbours ----------


def art(i, size=100, **place):
    return {"id": i, "text": "ن" * size, "law": "ق", "chapter": "1", "section": None, **place}


def test_neighbours_stay_in_the_same_place():
    laws = [art(1), art(2), art(3), art(4, chapter="2"), art(5, chapter="2", section="أ"), art(6, law="ق2", chapter="2", section="أ")]
    assert add_neighbours(laws, [1]) == [1, 2, 0]
    assert add_neighbours(laws, [2]) == [2, 1]
    assert add_neighbours(laws, [3]) == [3]
    assert add_neighbours(laws, [4]) == [4]
    assert add_neighbours(laws, [2, 1]) == [2, 1, 0]


def test_neighbours_of_the_strongest_first_up_to_the_limits():
    laws = [art(i) for i in range(40)]
    assert add_neighbours(laws, [10, 20, 30, 5, 35]) == [10, 20, 30, 5, 35, 11, 9, 21, 19, 31]
    laws[11]["text"] = "ن" * 7000
    assert add_neighbours(laws, [10, 20]) == [10, 20, 9, 21, 19]  # too long: skipped
    big = [art(i, 2000) for i in range(40)]
    assert add_neighbours(big, [1, 9, 17, 25, 33]) == [1, 9, 17, 25, 33]  # the best are never cut


def test_chat_limits_on_the_real_articles(articles):
    r = Retriever(articles, HashEmbedder())
    for a in articles[::7]:
        question = a["text"][:200]
        best = [x["id"] for x, _ in r.search(question)]
        sent = [x for x, _ in r.search_for_chat(question)]
        ids = [x["id"] for x in sent]
        assert ids[:5] == best and 5 <= len(ids) <= 10 and len(set(ids)) == len(ids)
        assert len(ids) == 5 or sum(len(x["text"]) for x in sent) <= MAX_CHAT_CHARS


# ---------- follow-ups ----------


def test_merge_leans_on_the_previous_question_only_when_short():
    latest, both = np.array([1.0, 0.0]), np.array([0.0, 1.0])
    np.testing.assert_allclose(merge_follow_up(latest, both, "وبالنسبة لشركة ذات مسؤولية محدودة؟"), [0.5, 0.5])
    np.testing.assert_allclose(merge_follow_up(latest, both, "ما هي مهام " + "الهيئة " * 6), [0.8, 0.2])


def test_follow_up_sends_both_texts_in_one_request(articles):
    r, api, _ = with_gemini(articles)
    r.search_for_chat("وفي شركة المفاوضة؟", "كيف يعزل الوكيل؟")
    assert api.sent == [["وفي شركة المفاوضة؟", "كيف يعزل الوكيل؟\nوفي شركة المفاوضة؟"]]
    api.sent.clear()
    r.search_for_chat("كيف يعزل الوكيل؟", "كيف يعزل الوكيل؟")  # the same question again
    r.search_for_chat("كيف يعزل الوكيل؟", "")
    assert api.sent == [["كيف يعزل الوكيل؟"]] * 2


def test_follow_up_keeps_its_topic_in_chat_only(citing_client, caplog):
    client = citing_client
    first = "هل يمكن لشريك في SARL أن يبيع حصصه لشخص أجنبي عن الشركة؟"
    history = [{"role": "user", "content": first}, {"role": "assistant", "content": "جواب"}]
    follow_up = "وفي شركة المفاوضة؟"

    def sources(resp):
        return [s["id"] for s in events(resp)[-2]["sources"]]

    with caplog.at_level(logging.DEBUG):
        assert 118 in sources(ask(client, follow_up, history))
    assert 118 not in sources(ask(client, follow_up))
    assert 118 not in [a["id"] for a in client.post("/api/search", json={"query": follow_up}).json["results"]]
    assert first not in caplog.text and follow_up not in caplog.text


def test_the_investment_incentives_question_gets_article_19(citing_client):
    r = ask(citing_client, "ما هي الحوافز في قانون الاستثمار؟")
    assert 19 in [s["id"] for s in events(r)[-2]["sources"]]


def test_eval_files_name_real_articles(articles):
    ids = {a["id"] for a in articles}
    pairs = json.loads((Config().laws_path.parent / "eval" / "followups.json").read_text(encoding="utf-8"))
    assert {p["kind"] for p in pairs} == {"follow_up", "new_topic"} and len(pairs) >= 20
    assert all(p["articleIds"] and set(p["articleIds"]) <= ids for p in pairs)
