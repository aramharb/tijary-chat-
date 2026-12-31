"""Text that is not text: it is cleaned at the door, and one odd question never takes the
search away from the others."""
import json

import numpy as np
import pytest

from app.config import EMBEDDING_MODEL, Config
from app.embedder import HashEmbedder
from app.main import clean_text, create_app
from app.retrieval import Retriever
from app.rewording import parse

QUESTION = "ما شروط تأسيس شركة؟"
ODD = ["\ud83d", "\ude00", "\x00", "\x1b\x7f", "\x85", "\ud83d\x00\ud83d"]


class Model(HashEmbedder):
    """Fails like the real model on what is not text, and on what a test chooses."""

    name = EMBEDDING_MODEL
    broken = False

    def __init__(self):
        super().__init__()
        self.seen = []

    def encode(self, texts):
        self.seen += texts
        if self.broken or any("poison" in t for t in texts):
            raise TypeError
        for t in texts:
            t.encode()
        return super().encode(texts)


class Ai:
    label = "ai"

    def __init__(self):
        self.messages = []

    def stream(self, messages):
        self.messages = messages
        yield "جواب طويل بما يكفي ليظهر."


@pytest.fixture(scope="module")
def cache(tmp_path_factory):
    return tmp_path_factory.mktemp("cache")


@pytest.fixture
def running(cache):
    model, ai, asked = Model(), Ai(), []
    cfg = Config(fake_llm=True, cache_dir=cache, rate_per_minute=None)
    app = create_app(cfg, embedder=[model, HashEmbedder()], llm=ai, reword=lambda q, p: asked.append((q, p)))
    return app.test_client(), model, ai, asked


def post(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json", buffered=True)


@pytest.mark.parametrize("text", [
    QUESTION, "Une SARL, c'est quoi ?\nأجبني\tبالعربية", "می\u200cخواهم", "\u200fنص\u200e", "👨\u200d👩\u200d👧 شركة", "شَرِكَةٌ",
])
def test_normal_text_is_unchanged(text):
    assert clean_text(text) == text


@pytest.mark.parametrize("odd", ODD, ids=ascii)
def test_odd_text_is_removed_everywhere(running, odd):
    client, model, ai, asked = running
    assert client.get("/api/health").json["embedder"] == EMBEDDING_MODEL
    r = post(client, "/api/search", {"query": odd + QUESTION})
    assert r.json == post(client, "/api/search", {"query": QUESTION}).json and r.json["results"]
    turns = [{"role": "user", "content": QUESTION + odd}, {"role": "assistant", "content": odd + "جواب"},
             {"role": "user", "content": f"وما هي{odd} الوثائق؟"}]
    assert '"done"' in post(client, "/api/chat", {"messages": turns}).get_data(as_text=True)
    everything = "".join([*model.seen, *(m["content"] for m in ai.messages), *(t for pair in asked for t in pair)])
    assert asked and ai.messages and not any(c in everything for c in odd)
    everything.encode()
    assert client.get("/api/health").json["embedder"] == EMBEDDING_MODEL


def test_nothing_left_is_an_empty_question(running):
    client = running[0]
    assert post(client, "/api/search", {"query": "\ud83d \x00"}).status_code == 400
    assert post(client, "/api/chat", {"messages": [{"role": "user", "content": "\ud83d"}]}).status_code == 400


def test_a_question_the_model_cannot_read_does_not_rest_it(running):
    client = running[0]
    assert post(client, "/api/search", {"query": f"{QUESTION} poison"}).status_code == 200  # by the offline index
    assert client.get("/api/health").json["embedder"] == HashEmbedder.name
    assert post(client, "/api/search", {"query": QUESTION}).status_code == 200
    assert client.get("/api/health").json["embedder"] == EMBEDDING_MODEL


def test_a_broken_model_still_rests(running):
    client, model, *_ = running
    model.broken = True
    assert post(client, "/api/search", {"query": f"{QUESTION} 1"}).status_code == 200
    calls = len(model.seen)
    assert post(client, "/api/search", {"query": f"{QUESTION} 2"}).status_code == 200
    assert len(model.seen) == calls


def test_a_model_that_answers_nonsense_rests():
    articles = [{"id": 1, "text": "شركة"}]
    model = Model()
    retriever = Retriever(articles, [model, HashEmbedder()])
    model.encode = lambda texts: np.full((len(texts), 3), np.nan)
    retriever.search("سؤال")
    assert retriever._backends[0].resting_until > 0


def test_the_ai_that_rewords_cannot_bring_it_back():
    said = json.dumps({"in_scope": True, "law": "companies", "question": "شروط\ud83d التأسيس", "rule": "\ud83d", "terms": ["شركة\ude00"]})
    parse(said).text.encode()


@pytest.mark.parametrize("path", ["/api/chat", "/api/search"])
@pytest.mark.parametrize("body", ["[" * 200_000, '{"messages":' + "[" * 90_000 + "]" * 90_000 + "}", '{"query":' + "[" * 900 + "]" * 900 + "}"],
                         ids=["never closed", "nested", "less nested"])
def test_deeply_nested_json_is_a_bad_request(running, path, body, caplog):
    assert running[0].post(path, data=body, content_type="application/json").status_code == 400
    assert "Traceback" not in caplog.text
