"""tool/check_online.py, run again and again against a server behind a stand-in for Google."""
import importlib.util
import threading
from pathlib import Path

import pytest
import waitress

from app.config import Config
from app.main import create_app

TOOL = Path(__file__).resolve().parents[2] / "tool" / "check_online.py"
spec = importlib.util.spec_from_file_location("check_online", TOOL)
check_online = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_online)


@pytest.fixture
def online(tmp_path, monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setattr(check_online, "MODEL", "hash-3gram-512")
    servers = []

    def start(google_adds_the_address=True, **settings):
        app = create_app(Config(fake_llm=True, fake_embed=True, cache_dir=tmp_path, forwarded_for_from_end=1,
                                search_rate_per_minute=20, search_rate_per_day=200, search_rate_address_per_minute=60,
                                **{"search_rate_address_per_day": 600, **settings}))

        def google(environ, start_response):
            if google_adds_the_address:
                sent = environ.get("HTTP_X_FORWARDED_FOR")
                environ["HTTP_X_FORWARDED_FOR"] = f"{sent}, 41.0.0.1" if sent else "41.0.0.1"
            return app(environ, start_response)

        s = waitress.create_server(google, host="127.0.0.1", port=0, clear_untrusted_proxy_headers=False)
        servers.append(s)
        threading.Thread(target=s.run, daemon=True).start()
        return f"http://127.0.0.1:{s.effective_port}"

    yield start
    for s in servers:
        s.close()


def run(url, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["check_online.py", url])
    code = 0
    try:
        check_online.main()
    except SystemExit as e:
        code = e.code
    return code, capsys.readouterr().out


def test_twice_in_a_minute_and_over_the_day(online, monkeypatch, capsys):
    url = online(search_rate_address_per_day=70)
    for _ in range(3):
        code, out = run(url, monkeypatch, capsys)
        assert code == 0 and out.count("OK ") == 5, out


def test_a_limit_that_can_be_passed_is_a_problem_each_time(online, monkeypatch, capsys):
    url = online(google_adds_the_address=False)
    for _ in range(2):
        code, out = run(url, monkeypatch, capsys)
        assert code and "PROBLEM changing the phone" in out and out.count("PROBLEM") == 1


def test_no_question_left_today(online, monkeypatch, capsys):
    code, out = run(online(rate_all_per_day=0), monkeypatch, capsys)
    assert code == 0 and "LATER   a question gets an answer" in out and "tomorrow" in out


@pytest.mark.parametrize("codes,seconds,expected", [
    ([200] * 60 + [429] * 5, 5, "OK"),
    ([429] * 65, 5, "OK"),
    ([200] * 65, 5, "PROBLEM"),
    ([200] * 62 + [429] * 3, 5, "PROBLEM"),
    ([200] * 65, 70, "LATER"),
    ([200] * 30 + [503] * 35, 5, "LATER"),
    ([0] * 65, 5, "LATER"),
])
def test_judge_limit(codes, seconds, expected):
    assert check_online.judge_limit(codes, seconds) == expected
