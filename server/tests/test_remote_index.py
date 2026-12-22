"""Building a remote search index within the provider's free limit."""
import threading

import numpy as np
import pytest
from test_fallback import KEY, FakeResponse, FakeSession

from app.config import Config
from app.data import load_articles
from app.embedder import EmbedError, HashEmbedder, RemoteEmbedder, TextBudget
from app.providers import Route
from app.retrieval import FAILED_BACKEND_REST_S, FIELDS, INDEX_BATCH, INDEX_MAX_FAILURES, Retriever, field_parts


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, seconds):
        assert seconds > 0
        self.t += seconds


class Remote:
    """A fake remote model; `errors` maps a call number to the error it raises."""

    remote = True

    def __init__(self, clock=None, errors=None, name="remote-model"):
        self.name = name
        self.clock = clock or Clock()
        self.errors = errors or {}
        self.sent = []  # (time, texts) of every try
        self.model = HashEmbedder(dims=64)

    def encode_once(self, texts):
        self.sent.append((self.clock(), list(texts)))
        error = self.errors.get(len(self.sent))
        if error:
            raise error
        return self.model.encode(texts)

    def encode(self, texts, allow=lambda n: True):
        assert len(texts) <= 2, "only questions go through encode()"
        return self.model.encode(texts)

    def busiest_minute(self):
        return max(sum(len(x) for t, x in self.sent if start <= t < start + 60) for start, _ in self.sent)


@pytest.fixture(scope="module")
def articles():
    return load_articles(Config().laws_path)


@pytest.fixture
def distinct(articles):
    return {t for a in articles for name, _ in FIELDS for t in field_parts(a, name) if t.strip()}


def retriever(articles, embedders, clock, jobs, cache=None, **kw):
    """Background jobs land in `jobs`, for the test to run when it wants."""
    return Retriever(articles, embedders, cache, clock=clock, sleep=clock.sleep, spawn=jobs.append, **kw)


def test_each_text_is_sent_once_within_the_limit(tmp_path, articles, distinct):
    clock, jobs = Clock(), []
    e = Remote(clock)
    r = retriever(articles, [e, HashEmbedder()], clock, jobs, tmp_path)
    assert e.sent == []  # nothing is sent while the server starts
    jobs.pop()()
    sent = [t for _, texts in e.sent for t in texts]
    assert len(sent) == len(set(sent)) and set(sent) == distinct
    assert e.busiest_minute() == 90
    assert r.ready()[0] == e.name


def test_index_equals_embedding_everything_at_once(articles):
    clock, jobs = Clock(), []
    r = retriever([*articles, {"id": 9999, "text": "نص"}], [Remote(clock)], clock, jobs)
    jobs.pop()()

    class Local(Remote):
        remote = False

        def encode(self, texts):
            return self.model.encode(texts)

    plain = Retriever([*articles, {"id": 9999, "text": "نص"}], [Local()], split=True)
    for name, _ in FIELDS:
        np.testing.assert_allclose(r._backends[0].matrices[name], plain._backends[0].matrices[name], atol=1e-6)
    assert not r._backends[0].matrices["chapterExplanation"][-1].any()  # empty fields score 0


def test_search_answers_while_the_index_builds(articles):
    clock, jobs = Clock(), []
    second = Remote(clock, name="second-remote")
    r = retriever(articles, [Remote(clock), second, HashEmbedder()], clock, jobs)
    for _ in range(3):
        assert r.search(articles[10]["text"], 1)[0][0]["id"] == articles[10]["id"]
        assert r.last_backend == "hash-3gram-512"
    assert len(jobs) == 1  # one build, however many questions, and no second provider
    jobs.pop()()
    assert r.search(articles[10]["text"], 1)[0][0]["id"] == articles[10]["id"]
    assert r.last_backend == "remote-model"


def test_failed_batch_is_retried_alone_and_counts_in_the_limit(articles, distinct):
    clock, jobs = Clock(), []
    busy = EmbedError("status 429", retryable=True)
    e = Remote(clock, errors={3: busy, 4: busy})
    r = retriever(articles, [e, HashEmbedder()], clock, jobs)
    jobs.pop()()
    batches = [texts for _, texts in e.sent]
    assert batches[2] == batches[3] == batches[4]
    assert sum(map(len, batches)) == len(distinct) + 2 * INDEX_BATCH
    assert e.busiest_minute() <= 90
    assert r.ready()[0] == e.name


@pytest.mark.parametrize(
    "errors,tries",
    [
        ({3: EmbedError("status 401")}, 1),
        ({3 + i: EmbedError("status 503", retryable=True) for i in range(INDEX_MAX_FAILURES)}, INDEX_MAX_FAILURES),
    ],
)
def test_stopped_build_resumes_with_the_missing_texts(tmp_path, articles, distinct, errors, tries):
    clock, jobs = Clock(), []
    e = Remote(clock, errors=errors)
    r = retriever(articles, [e, HashEmbedder()], clock, jobs, tmp_path)
    jobs.pop()()
    assert len(e.sent) == 2 + tries
    assert e.name not in r.ready()
    r.search("سؤال", 1)
    assert jobs == []  # resting
    clock.t += FAILED_BACKEND_REST_S
    r.search("سؤال", 1)
    assert r.last_backend == "hash-3gram-512"
    jobs.pop()()
    assert r.ready()[0] == e.name
    # Only the failed batch was sent more than once.
    assert sum(len(x) for _, x in e.sent) == len(distinct) + tries * INDEX_BATCH
    assert e.busiest_minute() <= 90


def test_restart_loads_the_finished_index(tmp_path, articles):
    clock, jobs = Clock(), []
    retriever(articles, [Remote(clock)], clock, jobs, tmp_path)
    jobs.pop()()
    again = Remote(clock)
    r = retriever(articles, [again], clock, jobs, tmp_path)
    assert jobs == [] and again.sent == []
    assert r.ready() == [again.name]
    assert not list(tmp_path.glob("*.tmp.npz"))


def test_restart_resumes_an_unfinished_index(tmp_path, articles, distinct):
    clock, jobs = Clock(), []
    first = Remote(clock, errors={3: EmbedError("status 401")})
    retriever(articles, [first, HashEmbedder()], clock, jobs, tmp_path)
    jobs.pop()()
    again = Remote(clock)
    r = retriever(articles, [again, HashEmbedder()], clock, jobs, tmp_path)
    jobs.pop()()
    assert r.ready()[0] == again.name
    assert sum(len(x) for _, x in again.sent) == len(distinct) - 2 * INDEX_BATCH


def test_new_laws_send_only_the_new_texts(tmp_path, articles):
    clock, jobs = Clock(), []
    retriever(articles, [Remote(clock)], clock, jobs, tmp_path)
    jobs.pop()()
    more = Remote(clock)
    r = retriever([*articles, {"id": 9999, "text": "نص جديد"}], [more], clock, jobs, tmp_path)
    jobs.pop()()
    assert [x for _, x in more.sent] == [["نص جديد"]]
    assert r.search("نص جديد", 1)[0][0]["id"] == 9999


def test_damaged_progress_file_is_ignored(tmp_path, articles, distinct):
    clock, jobs = Clock(), []
    e = Remote(clock)
    r = retriever(articles, [e], clock, jobs, tmp_path)
    r._progress_path(e).write_bytes(b"not a zip")
    jobs.pop()()
    assert r.ready() == [e.name] and sum(len(x) for _, x in e.sent) == len(distinct)


def test_small_limit_makes_small_batches(articles):
    clock, jobs = Clock(), []
    e = Remote(clock)
    retriever(articles[:20], [e], clock, jobs, texts_per_minute=7)
    jobs.pop()()
    assert e.busiest_minute() == 7


def test_the_real_build_runs_in_a_thread(articles):
    go, called = threading.Event(), threading.Event()

    class Slow(Remote):
        def encode_once(self, texts):
            called.set()
            assert go.wait(10)
            return super().encode_once(texts)

    clock = Clock()
    r = Retriever(articles[:20], [Slow(clock), HashEmbedder()], clock=clock, sleep=clock.sleep)
    try:
        assert called.wait(10)
        r.search("سؤال", 1)  # answers although the build is stuck
        assert r.last_backend == "hash-3gram-512"
    finally:
        go.set()
    for t in threading.enumerate():
        if t.name == "build-index":
            t.join(10)
    r.search("سؤال", 1)
    assert r.last_backend == "remote-model"


def test_budget_waits_for_room():
    clock = Clock()
    budget = TextBudget(10, clock, clock.sleep)
    budget.take(6)
    budget.take(4)
    assert clock.t == 0
    budget.take(1)
    assert clock.t >= 60
    with pytest.raises(ValueError):
        budget.take(11)


def test_encode_once_makes_one_request():
    e = RemoteEmbedder(Route("gemini", "https://g.example/v1", "m", KEY), session=FakeSession(FakeResponse(status=429)))
    with pytest.raises(EmbedError) as err:
        e.encode_once(["x"])
    assert err.value.retryable
    assert KEY not in str(err.value)


def test_embedding_limit_setting(monkeypatch):
    monkeypatch.setenv("FAKE_LLM", "1")
    monkeypatch.delenv("EMBED_TEXTS_PER_MINUTE", raising=False)
    assert Config.from_env().embed_texts_per_minute == 90
    monkeypatch.setenv("EMBED_TEXTS_PER_MINUTE", "40")
    assert Config.from_env().embed_texts_per_minute == 40
