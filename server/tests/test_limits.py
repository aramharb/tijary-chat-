"""Usage limits per device, per internet address and for everyone, and how the hosted
server knows the caller's address."""
import logging

import pytest
from test_api import ask

from app.config import Config
from app.main import create_app
from app.ratelimit import DAY, RateLimiter, UsageLimits, caller_address

QUESTION = "ما شروط تأسيس شركة؟"
GOOGLE = "169.254.169.126"  # what the connection shows on Cloud Run, the same for everyone


@pytest.fixture(scope="module")
def cache(tmp_path_factory):
    return tmp_path_factory.mktemp("cache")  # one index for every server of this file


def server(cache, **limits):
    """The hosted server: the last entry of X-Forwarded-For is Google's."""
    cfg = Config(fake_llm=True, fake_embed=True, cache_dir=cache, forwarded_for_from_end=1,
                 **{"rate_per_minute": None, "rate_per_day": None, **limits})
    return create_app(cfg).test_client()


def chat(client, device="d1", address="41.0.0.1", forged=""):
    return client.post("/api/chat", json={"messages": [{"role": "user", "content": QUESTION}]},
                       headers=headers(device, address, forged), environ_base={"REMOTE_ADDR": GOOGLE}, buffered=True).status_code


def search(client, device="d1", address="41.0.0.1", forged=""):
    return client.post("/api/search", json={"query": QUESTION}, headers=headers(device, address, forged),
                       environ_base={"REMOTE_ADDR": GOOGLE}, buffered=True).status_code


def headers(device, address, forged):
    return {"X-Device-Id": device, "X-Forwarded-For": f"{forged}, {address}" if forged else address}


# ---------- through the API ----------


def test_new_device_ids_and_forged_headers_stay_under_the_address_limit(cache):
    client = server(cache, rate_address_per_minute=3)
    codes = [chat(client, f"new-{n}", forged=f"9.9.9.{n}, 8.8.8.{n}") for n in range(5)]
    assert codes == [200, 200, 200, 429, 429]
    assert chat(client, "new-0", address="41.0.0.2") == 200


def test_repeated_headers_do_not_change_the_address(cache):
    client = server(cache, rate_address_per_minute=2)
    codes = []
    for n in range(4):
        r = client.post("/api/chat", json={"messages": [{"role": "user", "content": QUESTION}]},
                        headers=[("X-Device-Id", f"n{n}"), ("X-Forwarded-For", f"9.9.9.{n}"),
                                 ("X-Forwarded-For", "41.0.0.1")], buffered=True)
        codes.append(r.status_code)
    assert codes == [200, 200, 429, 429]


def test_two_phones_on_one_address(cache):
    client = server(cache, rate_per_minute=2, rate_address_per_minute=5)
    assert [chat(client, "a") for _ in range(3)] == [200, 200, 429]
    assert [chat(client, "b") for _ in range(3)] == [200, 200, 429]
    # One question is left for the address: the refused ones used none of it.
    assert [chat(client, "c") for _ in range(2)] == [200, 429]


def test_everyone_together(cache):
    client = server(cache, rate_per_minute=1, rate_all_per_day=3)
    assert chat(client, "a", "41.0.0.1") == 200
    assert chat(client, "a", "41.0.0.1") == 429  # refused for the device: not counted for everyone
    assert [chat(client, f"b{n}", f"41.0.1.{n}") for n in range(3)] == [200, 200, 429]
    r = ask(client, QUESTION, device="z")
    assert r.status_code == 429 and r.json == {"error": "rate_limited"}
    assert search(client) == 200


def test_search_has_its_own_counts(cache):
    client = server(cache, rate_per_minute=1, rate_all_per_day=1, search_rate_per_minute=2,
                    search_rate_address_per_minute=3)
    assert [search(client, "a") for _ in range(3)] == [200, 200, 429]
    assert [search(client, "b") for _ in range(2)] == [200, 429]  # the address
    assert chat(client, "a") == 200
    assert search(client, "a", "41.0.0.2") == 429  # still the device


def article(client, device="d1", address="41.0.0.1", forged="", number=1):
    return client.get(f"/api/articles/{number}", headers=headers(device, address, forged),
                      environ_base={"REMOTE_ADDR": GOOGLE}).status_code


def test_articles_share_the_counts_of_the_searches(cache):
    client = server(cache, search_rate_per_minute=2, search_rate_address_per_minute=3)
    assert article(client, number=9999) == 404  # not counted
    assert [article(client, "a"), search(client, "a"), article(client, "a"), search(client, "a")] == [200, 200, 429, 429]
    assert [article(client, f"new{n}", forged=f"9.9.9.{n}") for n in range(2)] == [200, 429]  # the address
    assert client.get("/api/health").status_code == 200
    assert chat(client, "a") == 200


def test_bad_requests_are_not_counted(cache):
    client = server(cache, rate_all_per_day=1, search_rate_per_day=1)
    assert client.post("/api/chat", json={"messages": []}).status_code == 400
    assert client.post("/api/search", json={"query": ""}).status_code == 400
    assert chat(client) == 200 and search(client) == 200


def test_the_header_is_ignored_on_a_computer(cache):
    cfg = Config(fake_llm=True, fake_embed=True, cache_dir=cache, rate_address_per_minute=2)
    client = create_app(cfg).test_client()
    assert [chat(client, f"n{n}", address=f"41.0.0.{n}") for n in range(3)] == [200, 200, 429]


def test_addresses_are_never_logged(cache, caplog):
    client = server(cache, rate_address_per_minute=1)
    with caplog.at_level(logging.DEBUG):
        assert [chat(client, address="41.226.11.7") for _ in range(2)] == [200, 429]
    assert "41.226.11" not in caplog.text and GOOGLE not in caplog.text


# ---------- the address ----------


@pytest.mark.parametrize("header,from_end,expected", [
    ("1.1.1.1, 41.0.0.1", 1, "41.0.0.1"),
    ("1.1.1.1,41.0.0.1 ", 1, "41.0.0.1"),
    ("41.0.0.1, 35.0.0.1", 2, "41.0.0.1"),
    ("41.0.0.1", 0, GOOGLE),
    (None, 1, GOOGLE),
    ("", 1, GOOGLE),
    ("41.0.0.1", 2, GOOGLE),  # fewer entries than expected
    ("41.0.0.1, not-an-address", 1, GOOGLE),
    ("::ffff:41.0.0.1", 1, "41.0.0.1"),
    ("2001:db8:1:2:aaaa::1", 1, "2001:db8:1:2::/64"),
    ("2001:db8:1:2:bbbb::9", 1, "2001:db8:1:2::/64"),
    ("2001:db8:1:3::1", 1, "2001:db8:1:3::/64"),
])
def test_caller_address(header, from_end, expected):
    assert caller_address(GOOGLE, header, from_end) == expected


def test_caller_address_without_a_connection_address():
    assert caller_address(None, None) == "unknown"


# ---------- memory ----------


def test_invented_ids_do_not_fill_the_memory_or_reset_the_address():
    t = [0.0]
    devices = RateLimiter(5, 5, max_keys=100)
    addresses = RateLimiter(None, 1000, max_keys=100)
    limits = UsageLimits(devices, addresses, clock=lambda: t[0])
    accepted = 0
    for n in range(3000):
        t[0] += 1
        accepted += limits.allow(f"id {n}", "41.0.0.1")
    assert accepted == 1000
    assert len(devices) == 100 and len(addresses) == 1


def test_a_full_memory_forgets_the_caller_seen_longest_ago():
    t = [0.0]
    limiter = RateLimiter(None, 1, clock=lambda: t[0], max_keys=3)
    for key in "abc":
        t[0] += 1
        assert limiter.allow(key)
    assert not limiter.allow("a")  # refused, but seen: "b" is now the oldest
    assert limiter.allow("d")
    assert not limiter.allow("a")
    assert limiter.allow("b")


def test_old_entries_expire():
    t = [0.0]
    limiter = RateLimiter(10, 10, clock=lambda: t[0])
    for n in range(50):
        limiter.allow(f"k{n}")
    t[0] = DAY + 1
    limiter.allow("new")
    assert len(limiter) == 1


# ---------- settings ----------


def test_limits_from_the_environment(monkeypatch):
    for name in ("RATE_PER_MINUTE", "RATE_PER_DAY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("FAKE_LLM", "1")
    cfg = Config.from_env()
    assert (cfg.rate_per_minute, cfg.rate_per_day) == (10, 200)
    assert cfg.rate_address_per_day is cfg.rate_all_per_day is cfg.search_rate_per_day is None
    assert cfg.forwarded_for_from_end == 0
    monkeypatch.setenv("RATE_ALL_PER_DAY", "0")
    monkeypatch.setenv("RATE_PER_DAY", " 50 ")
    cfg = Config.from_env()
    assert (cfg.rate_all_per_day, cfg.rate_per_day) == (0, 50)
    monkeypatch.setenv("RATE_ALL_PER_DAY", "4OO")
    with pytest.raises(SystemExit, match="RATE_ALL_PER_DAY"):
        Config.from_env()


def test_zero_refuses_everything(cache):
    assert chat(server(cache, rate_all_per_day=0)) == 429
