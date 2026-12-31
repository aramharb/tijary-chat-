"""Answers being written at the same time for one address: the place always comes back."""
import contextvars
import json
import socket
import threading
import time

import pytest
import waitress

from app import main, ratelimit
from app.config import Config
from app.llm import LlmError
from app.main import create_app
from app.ratelimit import AtOnce, Held

QUESTION = "ما شروط تأسيس شركة؟"
BODY = {"messages": [{"role": "user", "content": QUESTION}]}


class Writer:
    """An AI that writes until it is told to stop, or fails after its first word."""

    def __init__(self):
        self.error = None
        self.go_on = threading.Event()
        self.closed = threading.Event()

    def stream(self, messages):
        try:
            yield "كلمة أولى طويلة بما يكفي. "
            if self.error:
                raise self.error
            for _ in range(200):
                if self.go_on.wait(0.05):
                    return
                yield "كلمة "
        finally:
            self.closed.set()


@pytest.fixture
def places(monkeypatch):
    """The places of the server made next."""
    made = []

    class Watched(AtOnce):
        def __init__(self, limit):
            super().__init__(limit)
            made.append(self)

    monkeypatch.setattr(main, "AtOnce", Watched)
    return made


@pytest.fixture(scope="module")
def cache(tmp_path_factory):
    return tmp_path_factory.mktemp("cache")


def server(cache, llm, **settings):
    cfg = Config(fake_llm=True, fake_embed=True, cache_dir=cache, forwarded_for_from_end=1,
                 **{"rate_address_at_once": 2, "rate_per_minute": None, **settings})
    return create_app(cfg, llm=llm)


class Asked:
    """A response that is not read yet: the answer is still being written. Each one has its own
    context, as each one has its own thread in the real server."""

    def __init__(self, app, address, device, body):
        self._context = contextvars.copy_context()
        headers = {"X-Device-Id": device, "X-Forwarded-For": address}
        self._r = self._context.run(lambda: app.test_client().post("/api/chat", json=body, headers=headers))
        self.status_code = self._r.status_code

    def read(self) -> str:
        return self._context.run(self._r.get_data, as_text=True)

    def first_piece(self) -> None:
        self._context.run(next, iter(self._r.response))

    def close(self) -> None:
        self._context.run(self._r.close)


def ask(app, address="41.0.0.1", device="d", body=BODY) -> Asked:
    return Asked(app, address, device, body)


def test_a_third_answer_waits_and_is_not_counted(cache, places):
    llm = Writer()
    app = server(cache, llm, rate_all_per_day=4, rate_address_per_minute=3)
    first, second = ask(app, device="a"), ask(app, device="b")
    for n in range(5):
        r = ask(app, device=f"new{n}")
        assert r.status_code == 429 and json.loads(r.read()) == {"error": "rate_limited"}
    other = ask(app, address="41.0.0.2")
    assert other.status_code == 200
    llm.go_on.set()
    assert '"done"' in first.read()
    third = ask(app, device="c")
    assert third.status_code == 200  # the third of the address, the fourth of all
    assert ask(app, device="c").status_code == 429
    for r in (second, third, other):
        r.close()


def test_the_place_comes_back_each_time(cache, places):
    llm = Writer()
    app = server(cache, llm)
    [busy] = places
    for _ in range(5):  # more than the 2 places: a leak would show
        ask(app).close()  # closed before its first piece
        assert len(busy) == 0
    for _ in range(5):
        r = ask(app)
        r.first_piece()
        assert len(busy) == 1
        r.close()  # the caller leaves in the middle
        assert len(busy) == 0
    for error in (LlmError("server"), RuntimeError("bug")):
        llm.error = error
        for _ in range(3):
            assert '"error"' in ask(app).read()
            assert len(busy) == 0
    llm.error = None
    llm.go_on.set()
    for _ in range(5):
        assert '"done"' in ask(app).read()
        assert len(busy) == 0


def test_answers_without_ai_and_refusals_keep_no_place(cache, places, monkeypatch):
    app = server(cache, Writer(), rate_per_minute=3)
    [busy] = places
    off = {"messages": [{"role": "user", "content": "كيف أطبخ الكسكسي؟"}]}
    assert ask(app, body=off).status_code == 200 and len(busy) == 0
    find = main.ChatSearch.find

    def broken(error):
        def f(*args):
            raise error
        return f

    monkeypatch.setattr(main.ChatSearch, "find", broken(RuntimeError()))
    assert ask(app).status_code == 503 and len(busy) == 0
    monkeypatch.setattr(main.ChatSearch, "find", broken(KeyError("bug")))
    assert ask(app).status_code == 500 and len(busy) == 0
    monkeypatch.setattr(main.ChatSearch, "find", find)
    assert ask(app).status_code == 429 and len(busy) == 0  # the limit of the device


def test_no_limit_on_a_computer(cache, places):
    app = server(cache, Writer(), rate_address_at_once=None)
    answers = [ask(app) for _ in range(8)]
    assert [r.status_code for r in answers] == [200] * 8
    for r in answers:
        r.close()


def test_a_caller_who_hangs_up_gives_the_place_back(cache, places):
    """With the real web server, over a real connection."""
    llm = Writer()
    s = waitress.create_server(server(cache, llm), host="127.0.0.1", port=0, clear_untrusted_proxy_headers=False)
    threading.Thread(target=s.run, daemon=True).start()
    body = json.dumps(BODY).encode()
    request = (b"POST /api/chat HTTP/1.1\r\nHost: x\r\nX-Forwarded-For: 41.0.0.1\r\nContent-Type: application/json\r\n"
               b"Content-Length: %d\r\n\r\n" % len(body)) + body
    try:
        for _ in range(3):
            llm.closed.clear()
            with socket.create_connection(("127.0.0.1", s.effective_port), 20) as c:
                c.sendall(request)
                assert b" 200 " in c.recv(1000)
                assert len(places[0]) == 1
            assert llm.closed.wait(8)
            until = time.monotonic() + 5
            while len(places[0]) and time.monotonic() < until:
                time.sleep(0.02)
            assert len(places[0]) == 0
    finally:
        s.close()


def test_one_place_is_given_back_once():
    places = AtOnce(2)
    one, two = places.take("a"), places.take("a")
    assert places.take("a") is None
    one()
    one()
    assert len(places) == 1
    two()
    assert len(places) == 0 and not places._busy


def test_the_place_comes_back_even_if_closing_fails():
    class Bad:
        def __iter__(self):
            return self

        def close(self):
            raise ValueError

    places = ratelimit.AtOnce(1)
    held = Held(Bad(), places.take("a"))
    with pytest.raises(ValueError):
        held.close()
    assert len(places) == 0
