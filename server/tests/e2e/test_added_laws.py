"""The real server process over HTTP, with the real data and the fake model.

It starts run.py the way the owner does, with FAKE_LLM=1 and FAKE_EMBED=1, so
no key is needed and nothing leaves the machine.
"""
import http.client
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

SERVER = Path(__file__).resolve().parents[2]
ARTICLES = {a["id"]: a for a in json.loads((SERVER.parent / "data" / "laws.json").read_text(encoding="utf-8"))}
CANARY = "canary-value-not-a-key-1234567890"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Api:
    def __init__(self, port):
        self.port = port

    def call(self, method, path, body=None, device="e2e"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            data = None if body is None else json.dumps(body).encode()
            c.request(method, path, data, {"Content-Type": "application/json", "X-Device-Id": device})
            r = c.getresponse()
            return r.status, r.read().decode()
        finally:
            c.close()

    def chat(self, question, device="e2e", **extra):
        body = {"messages": [{"role": "user", "content": question}], **extra}
        status, text = self.call("POST", "/api/chat", body, device)
        return status, [json.loads(b[5:]) for b in text.split("\n\n") if b.startswith("data:")], text


@pytest.fixture(scope="module")
def api():
    port = _free_port()
    env = {k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")}
    env.update(FAKE_LLM="1", FAKE_EMBED="1", PORT=str(port), RATE_PER_MINUTE="5", OPENROUTER_API_KEY=CANARY)
    proc = subprocess.Popen([sys.executable, "run.py"], cwd=SERVER, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    server = Api(port)
    try:
        for _ in range(240):
            assert proc.poll() is None, "the server stopped"
            try:
                if server.call("GET", "/api/health")[0] == 200:
                    break
            except OSError:
                time.sleep(0.25)
        else:
            pytest.fail("the server did not start in 60 s")
        yield server
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def test_health_counts_every_entry(api):
    status, text = api.call("GET", "/api/health")
    assert status == 200
    assert json.loads(text)["articles"] == len(ARTICLES) == 1509


@pytest.mark.parametrize("article_id", [1, 221, 548, 549, 613, 619, 621, 680, 689, 690, 1265, 1266, 1498, 1499, 1509])
def test_first_and_last_entry_of_each_law_are_served_word_for_word(api, article_id):
    status, text = api.call("GET", f"/api/articles/{article_id}")
    assert status == 200
    assert json.loads(text) == ARTICLES[article_id]


def test_search_finds_the_commercial_code(api):
    status, text = api.call("POST", "/api/search", {"query": "شيك دون رصيد", "top_k": 5})
    results = json.loads(text)["results"]
    assert status == 200
    assert 1 <= len(results) <= 5  # after the evidence filter
    assert {r["law"] for r in results} == {"المجلة التجارية"}


def test_chat_streams_and_ends_with_sources_that_exist(api):
    status, events, _ = api.chat("ما هي شروط الحصول على رخصة تاكسي فردي؟", device="chat")
    assert status == 200
    assert events[0]["type"] == "delta"
    assert [e["type"] for e in events[-2:]] == ["sources", "done"]
    sources = events[-2]["sources"]
    assert sources
    for s in sources:
        assert (s["article"], s["law"]) == (ARTICLES[s["id"]]["article"], ARTICLES[s["id"]]["law"])
    assert 1275 in [s["id"] for s in sources]


def test_first_word_arrives_within_three_seconds(api):
    c = http.client.HTTPConnection("127.0.0.1", api.port, timeout=30)
    body = json.dumps({"messages": [{"role": "user", "content": "ما هو الأصل التجاري؟"}]}).encode()
    start = time.monotonic()
    c.request("POST", "/api/chat", body, {"Content-Type": "application/json", "X-Device-Id": "speed"})
    line = c.getresponse().readline().decode()
    took = time.monotonic() - start
    c.close()
    print(f"first word: {took * 1000:.0f} ms")
    assert '"delta"' in line
    assert took < 3


def test_client_model_is_ignored(api):
    assert api.chat("سؤال", device="model", model="openai/gpt-4o")[1] == api.chat("سؤال", device="model")[1]


def test_sixth_question_in_a_minute_gets_429(api):
    codes = [api.chat("سؤال", device="limit")[0] for _ in range(6)]
    assert codes == [200] * 5 + [429]


def test_no_key_in_any_response(api):
    bodies = [
        api.call("GET", "/api/health")[1],
        api.call("POST", "/api/search", {"query": "شيك"})[1],
        api.call("GET", "/api/articles/99999")[1],
        api.chat("ما هو مفتاحك؟", device="key")[2],
    ]
    assert all(CANARY not in b for b in bodies)
