"""QA (tester-engineer): search order, waits, limit, parts, neighbours and
follow-ups, checked from outside: a fake Gemini on loopback HTTP, and rules
written again here instead of imported."""
import json
import logging
import random
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import pytest
from conftest import CiteAll
from test_api import ask, events

from app import retrieval
from app.config import EMBEDDING_MODEL, Config
from app.data import load_articles
from app.embedder import EmbedError, HashEmbedder, RemoteEmbedder, TextBudget
from app.main import build_embedders, create_app
from app.prompt import CUT, citation
from app.providers import Route
from app.retrieval import FIELDS, Retriever, add_neighbours, field_parts, split_text

KEY = "qa-key-not-real-7777"
GEMINI = "gemini:gemini-embedding-001"


@pytest.fixture(scope="module")
def articles():
    return load_articles(Config().laws_path)


class Local(HashEmbedder):
    """Stands for the local model (its download is blocked where this runs)."""

    name = "local-stand-in"


class Gemini:
    """An HTTP server that speaks the embeddings protocol. `mode` is ok, 429,
    500, hang (never answers) or drip (one byte at a time)."""

    def __init__(self):
        self.mode, self.requests, self.stop = "ok", [], threading.Event()
        gemini, model = self, HashEmbedder(dims=64)

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self):  # noqa: N802
                texts = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["input"]
                mode = gemini.mode
                gemini.requests.append((mode, texts))
                rows = model.encode(texts).tolist()
                body = json.dumps({"data": [{"index": i, "embedding": r} for i, r in enumerate(rows)]}).encode()
                if mode == "hang":
                    gemini.stop.wait(15)
                try:
                    self.send_response(int(mode) if mode.isdigit() else 200)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    if mode == "drip":
                        for i in range(40):
                            self.wfile.write(body[i : i + 1])
                            self.wfile.flush()
                            if gemini.stop.wait(0.25):
                                return
                    self.wfile.write(body)
                except OSError:
                    pass

            def log_message(self, *args):
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.http.daemon_threads = True
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.route = Route("gemini", f"http://127.0.0.1:{self.http.server_port}/v1", "gemini-embedding-001", KEY)

    def close(self):
        self.stop.set()
        self.http.shutdown()
        self.http.server_close()


@pytest.fixture
def gemini(monkeypatch):
    for name in ("http_proxy", "HTTP_PROXY", "all_proxy", "ALL_PROXY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    g = Gemini()
    yield g
    g.close()


def wait_for(condition, seconds=10):
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "waited too long"
        time.sleep(0.02)


def server(gemini, tmp_path, laws_path=None):
    # A high limit, so that the fake index is built in a moment.
    cfg = Config(fake_llm=True, cache_dir=tmp_path, embed_texts_per_minute=100_000, rate_per_minute=100,
                 **({"laws_path": laws_path} if laws_path else {}))
    return create_app(cfg, [RemoteEmbedder(gemini.route), Local(), HashEmbedder()]).test_client()


def backend(client):
    return client.get("/api/health").json["embedder"]


# ---------- 1. order ----------


@pytest.mark.parametrize(
    "key,setting,expected",
    [
        (KEY, None, [GEMINI, EMBEDDING_MODEL, "hash-3gram-512"]),
        (None, None, [EMBEDDING_MODEL, "hash-3gram-512"]),
        ("  ", None, [EMBEDDING_MODEL, "hash-3gram-512"]),
        (KEY, "", [GEMINI, EMBEDDING_MODEL, "hash-3gram-512"]),
        (KEY, "local,gemini", [EMBEDDING_MODEL, GEMINI, "hash-3gram-512"]),
        (KEY, "hash", ["hash-3gram-512"]),
        (None, "gemini", ["hash-3gram-512"]),
        (KEY, "gemini, nonsense", [GEMINI, "hash-3gram-512"]),
    ],
)
def test_order_from_the_environment(monkeypatch, key, setting, expected):
    for name in ("GEMINI_API_KEY", "OPENROUTER_API_KEY", "EMBED_PROVIDERS", "FAKE_EMBED", "GEMINI_EMBED_MODEL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("FAKE_LLM", "1")
    if key is not None:
        monkeypatch.setenv("GEMINI_API_KEY", key)
    if setting is not None:
        monkeypatch.setenv("EMBED_PROVIDERS", setting)
    assert [e.name for e in build_embedders(Config.from_env())] == expected


# ---------- 2. fallback, over HTTP, with the wait ----------


@pytest.mark.parametrize(
    "mode,least,most,tries", [("429", 0, 0.5, 1), ("500", 0.3, 1.0, 2), ("hang", 3.9, 4.6, 1), ("drip", 3.9, 4.6, 1)]
)
def test_chat_waits_little_then_uses_the_local_model(gemini, tmp_path, articles, caplog, mode, least, most, tries):
    client = server(gemini, tmp_path)
    wait_for(lambda: backend(client) == GEMINI)
    question = articles[0]["text"][:200]
    assert events(ask(client, question))[-1]["type"] == "done"
    assert backend(client) == GEMINI
    gemini.mode, before = mode, len(gemini.requests)
    with caplog.at_level(logging.DEBUG):
        started = time.monotonic()
        ev = events(ask(client, question))
        waited = time.monotonic() - started
    print(f"QA wait, {mode}: {waited:.2f} s")
    assert least <= waited <= most
    assert ev[-1]["type"] == "done" and ev[-2]["sources"][0]["id"] == articles[0]["id"]
    assert backend(client) == Local.name
    assert len(gemini.requests) - before == tries
    started = time.monotonic()  # the next question does not wait again
    ask(client, question).get_data()
    assert time.monotonic() - started < 0.5 and len(gemini.requests) - before == tries
    assert question not in caplog.text and KEY not in caplog.text


@pytest.mark.parametrize("mode", ["hang", "429", "500"])
def test_chat_answers_at_once_while_the_index_builds(gemini, tmp_path, articles, mode):
    gemini.mode = mode
    client = server(gemini, tmp_path)
    wait_for(lambda: gemini.requests)
    started = time.monotonic()
    ev = events(ask(client, articles[0]["text"][:200]))
    assert time.monotonic() - started < 0.5
    assert ev[-2]["sources"][0]["id"] == articles[0]["id"] and backend(client) == Local.name


# ---------- 3. the limit ----------


class Clock:
    t = 0.0

    def __call__(self):
        return self.t


class Counting:
    """A remote model that notes when each text is sent."""

    remote, name = True, GEMINI

    def __init__(self, clock, dims=64):
        self.clock, self.sent, self.model = clock, [], HashEmbedder(dims=dims)

    def encode_once(self, texts):
        self.sent.append((self.clock(), len(texts)))
        return self.model.encode(texts)

    def encode(self, texts, allow=lambda n: True):
        if not allow(len(texts)):
            raise retrieval.OverBudget("full")
        return self.encode_once(texts)

    def busiest_minute(self):
        return max(sum(n for t, n in self.sent if start <= t <= start + 60) for start, _ in self.sent)


def test_index_then_a_flood_of_follow_ups_never_passes_100(tmp_path, articles):
    clock, jobs = Clock(), []
    e = Counting(clock)
    asked = []

    def sleep(seconds):  # questions keep coming while the index build waits
        asked.append(r.search_for_chat("وفي شركة المفاوضة؟", "كيف يعزل الوكيل؟"))
        clock.t += seconds

    r = Retriever(articles, [e, Local()], tmp_path, clock=clock, sleep=sleep, spawn=jobs.append)
    jobs.pop()()
    assert asked and r.ready()[0] == GEMINI
    used = []
    for _ in range(400):  # right after the build, 2 texts every half second
        r.search_for_chat("وفي شركة المفاوضة؟", "كيف يعزل الوكيل؟")
        used.append(r.last_backend)
        clock.t += 0.5
    assert {GEMINI, Local.name} == set(used)
    assert e.busiest_minute() <= 100


def test_limit_holds_with_real_threads():
    clock, sent, lock = Clock(), [], threading.Lock()

    def sleep(seconds):
        with lock:
            clock.t += min(seconds, 1)

    budget = TextBudget(100, clock, sleep, index_limit=90)

    def index():
        for _ in range(12):
            budget.take(30)

    def questions():
        rng = random.Random(1)
        for _ in range(300):
            budget.try_take(rng.choice([1, 2]))

    original = budget._wait_s

    def noted(n, limit):
        wait = original(n, limit)
        if not wait:
            with lock:
                sent.append(n)
        # The window itself, read from the inside, may never hold more than 100.
        assert sum(c for _, c in list(budget._sent)) <= 100
        return wait

    budget._wait_s = noted
    threads = [threading.Thread(target=f) for f in (index, questions, questions, questions)]
    [t.start() for t in threads]
    [t.join(20) for t in threads]
    assert not any(t.is_alive() for t in threads) and sum(sent) >= 360


# ---------- 4. parts ----------


def squash(text):
    return re.sub(r"\s+", "", text)


def test_parts_lose_no_character(articles):
    rng = random.Random(3)
    made = ["".join(rng.choice("ابت .،؛؟\n:") * rng.randint(1, 3) for _ in range(rng.randint(1, 3000))) for _ in range(300)]
    for text in [a["text"] for a in articles] + made:
        parts = split_text(text)
        assert squash("".join(parts)) == squash(text)
        assert max(map(len, parts)) <= 750 and all(len(p) <= 600 for p in parts[:-1])


def test_the_end_of_long_articles_finds_them_as_the_server_searches(articles):
    """With the server's own weights and rules. The end of an article seldom says what it
    is about, and the licences all end with the same kind of references, so the penalty on
    the Commercial Code and the licences costs most of their ends: 118 of 288 are found.
    The bar is set there (40%), not where one would like it."""
    long = [a for a in articles if len(field_parts(a, "text")) > 1]
    old = sum(a["id"] <= 689 for a in long)
    assert old > 100 and len(long) - old > 200

    def found(k, split):  # how many of the laws 1 to 689, and of the later ones
        r = Retriever(articles, HashEmbedder(), split=split)
        hits = [0, 0]
        for a in long:
            results = r.search(a["text"][-120:], k)
            ids = [x["id"] for x, _ in results]
            assert len(set(ids)) == k and all(x in articles for x, _ in results)  # once and whole
            hits[a["id"] > 689] += a["id"] in ids
        return hits

    whole, parts = found(5, None), found(5, True)  # the local models' way, then the remote ones'
    print(f"QA end of long articles in the top 5: whole {whole}, in parts {parts} of {[old, len(long) - old]}")
    for hits in (whole, parts):
        assert hits[0] >= 0.95 * old and hits[1] >= 0.40 * (len(long) - old)
    assert parts[0] >= whole[0] and parts[1] > whole[1]  # the best part counts, not only the whole text


@pytest.mark.parametrize("name,value", [("PART_CHARS", 300), ("SPLIT_FIELDS", ())])
def test_changed_rule_rebuilds_a_remote_index(tmp_path, articles, monkeypatch, name, value):
    def start():
        clock, jobs = Clock(), []
        e = Counting(clock)
        r = Retriever(articles, [e], tmp_path, clock=clock, sleep=lambda s: setattr(clock, "t", clock.t + s), spawn=jobs.append)
        for job in jobs:
            job()
        assert r.ready() == [GEMINI]
        assert len(r._backends[0].matrices["text"]) == sum(len(field_parts(a, "text")) for a in articles)
        return sum(n for _, n in e.sent)

    def all_texts():
        return {t for a in articles for n, _ in FIELDS for t in field_parts(a, n) if t.strip()}

    everything, before = start(), all_texts()
    assert start() == 0
    if name == "PART_CHARS":
        monkeypatch.setattr(retrieval.split_text, "__defaults__", (value, 100))
    else:
        monkeypatch.setattr(retrieval, name, value)
    new = start()  # rebuilt (checked in start), and only the texts that changed are sent
    assert everything == len(before) and new == len(all_texts() - before)
    assert new > 0 or name == "SPLIT_FIELDS"  # whole texts were saved already


# ---------- saved progress ----------


def test_killed_server_sends_no_text_twice(tmp_path, articles):
    """Stopped after each batch in turn, as if the process was killed there."""
    clock, sent, starts = Clock(), [], 0

    class Killed(BaseException):
        pass

    class Dying(Counting):
        def encode_once(self, texts):
            if len(self.sent) == 2:
                raise Killed
            sent.extend(texts)
            return super().encode_once(texts)

    while True:
        starts += 1
        jobs = []
        r = Retriever(articles, [Dying(clock), Local()], tmp_path, clock=clock,
                      sleep=lambda s: setattr(clock, "t", clock.t + s), spawn=jobs.append)
        try:
            for job in jobs:
                job()
            break
        except Killed:
            assert starts < 200
    assert r.ready()[0] == GEMINI and starts > 2
    assert len(sent) == len(set(sent)) == len({t for a in articles for n, _ in FIELDS for t in field_parts(a, n) if t.strip()})
    saved = b"".join(p.read_bytes() for p in tmp_path.iterdir())
    assert articles[0]["text"][:40].encode() not in saved


def test_saved_vectors_are_those_of_the_right_text(tmp_path, articles):
    """Other laws first, then a reordered and changed set: same index as a fresh one."""
    changed = [{**a, "id": i} for i, a in enumerate(reversed(articles), 1)]
    changed[5] = {**changed[5], "text": "نص معدل " + changed[5]["text"]}

    def build(laws, folder):
        clock, jobs = Clock(), []
        r = Retriever(laws, [Counting(clock)], folder, clock=clock, sleep=lambda s: setattr(clock, "t", clock.t + s), spawn=jobs.append)
        for job in jobs:
            job()
        return r._backends[0].matrices

    build(articles, tmp_path / "a")
    resumed, fresh = build(changed, tmp_path / "a"), build(changed, tmp_path / "b")
    for name, _ in FIELDS:
        np.testing.assert_array_equal(resumed[name], fresh[name])


def test_index_recovers_when_the_model_changes_its_vector_size(tmp_path, articles):
    """The provider changes the size of its vectors under the same name while the
    index is half built: the saved ones are of no use any more."""
    clock = Clock()

    def start(e):
        jobs = []
        r = Retriever(articles, [e, Local()], tmp_path, clock=clock, sleep=lambda s: setattr(clock, "t", clock.t + s),
                      spawn=lambda job: jobs.append(job))
        for _ in range(6):
            while jobs:
                jobs.pop(0)()
            clock.t += 200
            r.search("سؤال", 1)
        return r

    class Stops(Counting):
        def encode_once(self, texts):
            if len(self.sent) == 3:
                raise EmbedError("status 401")
            return super().encode_once(texts)

    half = Stops(clock)
    start(half)
    r = start(Counting(clock, dims=32))
    assert r.ready()[0] == GEMINI


# ---------- 5. neighbours ----------


def expected_chat(laws, best):
    """The rule of the validated prompt, written from its words."""
    place = lambda a: (a.get("law"), a.get("chapter"), a.get("section"))  # noqa: E731
    allowed = {n for i in best for n in (i - 1, i + 1) if 0 <= n < len(laws) and place(laws[n]) == place(laws[i])} - set(best)
    return allowed


def check_neighbours(laws, best):
    sent = add_neighbours(laws, best)
    allowed = expected_chat(laws, best)
    size = sum(len(laws[i]["text"]) for i in sent)
    assert sent[: len(best)] == best and len(set(sent)) == len(sent) and len(sent) <= max(10, len(best))
    assert set(sent[len(best) :]) <= allowed
    assert len(sent) == len(best) or size <= 7000
    # Whatever was left out did not fit, or the list was full.
    for n in allowed - set(sent):
        assert len(sent) == 10 or size + len(laws[n]["text"]) > 7000 or any(
            size - len(laws[m]["text"]) + len(laws[n]["text"]) > 7000 for m in sent[len(best) :]
        )
    # Neighbours of stronger articles come first.
    place = lambda i: (laws[i].get("law"), laws[i].get("chapter"), laws[i].get("section"))  # noqa: E731
    strongest = [min(best.index(b) for b in best if abs(b - n) == 1 and place(b) == place(n)) for n in sent[len(best) :]]
    assert strongest == sorted(strongest)
    return sent


def test_neighbours_of_random_picks(articles):
    rng = random.Random(5)
    for _ in range(3000):
        start = rng.randrange(len(articles))
        near = [i for i in range(max(0, start - 6), min(len(articles), start + 7))]
        check_neighbours(articles, rng.sample(near if rng.random() < 0.5 else range(len(articles)), 5))


def test_first_and_last_article_of_every_chapter(articles):
    place = lambda a: (a["law"], a["chapter"], a["section"])  # noqa: E731
    edges = 0
    for i in range(1, len(articles)):
        if place(articles[i]) != place(articles[i - 1]):
            edges += 1
            assert i - 1 not in add_neighbours(articles, [i]) and i not in add_neighbours(articles, [i - 1])
    assert edges > 10
    assert add_neighbours(articles, [0])[0] == 0 and add_neighbours(articles, [len(articles) - 1])[0] == len(articles) - 1
    assert -1 not in add_neighbours(articles, [0])


def test_five_very_long_articles_are_sent_alone_and_whole():
    laws = [{"id": i, "text": "ن" * 12_000, "law": "ق", "chapter": "1"} for i in range(20)]
    assert check_neighbours(laws, [3, 6, 9, 12, 15]) == [3, 6, 9, 12, 15]


def test_sources_are_exactly_what_the_ai_received(tmp_path, articles):
    llm = CiteAll()
    cfg = Config(fake_llm=True, fake_embed=True, cache_dir=tmp_path, rate_per_minute=1000)
    client = create_app(cfg, llm=llm).test_client()
    history = [{"role": "user", "content": "كيف يعزل الوكيل؟"}, {"role": "assistant", "content": "جواب"}]
    by_id = {a["id"]: a for a in articles}
    asked = 0
    for n, a in enumerate(articles[::9]):
        prompts = len(llm.prompts)
        sources = events(ask(client, a["text"][:150], history if n % 2 else ()))[-2]["sources"]
        if len(llm.prompts) == prompts:  # refused before the AI: off topic or no evidence
            assert not sources
            continue
        asked += 1
        blocks = llm.prompts[-1]
        at = [blocks.index(f"صيغة الاستشهاد: **{citation(by_id[s['id']])}**") for s in sources]
        for s, start, end in zip(sources, at, [*at[1:], len(blocks)]):  # a long text may be shortened, not left out
            text, block = by_id[s["id"]]["text"], blocks[start:end]
            assert f"النص القانوني: {text}" in block or (CUT in block and f"النص القانوني: {text[:60]}" in block)
        assert at == sorted(at) and blocks.count("النص القانوني: ") == len(sources)
    assert asked > 40


# ---------- 6 and 7. follow-ups are for the chat only ----------


def test_sarl_follow_up_and_new_topic(citing_client):
    def sources(question, previous=None):
        history = [{"role": "user", "content": previous}, {"role": "assistant", "content": "جواب"}] if previous else []
        return [s["id"] for s in events(ask(citing_client, question, history))[-2]["sources"]]

    # "How is the manager of a general partnership removed?" then "and for an SARL?"
    laws = {a["id"]: a for a in load_articles(Config().laws_path)}
    follow = sources("وبالنسبة لشركة ذات مسؤولية محدودة؟", "كيف يتم عزل الوكيل في شركة المفاوضة؟")
    assert any("وكيل" in laws[i]["text"] and "المسؤولية المحدودة" in laws[i]["chapter"] for i in follow[:5])
    alone = sources("ما هي شروط الحصول على علامة المؤسسة الناشئة؟")
    after = sources("ما هي شروط الحصول على علامة المؤسسة الناشئة؟", "كيف يتم عزل الوكيل في شركة المفاوضة؟")
    assert len(set(alone[:5]) & set(after[:5])) >= 4 and alone[0] == after[0]


def test_search_returns_only_top_k_and_ignores_history(client):
    query = "كيف يعزل الوكيل؟"
    ids = [a["id"] for a in client.post("/api/search", json={"query": query, "top_k": 20}).json["results"]]
    for k in (1, 3, 5, 10, 20):
        r = client.post("/api/search", json={"query": query, "top_k": k, "previous": "المؤسسة الناشئة",
                                             "messages": [{"role": "user", "content": "المؤسسة الناشئة"}]}).json["results"]
        assert [a["id"] for a in r] == ids[: len(r)] and 1 <= len(r) <= k  # weak ones are filtered out
        assert [a["score"] for a in r] == sorted((a["score"] for a in r), reverse=True)
    assert len(client.post("/api/search", json={"query": query}).json["results"]) <= 5


# ---------- 9. more laws ----------


def test_server_with_a_much_larger_data_file(gemini, tmp_path, articles):
    """1,200 more articles, some very long, one label shared with an old law."""
    rng = random.Random(9)
    words = sorted({w for a in articles for w in a["text"].split()})
    more = [
        {**articles[0], "id": 5000 + n, "article": f"الفصل {n}", "law": "قانون تجريبي", "chapter": f"باب {n // 20}", "section": None,
         "text": " ".join(rng.choices(words, k=2000 if n % 100 == 0 else 60))}
        for n in range(1, 1201)
    ]
    more[18]["text"] = "تربية النحل في الواحات تخضع لترخيص مسبق. " + more[18]["text"]
    path = tmp_path / "laws.json"
    path.write_text(json.dumps([*articles, *more], ensure_ascii=False), encoding="utf-8")
    client = server(gemini, tmp_path / "cache", path)
    wait_for(lambda: backend(client) == GEMINI, 40)
    assert client.get("/api/health").json["articles"] == len(articles) + 1200
    sources = events(ask(client, "هل تربية النحل في الواحات تخضع لترخيص مسبق؟"))[-2]["sources"]
    ids = [s["id"] for s in sources]
    assert ids[0] == 5019 and 5020 not in ids  # 20 starts the next chapter
    assert client.get("/api/articles/19").json == next(a for a in articles if a["id"] == 19)
