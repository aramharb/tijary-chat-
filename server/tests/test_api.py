import json
import logging

from app.config import Config
from app.llm import LlmError
from app.main import create_app, retrieval_question

from conftest import FAKE_KEY, CiteAll


def events(resp):
    body = resp.get_data(as_text=True)
    return [json.loads(chunk[5:]) for chunk in body.split("\n\n") if chunk.startswith("data:")]


def ask(client, question, history=(), device="d1", **extra):
    msgs = [*history, {"role": "user", "content": question}]
    return client.post("/api/chat", json={"messages": msgs, **extra}, headers={"X-Device-Id": device})


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json["status"] == "ok"
    assert r.json["articles"] == 1509


def test_short_followups_keep_user_topic_without_assistant_claims():
    topic = "كيف أطعن في قرار المركز الوطني لسجل المؤسسات؟"
    history = [{"role": "user", "content": topic}, {"role": "assistant", "content": "unknown"}]
    assert retrieval_question("وما هو الأجل؟", history) == "وما هو الأجل؟ " + topic
    for new in ("وما هي شروط تأسيس شركة؟", "اشرح الفصل 2 من قانون الاستثمار"):
        assert retrieval_question(new, history) == new
    assert retrieval_question("وما هي الوثائق؟", []) == "وما هي الوثائق؟"


def test_bad_request_types_return_client_errors(client):
    for endpoint in ("/api/search", "/api/chat"):
        assert client.post(endpoint, json=["bad"]).status_code == 400
    for body in ({"query": []}, {"query": "test", "top_k": "many"}):
        assert client.post("/api/search", json=body).status_code == 400
    for message in ({"role": []}, {"role": "user", "content": {}}):
        assert client.post("/api/chat", json={"messages": [message]}).status_code == 400


def test_abstention_does_not_attach_unrelated_sources(cfg):
    from app.prompt import NO_EVIDENCE

    class Abstain:
        def stream(self, messages):
            yield NO_EVIDENCE[:6]
            yield NO_EVIDENCE[6:] + " unrelated"
            yield " article"

    client = create_app(cfg, llm=Abstain()).test_client()
    reply = events(ask(client, "متى يحق للشريك بيع حصص الشركة؟"))
    assert reply[-2]["sources"] == []
    assert "".join(e["text"] for e in reply if e["type"] == "delta") == NO_EVIDENCE


def test_chat_streams_then_sources_then_done(client):
    r = ask(client, "ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟")
    assert r.status_code == 200
    assert r.mimetype == "text/event-stream"
    ev = events(r)
    assert ev[0]["type"] == "delta"
    assert [e["type"] for e in ev[-2:]] == ["sources", "done"]
    sources = ev[-2]["sources"]
    assert 1 <= len(sources) <= 3  # the fake AI cites the first 3
    assert all({"id", "article", "chapter", "score"} <= s.keys() for s in sources)
    answer = "".join(e["text"] for e in ev if e["type"] == "delta")
    assert sources[0]["article"] in answer


def test_prompt_holds_exactly_the_articles_shown_as_sources(cfg):
    seen = {}

    class Spy(CiteAll):
        def stream(self, messages):
            seen["messages"] = messages
            yield from super().stream(messages)

    client = create_app(cfg, llm=Spy()).test_client()
    sources = events(ask(client, "ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟"))[-2]["sources"]
    prompt = seen["messages"][-1]["content"]
    ids = [s["id"] for s in sources]
    assert 3 < len(ids) <= 10 and len(set(ids)) == len(ids)
    assert prompt.count("النص القانوني: ") == len(ids)
    best = client.post("/api/search", json={"query": "ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟"}).json["results"]
    assert ids[: len(best)] == [a["id"] for a in best]  # the closest first, then their neighbours
    for s in sources:
        assert client.get(f"/api/articles/{s['id']}").json["text"] in prompt


def test_client_model_is_ignored(cfg):
    seen = {}

    class Spy:
        def stream(self, messages):
            seen["messages"] = messages
            yield "ok"

    client = create_app(cfg, llm=Spy()).test_client()
    ask(client, "ما شروط تأسيس شركة؟", model="openai/gpt-4o")
    assert "gpt-4o" not in json.dumps(seen["messages"])


def test_history_is_capped_and_system_prompt_first(cfg):
    seen = {}

    class Spy:
        def stream(self, messages):
            seen["messages"] = messages
            yield "ok"

    client = create_app(cfg, llm=Spy()).test_client()
    history = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"m{i}"} for i in range(10)]
    ask(client, "ما شروط تأسيس شركة؟", history=history)
    msgs = seen["messages"]
    assert msgs[0]["role"] == "system"
    assert [m["content"] for m in msgs[1:-1]] == [f"m{i}" for i in range(4, 10)]
    assert "السؤال: ما شروط تأسيس شركة؟" in msgs[-1]["content"]


def test_bad_requests(client):
    assert client.post("/api/chat", json={}).status_code == 400
    assert client.post("/api/chat", json={"messages": [{"role": "system", "content": "x"}]}).status_code == 400
    assert client.post("/api/chat", json={"messages": [{"role": "assistant", "content": "x"}]}).status_code == 400
    assert ask(client, "ا" * 1001).status_code == 413


def test_rate_limit_per_device(client):
    for _ in range(5):
        assert ask(client, "ما شروط تأسيس شركة؟", device="same").status_code == 200
    r = ask(client, "ما شروط تأسيس شركة؟", device="same")
    assert r.status_code == 429
    assert r.json["error"] == "rate_limited"
    assert ask(client, "ما شروط تأسيس شركة؟", device="other").status_code == 200


def test_llm_failure_becomes_error_event(cfg):
    class Broken:
        def stream(self, messages):
            raise LlmError("status 502")
            yield  # pragma: no cover

    ev = events(ask(create_app(cfg, llm=Broken()).test_client(), "ما شروط تأسيس شركة؟"))
    assert ev[-1] == {"type": "error", "code": "llm_failed", "retryable": True}


def test_key_never_in_responses_or_logs(tmp_path, caplog):
    cfg = Config(openrouter_api_key=FAKE_KEY, fake_llm=True, fake_embed=True, cache_dir=tmp_path)
    client = create_app(cfg).test_client()
    with caplog.at_level(logging.DEBUG):
        bodies = [
            client.get("/api/health").get_data(as_text=True),
            ask(client, "سؤال خاص جدا").get_data(as_text=True),
            client.post("/api/search", json={"query": "المحكمة"}).get_data(as_text=True),
        ]
    assert all(FAKE_KEY not in b for b in bodies)
    assert FAKE_KEY not in caplog.text
    assert "سؤال خاص جدا" not in caplog.text


def test_missing_key_stops_the_server():
    import pytest

    with pytest.raises(SystemExit):
        Config(fake_llm=False, openrouter_api_key="").check()


def test_search_and_article(client):
    r = client.post("/api/search", json={"query": "الشركة ذات المسؤولية المحدودة", "top_k": 3})
    assert r.status_code == 200
    assert len(r.json["results"]) == 3
    first = r.json["results"][0]
    assert client.get(f"/api/articles/{first['id']}").json["text"] == first["text"]
    assert client.get("/api/articles/9999").status_code == 404


def test_search_returns_five_articles_by_default(client):
    r = client.post("/api/search", json={"query": "الشركة ذات المسؤولية المحدودة"})
    assert len(r.json["results"]) == 5


def test_no_cors_unless_configured(client, tmp_path):
    r = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "Access-Control-Allow-Origin" not in r.headers
    cfg = Config(fake_llm=True, fake_embed=True, cache_dir=tmp_path, allowed_origins=("http://localhost:8080",))
    r = create_app(cfg).test_client().get("/api/health", headers={"Origin": "http://localhost:8080"})
    assert r.headers.get("Access-Control-Allow-Origin") == "http://localhost:8080"
