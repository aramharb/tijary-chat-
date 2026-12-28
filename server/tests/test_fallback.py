"""Provider fallback for answers and search: nothing is lost when one fails."""
import json
import logging

import numpy as np
import pytest
import requests
from test_api import ask, events

from app.config import Config
from app.data import load_articles
from app.embedder import EmbedError, HashEmbedder, RemoteEmbedder
from app.llm import RESET, WAITING, ChainSettings, LlmChain, LlmError, OpenAICompatClient
from app.main import build_embedders, build_llm, create_app
from app.providers import CATALOG, Route, embed_order, embed_route, llm_routes, model_size_b
from app.retrieval import Retriever

KEY = "sk-test-not-real-1234"
QUESTION = "سؤال سري عن الشركة"


# ---------- helpers ----------


class Scripted:
    """A fake route: each call plays the next script (list of chunks, or an error)."""

    def __init__(self, label, *scripts):
        self.label = label
        self.scripts = list(scripts)
        self.calls = []

    def stream(self, messages):
        self.calls.append(messages)
        script = self.scripts.pop(0) if self.scripts else LlmError("server", 500)
        if isinstance(script, Exception):
            raise script
        for item in script:
            if isinstance(item, Exception):
                raise item
            yield item


def chain(*clients, **settings):
    clock = {"t": 0.0}

    def sleep(s):
        clock["t"] += s

    c = LlmChain(list(clients), ChainSettings(**settings), clock=lambda: clock["t"], sleep=sleep)
    return c, clock


def run(c, messages=None):
    return list(c.stream(messages or [{"role": "user", "content": QUESTION}]))


def text_of(items):
    return "".join(i for i in items if isinstance(i, str))


# ---------- the answer chain ----------


def test_server_errors_retry_then_move_to_next_provider_with_same_question():
    a = Scripted("a", LlmError("server", 503), LlmError("timeout"))
    b = Scripted("b", ["جواب ", "كامل"])
    c, clock = chain(a, b)
    msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": QUESTION}]
    out = run(c, msgs)
    assert text_of(out) == "جواب كامل"
    assert len(a.calls) == 2  # one retry on the same route
    assert a.calls[0] == a.calls[1] == b.calls[0] == msgs  # the question is never dropped
    assert WAITING in out and RESET not in out
    assert clock["t"] > 0  # it backed off before retrying
    assert c.last_label == "b"


def test_long_rate_limit_skips_and_rests_the_route():
    a = Scripted("a", LlmError("rate_limited", 429, retry_after=3600), ["x"])
    b = Scripted("b", ["ok"], ["ok again"])
    c, clock = chain(a, b)
    assert text_of(run(c)) == "ok"
    assert c.resting() == ["a"]
    assert text_of(run(c)) == "ok again"
    assert len(a.calls) == 1  # still resting: not asked again
    clock["t"] += 4000
    assert c.resting() == []


def test_short_rate_limit_waits_and_retries_same_route():
    a = Scripted("a", LlmError("rate_limited", 429, retry_after=2), ["after wait"])
    b = Scripted("b", ["never"])
    c, clock = chain(a, b)
    assert text_of(run(c)) == "after wait"
    assert clock["t"] == pytest.approx(2)
    assert b.calls == []


@pytest.mark.parametrize("kind,status", [("auth", 401), ("not_found", 404), ("payment", 402)])
def test_broken_routes_rest_long(kind, status):
    a = Scripted("a", LlmError(kind, status))
    b = Scripted("b", ["ok"])
    c, _ = chain(a, b)
    assert text_of(run(c)) == "ok"
    assert len(a.calls) == 1
    assert "a" in c.resting()


def test_broken_stream_resets_and_restarts_on_next_provider():
    a = Scripted("a", ["نصف ", "جواب", LlmError("cut")], ["مرة ", LlmError("cut")])
    b = Scripted("b", ["جواب ", "جديد"])
    c, _ = chain(a, b)
    out = run(c)
    # Everything after the last RESET is the answer the app keeps.
    last = len(out) - 1 - out[::-1].index(RESET)
    assert text_of(out[last + 1 :]) == "جواب جديد"
    assert out.count(RESET) == 2


def test_unexpected_client_bug_does_not_end_the_chain():
    a = Scripted("a", ValueError("bug"))
    b = Scripted("b", ["ok"])
    c, _ = chain(a, b, retries_per_route=0)
    assert text_of(run(c)) == "ok"


def test_every_provider_failing_raises_after_the_attempt_budget():
    a = Scripted("a", *[LlmError("server", 500)] * 5)
    b = Scripted("b", *[LlmError("server", 500)] * 5)
    c, _ = chain(a, b, max_attempts=3)
    with pytest.raises(LlmError):
        run(c)
    assert len(a.calls) + len(b.calls) == 3


def test_all_resting_routes_are_still_tried():
    a = Scripted("a", LlmError("auth", 401), ["back"])
    c, _ = chain(a)
    with pytest.raises(LlmError):
        run(c)
    assert text_of(run(c)) == "back"


# ---------- the HTTP client ----------


class FakeResponse:
    def __init__(self, status=200, lines=(), headers=None, payload=None, raise_after=None):
        self.status_code = status
        self.headers = headers or {}
        self._lines = list(lines)
        self._payload = payload
        self._raise_after = raise_after
        self.encoding = None
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.closed = True

    def iter_lines(self, decode_unicode=False):
        for i, line in enumerate(self._lines):
            if self._raise_after is not None and i == self._raise_after:
                raise requests.ConnectionError("reset by peer")
            yield line

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []

    def post(self, url, **kw):
        self.requests.append((url, kw))
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def delta(text, finish=None):
    return "data: " + json.dumps({"choices": [{"delta": {"content": text}, "finish_reason": finish}]})


ROUTE = Route("groq", "https://api.example/v1", "m1", KEY)


def client_for(*responses):
    session = FakeSession(*responses)
    return OpenAICompatClient(ROUTE, session=session), session


def test_client_streams_and_sends_key_only_in_header():
    c, s = client_for(FakeResponse(lines=[": keep-alive", delta("مرحبا"), "", delta(" بك", "stop"), "data: [DONE]"]))
    assert "".join(c.stream([{"role": "user", "content": "q"}])) == "مرحبا بك"
    url, kw = s.requests[0]
    assert url == "https://api.example/v1/chat/completions"
    assert kw["headers"]["Authorization"] == f"Bearer {KEY}"
    assert kw["json"]["model"] == "m1" and kw["json"]["stream"] is True
    assert KEY not in json.dumps(kw["json"])


@pytest.mark.parametrize(
    "status,kind", [(429, "rate_limited"), (401, "auth"), (403, "auth"), (402, "payment"), (404, "not_found"), (400, "bad_request"), (502, "server")]
)
def test_client_maps_http_status(status, kind):
    c, _ = client_for(FakeResponse(status=status, headers={"Retry-After": "7"}))
    with pytest.raises(LlmError) as e:
        list(c.stream([]))
    assert e.value.kind == kind
    if status == 429:
        assert e.value.retry_after == 7
    assert KEY not in str(e.value)


def test_client_errors_for_timeout_empty_cut_and_inline_error():
    c, _ = client_for(requests.ReadTimeout("slow"))
    with pytest.raises(LlmError, match="timeout"):
        list(c.stream([]))
    c, _ = client_for(FakeResponse(lines=["data: [DONE]"]))
    with pytest.raises(LlmError, match="empty"):
        list(c.stream([]))
    c, _ = client_for(FakeResponse(lines=[delta("نصف"), delta(" جواب")]))  # no end marker
    with pytest.raises(LlmError, match="cut"):
        list(c.stream([]))
    c, _ = client_for(FakeResponse(lines=[delta("نصف"), delta("x")], raise_after=1))
    with pytest.raises(LlmError, match="cut"):
        list(c.stream([]))
    c, _ = client_for(FakeResponse(lines=['data: {"error": {"code": 429, "message": "slow down"}}']))
    with pytest.raises(LlmError) as e:
        list(c.stream([]))
    assert e.value.kind == "rate_limited"


# ---------- provider settings ----------


def test_routes_only_for_providers_with_keys():
    env = {"GROQ_API_KEY": "g", "OPENROUTER_API_KEY": "o", "CEREBRAS_API_KEY": ""}
    providers = {r.provider for r in llm_routes(env)}
    assert providers == {"openrouter", "groq"}


def test_default_order_is_flash_lite_then_biggest_model_first_down_to_7b():
    env = {f"{n.upper()}_API_KEY": "k" for n in ("openrouter", "groq", "cerebras", "gemini", "mistral")}
    labels = [r.label for r in llm_routes(env)]
    assert labels == [
        "gemini:gemini-flash-lite-latest",  # closest to the article text
        "gemini:gemini-3.1-flash-lite",
        "openrouter:z-ai/glm-5.3:free",
        "openrouter:nvidia/nemotron-3-ultra-550b-a55b:free",
        "groq:openai/gpt-oss-120b",
        "cerebras:gpt-oss-120b",
        "gemini:gemini-flash-latest",  # size not published
        "openrouter:google/gemma-4-31b-it:free",
        "groq:qwen/qwen3.8-27b",
        "cerebras:qwen-3.8-27b",
        "openrouter:google/gemma-4-26b-a4b-it:free",
        "mistral:mistral-small-latest",
        "groq:allam-2-7b",
    ]
    sizes = [model_size_b(r.model) for r in llm_routes(env)]
    known = [s for s in sizes if s is not None]
    assert known == sorted(known, reverse=True)
    assert min(known) >= 7
    assert "openrouter:openrouter/free" not in labels  # may pick models under 7B


def test_without_a_gemini_key_the_biggest_model_is_first():
    labels = [r.label for r in llm_routes({"OPENROUTER_API_KEY": "o", "GROQ_API_KEY": "g"})]
    assert labels[:3] == [
        "openrouter:z-ai/glm-5.3:free",
        "openrouter:nvidia/nemotron-3-ultra-550b-a55b:free",
        "groq:openai/gpt-oss-120b",
    ]


@pytest.mark.parametrize(
    "setting,first,gemini",
    [
        ({"LLM_ORDER": "size"}, "groq:openai/gpt-oss-120b", 3),
        ({"LLM_ORDER": "providers"}, "groq:openai/gpt-oss-120b", 3),
        ({"LLM_PROVIDERS": "gemini,groq"}, "gemini:gemini-flash-lite-latest", 3),
        ({"LLM_PROVIDERS": "gemini,groq", "LLM_ORDER": "providers"}, "gemini:gemini-flash-latest", 3),
        ({"GEMINI_MODELS": "gemini-flash-lite-latest"}, "gemini:gemini-flash-lite-latest", 1),
    ],
)
def test_only_llm_order_replaces_flash_lite_first(setting, first, gemini):
    env = {"GEMINI_API_KEY": "a", "GROQ_API_KEY": "b"}
    assert llm_routes(env)[0].label == "gemini:gemini-flash-lite-latest"
    routes = llm_routes({**env, **setting})
    assert routes[0].label == first
    assert sum(r.provider == "gemini" for r in routes) == gemini


def test_minimum_size_can_be_raised():
    env = {"GROQ_API_KEY": "g", "LLM_MIN_PARAMS_B": "100"}
    assert [r.model for r in llm_routes(env)] == ["openai/gpt-oss-120b"]


def test_route_order_and_models_can_be_changed():
    env = {
        "GROQ_API_KEY": "g",
        "OPENROUTER_API_KEY": "o",
        "LLM_PROVIDERS": "groq,openrouter",
        "LLM_ORDER": "providers",
        "GROQ_MODELS": "allam-2-7b",
        "OPENROUTER_MODELS": "a:free,b:free",
    }
    assert [r.label for r in llm_routes(env, legacy_model="old:free")] == [
        "openrouter:old:free",
        "groq:allam-2-7b",
        "openrouter:a:free",
        "openrouter:b:free",
    ]


def test_keys_never_in_reprs():
    r = llm_routes({"OPENROUTER_API_KEY": KEY})[0]
    assert KEY not in repr(r)
    assert KEY not in repr(Config(openrouter_api_key=KEY))


def test_any_one_key_is_enough_to_start():
    Config(llm_routes=tuple(llm_routes({"CEREBRAS_API_KEY": "c"}))).check()
    with pytest.raises(SystemExit):
        Config().check()


def test_embedding_order_always_ends_with_the_offline_index():
    assert embed_order({"EMBED_PROVIDERS": "gemini,local"}) == ["gemini", "local", "hash"]
    assert embed_route("gemini", {}) is None
    assert embed_route("groq", {"GROQ_API_KEY": "g"}) is None  # no embeddings there
    r = embed_route("gemini", {"GEMINI_API_KEY": "k"})
    assert r.model == "gemini-embedding-001"


def test_build_embedders_skips_providers_without_keys():
    cfg = Config(
        embed_order=("local", "gemini", "openrouter", "hash"),
        embed_routes=(embed_route("gemini", {"GEMINI_API_KEY": "k"}),),
    )
    names = [e.name for e in build_embedders(cfg)]
    assert names == [
        "sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        "gemini:gemini-embedding-001",
        "hash-3gram-512",
    ]


# ---------- search fallback ----------


class Failing:
    name = "broken-model"
    remote = False

    def __init__(self, fail_on_build=True):
        self.fail_on_build = fail_on_build
        self.calls = 0

    def encode(self, texts):
        self.calls += 1
        if self.fail_on_build or self.calls > 3:  # 3 calls build the 3 fields
            raise EmbedError("down")
        return np.ones((len(texts), 8), dtype=np.float32)


@pytest.fixture(scope="module")
def articles():
    return load_articles(Config().laws_path)


def test_search_falls_back_when_first_embedder_cannot_load(tmp_path, articles):
    r = Retriever(articles, [Failing(), HashEmbedder()], tmp_path)
    target = articles[10]
    assert r.search(target["text"], 3)[0][0]["id"] == target["id"]
    assert r.last_backend == "hash-3gram-512"


def test_search_falls_back_when_query_embedding_fails(tmp_path, articles):
    first = Failing(fail_on_build=False)  # builds fine, then the API goes down
    r = Retriever(articles, [first, HashEmbedder()], tmp_path)
    # The offline index is ready too: it compares questions with the examples.
    assert r.ready() == ["broken-model", "hash-3gram-512"]
    target = articles[20]
    assert r.search(target["text"], 3)[0][0]["id"] == target["id"]
    assert r.last_backend == "hash-3gram-512"


def test_each_model_has_its_own_cached_vectors(tmp_path, articles):
    class Other(HashEmbedder):
        name = "other-model"

        def __init__(self):
            super().__init__(dims=128)

    Retriever(articles, [HashEmbedder()], tmp_path)
    Retriever(articles, [Other()], tmp_path)
    files = sorted(tmp_path.glob("embeddings-*.npz"))
    assert len(files) == 2
    shapes = {np.load(f)["text"].shape[1] for f in files}
    assert shapes == {512, 128}
    assert {str(np.load(f)["model"]) for f in files} == {"hash-3gram-512", "other-model"}
    assert not list(tmp_path.glob("*.tmp.npz"))


def test_damaged_or_foreign_cache_is_rebuilt(tmp_path, articles):
    r = Retriever(articles, [HashEmbedder()], tmp_path)
    path = next(tmp_path.glob("embeddings-*.npz"))
    path.write_bytes(b"not a zip")
    r2 = Retriever(articles, [HashEmbedder()], tmp_path)
    assert r2.search(articles[5]["text"], 1)[0][0]["id"] == articles[5]["id"]
    assert r.names == ["hash-3gram-512"]


def test_remote_embedder_batches_and_retries(articles):
    def ok(n, start=0):
        return FakeResponse(payload={"data": [{"index": i, "embedding": [float(start + i), 1.0]} for i in reversed(range(n))]})

    session = FakeSession(FakeResponse(status=503), ok(2), ok(1))
    route = Route("gemini", "https://g.example/v1", "gemini-embedding-001", KEY)
    e = RemoteEmbedder(route, batch_size=2, sleep=lambda s: None, session=session)
    m = e.encode(["أ", "", "ج"])
    assert m.shape == (3, 2)
    assert m[0, 0] == 0.0 and m[1, 0] == 1.0  # re-ordered by index
    assert len(session.requests) == 3
    assert session.requests[1][1]["json"]["input"] == ["أ", " "]  # empty text replaced
    assert e.name == "gemini:gemini-embedding-001"


def test_remote_embedder_gives_up_on_bad_key():
    session = FakeSession(FakeResponse(status=401))
    e = RemoteEmbedder(Route("gemini", "https://g.example/v1", "m", KEY), sleep=lambda s: None, session=session)
    with pytest.raises(EmbedError) as err:
        e.encode(["x"])
    assert len(session.requests) == 1
    assert KEY not in str(err.value)


# ---------- the whole API ----------


def test_api_survives_a_broken_provider_and_logs_no_question(cfg, caplog):
    a = Scripted("a", ["نصف", LlmError("cut")])
    b = Scripted("b", ["جواب ", "كامل"])
    c, _ = chain(a, b, retries_per_route=0)
    client = create_app(cfg, llm=c).test_client()
    with caplog.at_level(logging.DEBUG):
        resp = ask(client, QUESTION)
    ev = events(resp)
    types = [e["type"] for e in ev]
    assert types.index("reset") < types.index("sources")
    after_reset = ev[types.index("reset") + 1 :]
    assert "".join(e["text"] for e in after_reset if e["type"] == "delta") == "جواب كامل"
    assert types[-2:] == ["sources", "done"]
    assert QUESTION not in caplog.text
    assert KEY not in caplog.text


def test_api_sends_retryable_error_when_every_provider_fails(cfg, caplog):
    c, _ = chain(Scripted("a"), Scripted("b"), max_attempts=4)
    with caplog.at_level(logging.DEBUG):
        ev = events(ask(create_app(cfg, llm=c).test_client(), QUESTION))
    assert ev[-1] == {"type": "error", "code": "llm_failed", "retryable": True}
    assert QUESTION not in caplog.text


def test_health_lists_routes_without_keys(cfg):
    routes = llm_routes({"GROQ_API_KEY": KEY})
    llm = LlmChain([OpenAICompatClient(r) for r in routes])
    body = create_app(cfg, llm=llm).test_client().get("/api/health")
    assert body.json["llm_routes"][0] == "groq:openai/gpt-oss-120b"
    assert KEY not in body.get_data(as_text=True)


# ---------- many questions at once ----------


def test_questions_in_flight_go_to_different_models_biggest_first():
    a, b, c3 = Scripted("a", ["A"]), Scripted("b", ["B"]), Scripted("c", ["C"])
    c, _ = chain(a, b, c3)
    first, second, third = (c.stream([{"role": "user", "content": QUESTION}]) for _ in range(3))
    assert next(first) == "A"  # biggest model takes the first question
    assert next(second) == "B"  # it's busy, so the second goes to the next one
    assert next(third) == "C"
    assert c.in_flight() == {"a": 1, "b": 1, "c": 1}
    for g in (first, second, third):
        list(g)
    assert c.in_flight() == {}  # every model is free again


def test_freed_model_takes_the_next_question():
    a, b = Scripted("a", ["A1"], ["A2"]), Scripted("b", ["B1"])
    c, _ = chain(a, b)
    first = c.stream([{"role": "user", "content": QUESTION}])
    assert next(first) == "A1"
    list(first)  # the first answer ends, so the biggest model is free
    assert text_of(run(c)) == "A2"
    assert len(b.calls) == 0


def test_when_every_model_is_busy_the_least_busy_one_shares():
    a = Scripted("a", ["A1", "x"], ["A2"])
    b = Scripted("b", ["B1", "x"], ["B2"])
    c, _ = chain(a, b)
    g1, g2 = (c.stream([{"role": "user", "content": QUESTION}]) for _ in range(2))
    next(g1), next(g2)
    g3 = c.stream([{"role": "user", "content": QUESTION}])
    assert next(g3) == "A2"  # tie: the bigger model shares
    assert c.in_flight() == {"a": 2, "b": 1}
    g4 = c.stream([{"role": "user", "content": QUESTION}])
    assert next(g4) == "B2"  # now b is less busy
    for g in (g1, g2, g3, g4):
        list(g)
    assert c.in_flight() == {}


def test_more_answers_per_model_when_allowed():
    a, b = Scripted("a", ["A1"], ["A2"]), Scripted("b", ["B1"])
    c, _ = chain(a, b, max_concurrent_per_route=2)
    g1, g2 = (c.stream([{"role": "user", "content": QUESTION}]) for _ in range(2))
    assert next(g1) == "A1" and next(g2) == "A2"
    assert len(b.calls) == 0


def test_flash_lite_takes_four_questions_before_the_next_model():
    a, b, big = (Scripted(name, *[[name, "x"]] * 9) for name in ("a", "b", "big"))
    a.max_concurrent = b.max_concurrent = 4
    c, _ = chain(a, b, big)
    streams = [c.stream([{"role": "user", "content": QUESTION}]) for _ in range(12)]
    # Then all are full: they share in proportion to their limits (4, 4 and 1).
    assert [next(g) for g in streams] == ["a"] * 4 + ["b"] * 4 + ["big", "a", "b", "big"]
    for g in streams:
        list(g)
    assert c.in_flight() == {}


def test_only_the_flash_lite_models_take_several_questions(monkeypatch):
    routes = llm_routes({spec.key_env: "k" for spec in CATALOG.values()})
    clients = build_llm(Config(llm_routes=tuple(routes))).clients
    assert {c.model: c.max_concurrent for c in clients if c.max_concurrent > 1} == {
        "gemini-flash-lite-latest": 4, "gemini-3.1-flash-lite": 4}
    # LLM_MAX_PER_MODEL, when set, is the number for every model.
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.delenv("FAKE_LLM", raising=False)
    monkeypatch.delenv("LLM_MAX_PER_MODEL", raising=False)
    assert build_llm(Config.from_env()).settings.max_concurrent_per_route is None
    monkeypatch.setenv("LLM_MAX_PER_MODEL", "1")
    assert build_llm(Config.from_env()).settings.max_concurrent_per_route == 1


def test_a_set_limit_applies_to_every_model():
    a, b = Scripted("a", ["A"]), Scripted("b", ["B"])
    a.max_concurrent = 4
    c, _ = chain(a, b, max_concurrent_per_route=1)
    g1, g2 = (c.stream([{"role": "user", "content": QUESTION}]) for _ in range(2))
    assert [next(g1), next(g2)] == ["A", "B"]


def test_busy_model_failing_still_falls_back_to_a_free_one():
    a = Scripted("a", ["A1", "x"])
    b = Scripted("b", LlmError("server", 503), LlmError("server", 503))
    c3 = Scripted("c", ["C"])
    c, _ = chain(a, b, c3)
    g1 = c.stream([{"role": "user", "content": QUESTION}])
    next(g1)
    assert text_of(run(c)) == "C"  # b was free but broken, c answered, a never interrupted
    assert c.in_flight() == {"a": 1}
    list(g1)
    assert c.in_flight() == {}


def test_resting_model_is_skipped_even_when_free():
    a = Scripted("a", LlmError("rate_limited", 429, retry_after=120))
    b = Scripted("b", ["B1"], ["B2"])
    c, _ = chain(a, b)
    assert text_of(run(c)) == "B1"
    assert text_of(run(c)) == "B2"
    assert len(a.calls) == 1


def test_app_disconnect_frees_the_model():
    a = Scripted("a", ["A1", "A2"])
    c, _ = chain(a)
    g = c.stream([{"role": "user", "content": QUESTION}])
    next(g)
    assert c.in_flight() == {"a": 1}
    g.close()  # what Flask does when the phone goes away mid-answer
    assert c.in_flight() == {}


def test_simultaneous_http_requests_use_different_models(tmp_path):
    import threading

    together = threading.Barrier(3, timeout=10)

    class Slow:
        def __init__(self, label):
            self.label = label
            self.served = 0

        def stream(self, messages):
            self.served += 1
            together.wait()  # only passes when three answers stream at the same moment
            yield f"answer from {self.label} "

    routes = [Slow("big"), Slow("medium"), Slow("small")]
    llm = LlmChain(routes)
    cfg = Config(fake_embed=True, cache_dir=tmp_path, rate_per_minute=50, openrouter_api_key=KEY)
    app = create_app(cfg, llm=llm)
    answers = {}

    def one(i):
        resp = ask(app.test_client(), f"سؤال رقم {i} عن الشركات", device=f"d{i}")
        answers[i] = text_of(e["text"] for e in events(resp) if e["type"] == "delta")

    threads = [threading.Thread(target=one, args=(i,)) for i in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(15)
    assert sorted(answers.values()) == sorted(f"answer from {r.label} " for r in routes)
    assert [r.served for r in routes] == [1, 1, 1]
    assert llm.in_flight() == {}
    health = app.test_client().get("/api/health").json
    assert health["llm_in_flight"] == {}
