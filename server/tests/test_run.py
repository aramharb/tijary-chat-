"""The real server process of run.py: it streams piece by piece, keeps the header of the
host, refuses huge requests and stops when asked."""
import http.client
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

SERVER = Path(__file__).resolve().parents[1]
REPO = SERVER.parent
# An AI that writes a word every 0.4 s, put in place of the fake one.
SLOW = """
import sys, time
sys.path.insert(0, {server!r})
import app.main as m
def slow(self, messages):
    for word in ("كلمة ", "ثم ", "أخرى ", "أخيرة."):
        yield word
        time.sleep(0.4)
m.FakeLlm.stream = slow
import run
run.main()
"""


@pytest.fixture
def running(tmp_path):
    # A copy, so that the real server/.env is never read.
    server = tmp_path / "server"
    shutil.copytree(SERVER / "app", server / "app", ignore=shutil.ignore_patterns("__pycache__", ".env*"))
    shutil.copy(SERVER / "run.py", server / "run.py")
    (tmp_path / "data").mkdir()
    shutil.copy(REPO / "data" / "laws.json", tmp_path / "data")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {k: v for k, v in os.environ.items() if k in {"PATH", "HOME", "LANG", "SYSTEMROOT", "LD_LIBRARY_PATH"}}
    env.update(FAKE_LLM="1", FAKE_EMBED="1", PYTHONUNBUFFERED="1", PORT=str(port),
               FORWARDED_FOR_FROM_END="1", RATE_ADDRESS_PER_MINUTE="2")
    p = subprocess.Popen([sys.executable, "-c", SLOW.format(server=str(server))], env=env, cwd=tmp_path,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for _ in range(300):
        assert p.poll() is None, p.communicate()[0]
        try:
            socket.create_connection(("127.0.0.1", port), 1).close()
            break
        except OSError:
            time.sleep(0.1)
    yield port, p
    if p.poll() is None:
        p.kill()
    p.communicate()


def post(port, body, address="41.226.11.7", device="d"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    c.request("POST", "/api/chat", body, {"Content-Type": "application/json", "X-Device-Id": device,
                                          "X-Forwarded-For": f"1.2.3.4, {address}"})
    return c.getresponse()


def test_the_real_server(running):
    port, p = running
    question = json.dumps({"messages": [{"role": "user", "content": "ما شروط تأسيس شركة؟"}]})
    r = post(port, question)
    assert r.status == 200 and r.getheader("Content-Type").startswith("text/event-stream")
    times = [time.monotonic() for line in iter(r.readline, b"") if b'"delta"' in line]
    assert len(times) == 4
    assert all(b - a > 0.2 for a, b in zip(times, times[1:]))  # each word when it was written
    assert post(port, question, device="other").status == 200
    assert post(port, question, device="third").status == 429  # one address, whatever the device
    assert post(port, question, address="41.226.11.8").status == 200
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    c.putrequest("POST", "/api/chat")
    c.putheader("Content-Length", str(2 * 1024 * 1024))
    c.endheaders()
    assert c.getresponse().status == 413  # refused before it is sent

    p.send_signal(signal.SIGTERM)
    out = p.communicate(timeout=10)[0]
    assert p.returncode == 0
    assert "41.226.11" not in out and "127.0.0.1" not in out and "شركة" not in out
