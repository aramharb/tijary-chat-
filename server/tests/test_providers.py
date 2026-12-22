"""The .env file, paid providers, and answers cut by the token limit."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from test_api import ask, events
from test_fallback import KEY, QUESTION, FakeResponse, Scripted, chain, client_for, delta, run, text_of

from app.config import Config, load_env_file
from app.llm import RESET, LlmError
from app.main import build_llm, create_app
from app.providers import CATALOG, llm_routes

SERVER = Path(__file__).resolve().parents[1]
REPO = SERVER.parent
ALL_KEYS = {spec.key_env: "k" for spec in CATALOG.values()}
PAID = ["huggingface:openai/gpt-oss-120b", "meta:muse-spark-1.3", "xai:grok-4.3"]


def paid(label, *scripts):
    route = Scripted(label, *scripts)
    route.paid = True
    return route


# ---------- server/.env ----------


def test_env_file_fills_only_what_is_missing(tmp_path):
    path = tmp_path / ".env"
    path.write_text(
        "# comment\n\nA=from-file\nB = 'quoted # value' # note\nexport C=c#1 # note\nD=\nbroken line\nE=x=y\nF= # empty\n",
        encoding="utf-8-sig",
    )
    env = {"A": "from-shell"}
    load_env_file(path, env)
    assert env == {"A": "from-shell", "B": "quoted # value", "C": "c#1", "D": "", "E": "x=y", "F": ""}


def test_missing_env_file_is_fine(tmp_path):
    env = {}
    load_env_file(tmp_path / ".env", env)
    assert env == {}


def test_run_py_reads_the_env_file_next_to_it(tmp_path):
    # A copy of the server, so that the real server/.env is never read.
    server = tmp_path / "server"
    shutil.copytree(SERVER / "app", server / "app", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(SERVER / "run.py", server / "run.py")
    (tmp_path / "data").mkdir()
    shutil.copy(REPO / "data" / "laws.json", tmp_path / "data" / "laws.json")
    (server / ".env").write_text(f"GROQ_API_KEY={KEY}\nFAKE_EMBED=1\n")
    known = {*ALL_KEYS, "FAKE_LLM", "LLM_PROVIDERS", "GROQ_MODELS", "LLM_MIN_PARAMS_B"}
    env = {k: v for k, v in os.environ.items() if k not in known}
    code = (
        f"import sys; sys.path.insert(0, {str(server)!r}); import run; "
        "print(run.app.test_client().get('/api/health').get_data(as_text=True))"
    )
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    out = subprocess.run([sys.executable, "-c", code], cwd=elsewhere, env=env, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout)["llm_routes"] == [f"groq:{m.id}" for m in CATALOG["groq"].models]
    assert KEY not in out.stdout + out.stderr


def test_example_file_names_every_key_and_holds_none():
    env = {}
    load_env_file(SERVER / ".env.example", env)
    assert env == {name: "" for name in ALL_KEYS}


def test_only_the_example_file_can_be_committed():
    if not shutil.which("git") or not (REPO / ".git").exists():
        pytest.skip("not a git checkout")

    def ignored(path):
        return subprocess.run(["git", "check-ignore", "-q", path], cwd=REPO).returncode == 0

    assert ignored("server/.env") and ignored("server/.env.local") and ignored("app/.env.example")
    assert not ignored("server/.env.example")


# ---------- paid providers ----------


@pytest.mark.parametrize(
    "extra", [{}, {"LLM_ORDER": "providers"}, {"LLM_PROVIDERS": "xai,meta,huggingface,mistral,groq", "LLM_ORDER": "providers"}]
)
def test_paid_providers_come_last_in_a_fixed_order(extra):
    routes = llm_routes({**ALL_KEYS, **extra})
    assert [r.label for r in routes][-3:] == PAID
    assert [r.paid for r in routes] == [False] * (len(routes) - 3) + [True] * 3


def test_paid_provider_is_off_without_its_key():
    env = {**ALL_KEYS, "HF_TOKEN": ""}
    assert "huggingface" not in {r.provider for r in llm_routes(env)}


def test_paid_route_is_not_used_while_free_ones_are_only_busy():
    a, b = Scripted("a", ["A1", "x"], ["A2"]), Scripted("b", ["B1", "x"])
    p = paid("p", ["P"])
    c, _ = chain(p, a, b)  # even when listed first
    g1, g2, g3 = (c.stream([{"role": "user", "content": QUESTION}]) for _ in range(3))
    assert [next(g1), next(g2), next(g3)] == ["A1", "B1", "A2"]
    assert p.calls == []


def test_paid_routes_are_the_last_resort_in_order():
    a = Scripted("a", LlmError("rate_limited", 429, retry_after=600), LlmError("server", 500))
    p1 = paid("p1", ["P1", "x"], ["P1 again"], LlmError("payment", 402))
    p2 = paid("p2", ["P2"])
    c, _ = chain(a, p1, p2)
    first = c.stream([{"role": "user", "content": QUESTION}])
    assert next(first) == "P1"  # the free route failed
    assert text_of(run(c)) == "P1 again"  # p1 is busy but p2 waits its turn
    assert len(a.calls) == 1  # the free route is resting
    assert text_of(run(c)) == "P2"


def test_enough_attempts_to_reach_the_paid_routes():
    routes = tuple(llm_routes(ALL_KEYS))
    llm = build_llm(Config(llm_routes=routes))
    assert llm.settings.max_attempts >= 2 * len(routes)
    assert [c.paid for c in llm.clients] == [r.paid for r in routes]


# ---------- answers cut by the token limit ----------


@pytest.mark.parametrize("lines", [[delta("نصف"), delta(" جواب", "length"), "data: [DONE]"], [delta(None, "length")]])
def test_length_is_a_failure(lines):
    c, session = client_for(FakeResponse(lines=lines))
    with pytest.raises(LlmError) as e:
        list(c.stream([]))
    assert e.value.kind == "length"
    assert session.requests[0][1]["json"]["max_tokens"] == 3000


@pytest.mark.parametrize("reason", ["content_filter", "CONTENT_FILTER", "SAFETY", "tool_calls", "something_new"])
@pytest.mark.parametrize("tail", [[], ["data: [DONE]"], [delta(None, "stop"), "data: [DONE]"]])
@pytest.mark.parametrize("text", ["نصف", None])
def test_abnormal_end_is_a_failure(reason, tail, text):
    c, _ = client_for(FakeResponse(lines=[delta(text), delta(None, reason), *tail]))
    with pytest.raises(LlmError) as e:
        list(c.stream([]))
    assert e.value.kind == "stopped"


def test_failing_reason_after_a_normal_one_is_a_failure():
    c, _ = client_for(FakeResponse(lines=[delta("نصف", "stop"), delta(None, "content_filter"), "data: [DONE]"]))
    with pytest.raises(LlmError, match="stopped"):
        list(c.stream([]))


def test_length_in_upper_case_is_a_failure():
    c, _ = client_for(FakeResponse(lines=[delta("نصف", "LENGTH"), "data: [DONE]"]))
    with pytest.raises(LlmError, match="length"):
        list(c.stream([]))


@pytest.mark.parametrize("reason", ["stop", "STOP", "eos", "eos_token", "stop_sequence", "end_turn", None, ""])
def test_normal_end_is_accepted(reason):
    c, _ = client_for(FakeResponse(lines=[delta("جواب"), delta(None, reason), "data: [DONE]"]))
    assert list(c.stream([])) == ["جواب"]


def test_filtered_answer_is_replaced_by_the_next_route(cfg):
    a, session = client_for(FakeResponse(lines=[delta("نصف"), delta(None, "content_filter"), "data: [DONE]"]))
    c, _ = chain(a, Scripted("b", ["جواب كامل"]))
    ev = events(ask(create_app(cfg, llm=c).test_client(), QUESTION))
    types = [e["type"] for e in ev]
    assert types.count("reset") == 1 and types.count("done") == 1
    assert types.index("reset") < types.index("done")
    assert len(session.requests) == 1  # not retried


def test_filtered_answer_alone_is_a_retryable_error(cfg):
    a, _ = client_for(FakeResponse(lines=[delta("نصف"), delta(None, "content_filter"), "data: [DONE]"]))
    c, _ = chain(a)
    ev = events(ask(create_app(cfg, llm=c).test_client(), QUESTION))
    assert ev[-1] == {"type": "error", "code": "llm_failed", "retryable": True}
    assert not {"done", "sources"} & {e["type"] for e in ev}


def test_cut_answer_moves_on_without_retrying_the_same_route(cfg):
    a = Scripted("a", ["نصف", LlmError("length")], ["never"])
    b = Scripted("b", ["جواب كامل"])
    c, _ = chain(a, b)
    out = run(c)
    assert out == ["نصف", RESET, "جواب كامل"]
    assert len(a.calls) == 1
    assert c.resting() == []


def test_api_never_says_done_when_every_answer_is_cut(cfg):
    c, _ = chain(Scripted("a", ["نصف", LlmError("length")]), Scripted("b", ["نصف", LlmError("length")]))
    ev = events(ask(create_app(cfg, llm=c).test_client(), QUESTION))
    assert ev[-1] == {"type": "error", "code": "llm_failed", "retryable": True}
    assert not {"done", "sources"} & {e["type"] for e in ev}


@pytest.mark.parametrize("value,expected", [(None, 3000), ("", 3000), ("abc", 3000), ("0", 3000), ("4096", 4096)])
def test_token_limit_setting(monkeypatch, value, expected):
    monkeypatch.setenv("GROQ_API_KEY", KEY)
    monkeypatch.delenv("FAKE_LLM", raising=False)
    monkeypatch.delenv("LLM_MAX_TOKENS", raising=False)
    if value is not None:
        monkeypatch.setenv("LLM_MAX_TOKENS", value)
    cfg = Config.from_env()
    assert cfg.max_tokens == expected
    assert {c.max_tokens for c in build_llm(cfg).clients} == {expected}
