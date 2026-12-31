"""The real server process behind a host that adds the caller's address, attacked over raw
sockets: odd headers, IPv6, broken requests. Fake AI and fake search: no key, no model.

tool/attack_image.py does the same and more on the real image, with the real search."""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

SERVER = Path(__file__).resolve().parents[2]
QUESTION = "ما شروط تأسيس شركة؟"


@pytest.fixture
def start(tmp_path):
    """Starts copies of the server, so that the real server/.env is never read."""
    shutil.copytree(SERVER / "app", tmp_path / "server" / "app", ignore=shutil.ignore_patterns("__pycache__", ".env*"))
    shutil.copy(SERVER / "run.py", tmp_path / "server")
    (tmp_path / "data").mkdir()
    shutil.copy(SERVER.parent / "data" / "laws.json", tmp_path / "data")
    running = []

    def run(**settings):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        env = {k: v for k, v in os.environ.items() if k in {"PATH", "HOME", "LANG", "SYSTEMROOT", "LD_LIBRARY_PATH"}}
        env.update(FAKE_LLM="1", FAKE_EMBED="1", PORT=str(port), FORWARDED_FOR_FROM_END="1", **settings)
        p = subprocess.Popen([sys.executable, "server/run.py"], env=env, cwd=tmp_path,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        running.append(p)
        for _ in range(600):
            assert p.poll() is None, "the server stopped"
            try:
                socket.create_connection(("127.0.0.1", port), 1).close()
                return port
            except OSError:
                time.sleep(0.1)
        raise AssertionError("the server did not start")

    yield run
    for p in running:
        p.kill()
        p.wait()


def send(port, path, body, *headers):
    """Status and text of a request with exactly these header lines."""
    lines = [f"POST {path} HTTP/1.1", "Host: x", "Connection: close", "Content-Type: application/json",
             f"Content-Length: {len(body)}", *headers]
    with socket.create_connection(("127.0.0.1", port), 30) as s:
        s.sendall("\r\n".join(lines).encode() + b"\r\n\r\n" + body)
        got = b""
        while piece := s.recv(65536):
            got += piece
    return int(re.match(rb"HTTP/1\.\d (\d+)", got)[1]), got.decode()


def chat(port, *headers, question=QUESTION):
    return send(port, "/api/chat", json.dumps({"messages": [{"role": "user", "content": question}]}).encode(), *headers)[0]


def test_no_header_trick_passes_the_address_limit(start):
    port = start(RATE_ADDRESS_PER_MINUTE="2", RATE_PER_MINUTE="100")
    own = "X-Forwarded-For: 41.0.0.1"
    assert [chat(port, f"X-Device-Id: p{n}", own) for n in range(3)] == [200, 200, 429]
    tricks = [
        ["X-Forwarded-For: 9.9.9.9, 41.0.0.1"],
        ["X-Forwarded-For: 9.9.9.9", "X-Forwarded-For: 8.8.8.8", own],
        ["x-forwarded-FOR: 9.9.9.9", own],
        [own, "X_Forwarded_For: 9.9.9.9"],
        [own, "Forwarded: for=9.9.9.9", "X-Real-IP: 9.9.9.9"],
        ["X-Forwarded-For: 9.9.9.9,\t 41.0.0.1 \t"],
        ["X-Forwarded-For: ::ffff:2900:1"],
        ["X-Device-Id: " + "x" * 100_000, own],
        ["X-Device-Id: one", "X-Device-Id: two", own],
    ]
    for n, trick in enumerate(tricks):
        assert chat(port, *([] if "Device" in trick[0] else [f"X-Device-Id: t{n}"]), *trick) == 429, trick
    assert chat(port, "X-Device-Id: t", "X-Forwarded-For: 41.0.0.2") == 200


def test_ipv6_addresses_of_one_home_are_one_caller(start):
    port = start(RATE_ADDRESS_PER_MINUTE="2")
    codes = [chat(port, f"X-Device-Id: p{n}", f"X-Forwarded-For: 2001:db8:1:2:{n}::{n}") for n in range(3)]
    assert codes == [200, 200, 429]
    assert chat(port, "X-Device-Id: p", "X-Forwarded-For: 2001:db8:1:3::1") == 200


HALF = r'"\ud83d ' + QUESTION + '"'  # half an emoji: JSON allows it, no text can hold it


@pytest.mark.parametrize("path,body", [
    ("/api/search", f'{{"query":{HALF}}}'),
    ("/api/chat", f'{{"messages":[{{"role":"user","content":{HALF}}}]}}'),
    ("/api/chat", f'{{"messages":[{{"role":"user","content":{HALF}}},{{"role":"assistant","content":"x"}},'
                  '{"role":"user","content":"وكم المبلغ؟"}]}'),
], ids=["search", "chat", "earlier-question"])
def test_half_a_character_does_not_break_the_search(start, path, body):
    """BUG-1 of docs/test-reports/2026-12-31-hosting: with the real model, one such request
    turns the search off for everyone for two minutes."""
    assert send(start(), path, body.encode())[0] in (200, 400)


@pytest.mark.parametrize("body", [b"[" * 200_000, b'{"messages":' + b"[" * 90_000 + b"]" * 90_000 + b"}"],
                         ids=["never-closed", "messages"])
def test_deeply_nested_text_is_refused(start, body):
    """BUG-4 of the same report."""
    assert send(start(), "/api/chat", body)[0] == 400
