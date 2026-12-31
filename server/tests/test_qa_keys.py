"""End-to-end checks by the tester: the real run.py process, real HTTP to fake
providers, the paced index build, and the key patterns used in CI."""
import json
import os
import random
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from collections import Counter
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from test_api import ask, events

from app.config import Config
from app.data import load_articles
from app.embedder import HashEmbedder, RemoteEmbedder
from app.main import create_app
from app.providers import CATALOG, Route, llm_routes
from app.retrieval import FAILED_BACKEND_REST_S, FIELDS, Retriever, field_parts

SERVER = Path(__file__).resolve().parents[1]
REPO = SERVER.parent
FAKE = "fake-key-for-tests"
PAID = {"huggingface", "meta", "xai"}
ALL_KEYS = {spec.key_env: f"{FAKE}-{name}" for name, spec in CATALOG.items()}


# ---------- run.py and server/.env (always a temporary copy) ----------


@pytest.fixture
def server_copy(tmp_path):
    server = tmp_path / "copy" / "server"
    # Named files only: the real server/.env must never be copied.
    shutil.copytree(SERVER / "app", server / "app", ignore=shutil.ignore_patterns("__pycache__", ".env*"))
    shutil.copy(SERVER / "run.py", server / "run.py")
    (server.parent / "data").mkdir()
    shutil.copy(REPO / "data" / "laws.json", server.parent / "data" / "laws.json")
    return server


def bare_env(**extra):
    keep = {k: v for k, v in os.environ.items() if k in {"PATH", "HOME", "LANG", "SYSTEMROOT", "LD_LIBRARY_PATH"}}
    return {**keep, "FAKE_EMBED": "1", "PYTHONUNBUFFERED": "1", **extra}


def start_and_get_health(server, cwd, env):
    """Runs `python run.py` for real and returns (health, everything it printed)."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    p = subprocess.Popen(
        [sys.executable, str(server / "run.py")],
        cwd=cwd, env={**env, "PORT": str(port)}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    raw = None
    try:
        for _ in range(600):  # a busy computer can take more than 15 s
            if p.poll() is not None:
                break
            try:
                raw = opener.open(f"http://127.0.0.1:{port}/api/health", timeout=5).read().decode()
                break
            except OSError:
                time.sleep(0.1)
    finally:
        p.terminate()
        out = p.communicate(timeout=10)[0]
    assert raw is not None, out
    return json.loads(raw), raw + out


def test_run_py_from_another_folder_uses_its_own_env_file(server_copy, tmp_path):
    (server_copy / ".env").write_text(f"GROQ_API_KEY={FAKE}\nGROQ_MODELS=from-file\n")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    # A .env in the starting folder belongs to something else.
    (elsewhere / ".env").write_text(f"XAI_API_KEY={FAKE}\nGROQ_MODELS=from-decoy\n")
    health, printed = start_and_get_health(server_copy, elsewhere, bare_env())
    assert health["llm_routes"] == ["groq:from-file"]
    assert FAKE not in printed


def test_run_py_shell_value_wins(server_copy, tmp_path):
    (server_copy / ".env").write_text(f"GROQ_API_KEY={FAKE}\nGROQ_MODELS=from-file\n")
    health, _ = start_and_get_health(server_copy, tmp_path, bare_env(GROQ_MODELS="from-shell"))
    assert health["llm_routes"] == ["groq:from-shell"]


def test_run_py_shell_key_reaches_the_route(server_copy, tmp_path):
    (server_copy / ".env").write_text("GROQ_API_KEY=file-key\nMISTRAL_API_KEY=file-key\n")
    code = (
        f"import sys; sys.path.insert(0, {str(server_copy)!r}); import run; from app.providers import llm_routes; "
        "print(sorted({(r.provider, r.api_key) for r in llm_routes()}))"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], cwd=tmp_path, env=bare_env(GROQ_API_KEY="shell-key"),
        capture_output=True, text=True, timeout=60,
    )
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "[('groq', 'shell-key'), ('mistral', 'file-key')]"


def test_run_py_without_env_file(server_copy, tmp_path):
    assert not (server_copy / ".env").exists()
    health, _ = start_and_get_health(server_copy, tmp_path, bare_env(FAKE_LLM="1"))
    assert health["llm"] == "fake"
    # With no key at all it refuses to start and says why.
    out = subprocess.run(
        [sys.executable, str(server_copy / "run.py")], cwd=tmp_path, env=bare_env(),
        capture_output=True, text=True, timeout=60,
    )
    assert out.returncode != 0
    assert "No AI provider key is set" in out.stderr


# ---------- fake providers over real HTTP ----------


class Providers:
    """Answers /<provider>/chat/completions; `reply(provider, model)` gives a
    status, or a list of (text, finish_reason) chunks."""

    def __init__(self, reply):
        self.calls = []
        self.keys = {}
        lock = threading.Lock()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                provider = self.path.split("/")[1]
                with lock:
                    outer.calls.append(f"{provider}:{body['model']}")
                    outer.keys[provider] = self.headers["Authorization"]
                result = reply(provider, body["model"])
                self.send_response(result if isinstance(result, int) else 200)
                self.end_headers()
                if isinstance(result, int):
                    return
                for text, reason in result:
                    chunk = {"choices": [{"delta": {"content": text}, "finish_reason": reason}]}
                    self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
                self.wfile.write(b"data: [DONE]\n\n")

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()


@pytest.fixture
def providers(monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    started = []

    def start(reply):
        started.append(Providers(reply))
        return started[-1]

    yield start
    for p in started:
        p.http.shutdown()
        p.http.server_close()


def app_for(p, tmp_path, env=None):
    routes = [replace(r, base_url=f"{p.url}/{r.provider}") for r in llm_routes(env or ALL_KEYS)]
    app = create_app(Config(llm_routes=tuple(routes), fake_embed=True, cache_dir=tmp_path))
    return app, [r.label for r in routes]


def shown(ev):
    """The text the app is left with: everything after the last reset."""
    text = ""
    for e in ev:
        text = "" if e["type"] == "reset" else text + e.get("text", "")
    return text


FULL = [("جواب ", None), ("كامل", "stop")]
CUT = [("نصف ", None), ("جواب", "length")]


@pytest.mark.parametrize("extra", [{}, {"LLM_ORDER": "providers"}])
def test_every_free_model_is_asked_before_hugging_face_meta_xai(providers, tmp_path, extra):
    p = providers(lambda provider, model: FULL if provider == "xai" else 402)
    app, labels = app_for(p, tmp_path, {**ALL_KEYS, **extra})
    ev = events(ask(app.test_client(), "ما شروط تأسيس شركة؟"))
    assert p.calls == labels
    names = [label.split(":")[0] for label in p.calls]
    assert names[-3:] == ["huggingface", "meta", "xai"]
    assert not PAID & set(names[:-3])
    assert set(names[:-3]) == {"openrouter", "groq", "cerebras", "gemini", "mistral"}
    assert p.keys == {name: f"Bearer {FAKE}-{name}" for name in CATALOG}  # each key only to its provider
    assert shown(ev) == "جواب كامل" and ev[-1]["type"] == "done"


@pytest.mark.parametrize("extra", [{}, {"LLM_ORDER": "providers"}])
def test_two_questions_at_once_use_two_free_models(providers, tmp_path, extra):
    both = threading.Barrier(2, timeout=10)

    def reply(provider, model):
        both.wait()  # neither answers before the other has been sent
        return FULL

    p = providers(reply)
    app, labels = app_for(p, tmp_path, {**ALL_KEYS, **extra})
    out = ask_together(app, 2)
    # By default the first model (Flash-Lite) takes several questions at once.
    assert sorted(p.calls) == (sorted(labels[:2]) if extra else [labels[0]] * 2)
    assert [shown(ev) for ev in out] == ["جواب كامل"] * 2


def test_two_questions_at_once_with_free_models_down_stay_on_hugging_face(providers, tmp_path):
    both = threading.Barrier(2, timeout=10)

    def reply(provider, model):
        if provider not in PAID:
            return 402
        both.wait()
        return FULL

    p = providers(reply)
    app, _ = app_for(p, tmp_path)
    out = ask_together(app, 2)
    assert Counter(c.split(":")[0] for c in p.calls if c.split(":")[0] in PAID) == {"huggingface": 2}
    assert [shown(ev) for ev in out] == ["جواب كامل"] * 2


def ask_together(app, n):
    out = [None] * n

    def job(i):
        out[i] = events(ask(app.test_client(), "ما شروط تأسيس شركة؟", device=f"d{i}"))

    threads = [threading.Thread(target=job, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    return out


def test_no_hugging_face_route_without_its_token():
    env = {k: v for k, v in ALL_KEYS.items() if k != "HF_TOKEN"}
    for extra in ({}, {"LLM_ORDER": "providers"}, {"LLM_PROVIDERS": "huggingface,groq"}):
        routes = llm_routes({**env, **extra})
        assert routes and "huggingface" not in {r.provider for r in routes}


def test_cut_answer_is_reset_and_replaced(providers, tmp_path):
    first = []

    def reply(provider, model):
        first.append(model)
        return CUT if len(first) == 1 else FULL

    p = providers(reply)
    app, labels = app_for(p, tmp_path)
    ev = events(ask(app.test_client(), "ما شروط تأسيس شركة؟"))
    assert [e["type"] for e in ev] == ["delta", "delta", "reset", "delta", "delta", "sources", "done"]
    assert shown(ev) == "جواب كامل"
    assert p.calls == labels[:2]  # no second try on the model that cut it


def test_all_answers_cut_ends_with_the_retryable_error(providers, tmp_path):
    p = providers(lambda provider, model: CUT)
    app, labels = app_for(p, tmp_path)
    ev = events(ask(app.test_client(), "ما شروط تأسيس شركة؟"))
    assert p.calls == labels
    assert ev[-1] == {"type": "error", "code": "llm_failed", "retryable": True}
    assert not {"done", "sources"} & {e["type"] for e in ev}


# BUG-1. The fake provider always sends "[DONE]" at the end, so these also prove
# that it cannot rescue the answer; the second case adds a late "stop" as well.
FILTERED = [[("نصف ", None), ("جواب", "content_filter")], [("نصف", None), (None, "content_filter"), (None, "stop")]]


@pytest.mark.parametrize("filtered", FILTERED)
def test_filtered_answer_is_reset_and_replaced(providers, tmp_path, filtered):
    first = []

    def reply(provider, model):
        first.append(model)
        return filtered if len(first) == 1 else FULL

    p = providers(reply)
    app, labels = app_for(p, tmp_path)
    ev = events(ask(app.test_client(), "ما شروط تأسيس شركة؟"))
    types = [e["type"] for e in ev]
    assert types[0] == "delta" and types.count("reset") == 1
    assert types[types.index("reset"):] == ["reset", "delta", "delta", "sources", "done"]
    assert shown(ev) == "جواب كامل"
    assert p.calls == labels[:2]  # no second try on the model that filtered it


@pytest.mark.parametrize("filtered", FILTERED)
def test_filtered_answer_with_one_route_is_a_retryable_error(providers, tmp_path, filtered):
    p = providers(lambda provider, model: filtered)
    app, labels = app_for(p, tmp_path, {"XAI_API_KEY": FAKE})
    assert len(labels) == 1
    ev = events(ask(app.test_client(), "ما شروط تأسيس شركة؟"))
    assert p.calls == labels
    assert ev[0]["type"] == "delta"
    assert ev[-1] == {"type": "error", "code": "llm_failed", "retryable": True}
    assert not {"done", "sources"} & {e["type"] for e in ev}


def test_normal_stop_is_kept_on_the_first_route(providers, tmp_path):
    p = providers(lambda provider, model: FULL)
    app, labels = app_for(p, tmp_path)
    ev = events(ask(app.test_client(), "ما شروط تأسيس شركة؟"))
    assert [e["type"] for e in ev] == ["delta", "delta", "sources", "done"]
    assert shown(ev) == "جواب كامل" and p.calls == labels[:1]


# ---------- the paced index build ----------


class Quota:
    """A fake clock and a fake embeddings endpoint that records each request."""

    def __init__(self, seed, failure_rate, latency=2.0):
        self.now = 0.0
        self.requests = []  # (arrival time, texts, accepted)
        self.rng = random.Random(seed)
        self.failure_rate = failure_rate
        self.latency = latency
        self.model = HashEmbedder(dims=32)

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds

    def post(self, url, headers, json, timeout):  # noqa: A002 (same name as requests)
        texts = json["input"]
        ok = self.rng.random() >= self.failure_rate
        self.requests.append((self.now, texts, ok))
        self.now += self.rng.random() * self.latency
        vectors = self.model.encode(texts).tolist() if ok else []

        class Response:
            status_code = 200 if ok else 429

            def json(self):
                return {"data": [{"index": i, "embedding": v} for i, v in enumerate(vectors)]}

        return Response()

    def most_in_any_minute(self):
        return max(sum(len(x) for t, x, _ in self.requests if start <= t <= start + 60) for start, _, _ in self.requests)


@pytest.mark.parametrize("limit", [1, 17, 90, 1000])
@pytest.mark.parametrize("seed,failure_rate", [(0, 0.0), (1, 0.3), (2, 0.6)])
def test_index_build_respects_the_limit_and_sends_each_text_once(tmp_path, limit, seed, failure_rate):
    # Fewer articles for the slowest limits, all of them for the default.
    articles = load_articles(Config().laws_path)
    articles = articles if limit >= 90 else articles[:30]
    q = Quota(seed, failure_rate)
    jobs = []
    e = RemoteEmbedder(Route("gemini", "https://fake.invalid/v1", "m", FAKE), session=q)
    make = lambda: Retriever(  # noqa: E731
        articles, [e, HashEmbedder()], tmp_path, clock=q.clock, sleep=q.sleep, spawn=jobs.append, texts_per_minute=limit
    )
    r = make()
    rounds = 0
    while e.name not in r.ready():
        assert r.search(articles[3]["text"], 1)[0][0]["id"] == articles[3]["id"]  # answers meanwhile
        assert r.last_backend == "hash-3gram-512"
        while jobs:
            jobs.pop(0)()
        q.now += FAILED_BACKEND_REST_S + 1
        rounds += 1
        assert rounds < 500
    index_requests = list(q.requests)
    accepted = Counter(t for _, texts, ok in index_requests if ok for t in texts)
    wanted = {t for a in articles for name, _ in FIELDS for t in field_parts(a, name) if t.strip()}
    assert set(accepted) == wanted and set(accepted.values()) == {1}
    assert all(t.strip() for _, texts, _ in index_requests for t in texts)
    assert q.most_in_any_minute() <= limit
    # A restart reads the cache: nothing is sent.
    again = make()
    assert again.ready()[0] == e.name and jobs == [] and len(q.requests) == len(index_requests)


# ---------- key patterns ----------

WORKFLOWS = [REPO / ".github" / "workflows" / name for name in ("ci.yml", "release-apk.yml")]
# Built at run time, so this file never contains anything that looks like a key.
LOOKALIKES = {
    "openrouter": "sk-or-" + "v1-" + "0a" * 32,
    "groq": "gsk" + "_" + "Ab1" * 17,
    "huggingface": "hf" + "_" + "Ab1" * 12,
    "xai": "xai" + "-" + "Ab1" * 26,
    "meta": "LLM" + "_1234567890123456_" + "Ab1-x_" * 4,
    "gemini": "AQ" + "." + "Ab1_-" * 10,
    "gemini-old": "AI" + "za" + "Ab1_-" * 7,
}
REPO_PATTERN = (
    r"sk-or-v1-[A-Za-z0-9]{16,}|gsk_[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,}|xai-[A-Za-z0-9]{20,}"
    r"|LLM_[0-9]{6,}_[A-Za-z0-9_-]{8,}|AQ\.[A-Za-z0-9_-]{30,}|AIza[A-Za-z0-9_-]{30,}"
)


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda p: p.name)
def test_ci_secret_pattern_finds_every_kind_of_key(tmp_path, workflow):
    if not shutil.which("grep"):
        pytest.skip("no grep")
    text = workflow.read_text(encoding="utf-8")
    pattern = re.search(r"^  SECRET_PATTERN: '(.+)'$", text, re.M).group(1)

    def found(content):
        (tmp_path / "f.bin").write_bytes(b"\x00\xff\n" + content.encode() + b"\x00")
        # Pass the regex on stdin to avoid MSYS brace expansion on Windows.
        result = subprocess.run(["grep", "-rlaE", "-f", "-", "."], cwd=tmp_path,
                                input=pattern.encode(), capture_output=True)
        assert result.returncode in (0, 1), result.stderr
        return result.returncode == 0

    for name, key in LOOKALIKES.items():
        assert found(f'x="{key}"'), name
    assert found("OPENROUTER")
    # Ordinary code must not stop a release.
    for harmless in ("AQ.prototype", "gsk_", "hf_config", "xai-", "LLM_1_", "AIza", "hash_function"):
        assert not found(harmless), harmless


def test_no_key_in_the_files_git_would_commit():
    if not shutil.which("git") or not (REPO / ".git").exists():
        pytest.skip("not a git checkout")
    out = subprocess.run(
        ["git", "grep", "--untracked", "-naE", REPO_PATTERN], cwd=REPO, capture_output=True, text=True, errors="replace"
    )
    assert out.returncode in (0, 1), out.stderr
    # File and line only, never the value.
    places = [":".join(line.split(":", 2)[:2]) for line in out.stdout.splitlines()]
    assert places == []
