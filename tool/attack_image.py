"""Attacks the server image as an unfriendly caller would, with the Cloud Run size (1
processor, 2 GiB), no network and no key. It goes further than check_image.py: odd headers,
IPv6, broken requests, slow callers, thousands of invented phones, long use.

    docker build -t tijary-chat .
    python tool/attack_image.py tijary-chat

The caller runs in its own container, so it takes no processor time or memory from the server.
Prints a line for each check, then the measurements. Needs only Docker (Linux) and Python.
"""
import argparse
import glob
import http.client
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time

LAW = "ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟"
OFF = "كيف أطبخ الكسكسي؟"  # refused without AI and without a search
PORT = 8080
EVERYDAY = json.dumps({"query": "نحب نحل حانوت"}).encode()  # only the full search understands it
SIZE = ["--network", "none", "--read-only", "--tmpfs", "/tmp", "--memory", "2g", "--memory-swap", "2g", "--cpus", "1"]
NO_LIMITS = dict.fromkeys(("RATE_ADDRESS_AT_ONCE", "RATE_PER_MINUTE", "RATE_PER_DAY",
                           "RATE_ADDRESS_PER_MINUTE", "RATE_ADDRESS_PER_DAY",
                           "RATE_ALL_PER_DAY", "SEARCH_RATE_PER_MINUTE", "SEARCH_RATE_PER_DAY",
                           "SEARCH_RATE_ADDRESS_PER_MINUTE", "SEARCH_RATE_ADDRESS_PER_DAY"), "1000000")
# The fake AI, but a word every 0.5 s like a real one.
SLOW = """
import sys, time
sys.path.insert(0, "server")
import app.llm as l
fast = l.FakeLlm.stream
def slow(self, messages):
    for word in fast(self, messages):
        yield word
        time.sleep(0.5)
l.FakeLlm.stream = slow
import run
run.main()
"""

failures = []


def check(ok: bool, what: str, detail: object = "") -> None:
    print(("ok    " if ok else "FAIL  ") + what + (f"  [{detail}]" if detail != "" else ""), flush=True)
    if not ok:
        failures.append(what)


def note(what: str, value: object) -> None:
    print(f"      {what}: {value}", flush=True)


# ---------- the caller ----------


def body_of(question: str) -> bytes:
    return json.dumps({"messages": [{"role": "user", "content": question}]}).encode()


def raw(data: bytes, wait: float = 60) -> tuple[int, bytes]:
    """Sends bytes as they are and returns the status and everything received."""
    with socket.create_connection(("127.0.0.1", PORT), wait) as s:
        s.settimeout(wait)
        try:
            s.sendall(data)
        except OSError:
            pass  # refused before the end
        got = b""
        try:
            while piece := s.recv(65536):
                got += piece
        except OSError:
            pass
    found = re.match(rb"HTTP/1\.\d (\d+)", got)
    return (int(found[1]) if found else 0), got


def send(path: str, body: bytes, headers: list[tuple[str, str]], method: str = "POST", version: str = "1.1") -> int:
    lines = [f"{method} {path} HTTP/{version}", "Host: x", "Connection: close", "Content-Type: application/json",
             f"Content-Length: {len(body)}", *(f"{k}: {v}" for k, v in headers)]
    return raw("\r\n".join(lines).encode("latin-1") + b"\r\n\r\n" + body)[0]


def chat(headers, question=OFF) -> int:
    return send("/api/chat", body_of(question), headers)


def search(headers) -> int:
    return send("/api/search", json.dumps({"query": OFF}).encode(), headers)


def timed(question: str, device: str, address: str) -> tuple[int, float, list[float], str]:
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=290)
    start = time.monotonic()
    c.request("POST", "/api/chat", body_of(question),
              {"Content-Type": "application/json", "X-Device-Id": device, "X-Forwarded-For": address})
    r = c.getresponse()
    times, last = [], ""
    for line in iter(r.readline, b""):
        if line.startswith(b"data:"):
            last = json.loads(line[5:])["type"]
            if last == "delta":
                times.append(time.monotonic() - start)
    return r.status, times[0] if times else 999, times, last


def ready() -> dict:
    until = time.monotonic() + 240
    while time.monotonic() < until:
        try:
            c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30)
            c.request("GET", "/api/health")
            return json.loads(c.getresponse().read())
        except OSError:
            time.sleep(0.05)
    raise SystemExit("the server did not start")


def together(jobs: list) -> list:
    out = [None] * len(jobs)

    def one(n):
        out[n] = jobs[n]()

    threads = [threading.Thread(target=one, args=(n,)) for n in range(len(jobs))]
    [t.start() for t in threads]
    [t.join() for t in threads]
    return out


def refused_after(codes: list[int], allowed: int) -> bool:
    return codes == [200] * allowed + [429] * (len(codes) - allowed)


def limits() -> None:
    """The hosted limits, unchanged."""
    dev = lambda n: ("X-Device-Id", f"phone-{n}")  # noqa: E731
    xff = lambda a: ("X-Forwarded-For", a)  # noqa: E731
    codes = [chat([dev(1), xff("41.0.0.1")]) for _ in range(12)]
    check(refused_after(codes, 10), "chat: 10 a minute for one phone")
    codes = [chat([dev(2), xff("41.0.0.1")]) for _ in range(12)]
    check(refused_after(codes, 10), "chat: a second phone on that address has its own 10")
    codes = [chat([dev(100 + n), xff("41.0.0.1")]) for n in range(12)]
    check(refused_after(codes, 10), "chat: new phones stop at 30 for the address (the 4 refused were not counted)")
    tricks = {
        "forged entry before": [xff("9.9.9.9, 41.0.0.1")],
        "twenty forged entries": [xff(", ".join(f"9.9.9.{n}" for n in range(20)) + ", 41.0.0.1")],
        "repeated header, Google's last": [xff("9.9.9.9"), xff("8.8.8.8"), xff("41.0.0.1")],
        "other capital letters": [("x-forwarded-FOR", "9.9.9.9"), xff("41.0.0.1")],
        "underscores after": [xff("41.0.0.1"), ("X_Forwarded_For", "9.9.9.9")],
        "Forwarded and X-Real-IP": [xff("41.0.0.1"), ("Forwarded", "for=9.9.9.9"), ("X-Real-IP", "9.9.9.9")],
        "tabs and spaces": [xff("9.9.9.9,\t 41.0.0.1 \t")],
        "as IPv6": [xff("::ffff:41.0.0.1")],
        "as IPv6 in hexadecimal": [xff("::ffff:2900:1")],
        "very long header": [xff("9.9.9.9, " * 5000 + "41.0.0.1")],
        "no phone id": [xff("41.0.0.1")],
    }
    for n, (name, headers) in enumerate(tricks.items()):
        extra = [] if name == "no phone id" else [dev(200 + n)]
        got = chat(extra + headers)
        check(got == 429, f"chat: the address limit holds with {name}", got)
    ids = {"huge phone id": "x" * 100_000 + "1", "id with only its end new": "y" * 64 + "new", "two ids": "a, b",
           "id in Latin letters": "é" * 50, "id with quotes": "';--{}"}
    for name, value in ids.items():
        got = chat([("X-Device-Id", value), xff("41.0.0.1")])
        check(got in (429, 431, 400), f"chat: the address limit holds with {name}", got)
    codes = [chat([("X-Device-Id", "z" * 64 + str(n)), xff("41.0.0.9")]) for n in range(11)]
    check(refused_after(codes, 10), "chat: ids with the same first 64 letters are one phone")

    codes = [chat([dev(300 + n), xff(f"2001:db8:5:6:{n:x}::{n:x}")]) for n in range(32)]
    check(refused_after(codes, 30), "chat: 32 IPv6 addresses of one /64 are one address")
    check(chat([dev(999), xff("2001:db8:5:7::1")]) == 200, "chat: the next /64 is another address")
    codes = [search([dev(400 + n), xff(f"2001:db8:5:6:{n:x}::{n:x}")]) for n in range(62)]
    check(refused_after(codes, 60), "search: 60 a minute for one /64, although its chat limit is used up")
    codes = [search([dev(1), xff("41.0.0.1")]) for _ in range(22)]
    check(refused_after(codes, 20), "search: 20 a minute for a phone whose chat limit is used up")
    codes = [search([dev(500 + n), xff(f"9.9.9.{n}"), xff("41.0.0.1")]) for n in range(42)]
    check(refused_after(codes, 40), "search: new phones and forged headers stop at 60 for the address")
    got = send("/api/articles/1", b"", [dev(998), xff("41.0.0.1")], "GET")
    check(got == 429, "articles: counted with the searches", got)

    used = 10 + 10 + 10 + 10 + 30 + 1  # chats accepted above
    codes = [chat([dev(1000 + n), xff(f"42.0.{n // 200}.{n % 200}")]) for n in range(402 - used)]
    check(refused_after(codes, 400 - used), "chat: 400 a day for everyone, refused questions not counted",
          f"{used} + {codes.count(200)}")
    status, got = raw(b"POST /api/chat HTTP/1.1\r\nHost: x\r\nConnection: close\r\nContent-Type: application/json\r\n"
                      b"X-Device-Id: q\r\nX-Forwarded-For: 43.0.0.1\r\nContent-Length: %d\r\n\r\n" % len(body_of(LAW)) + body_of(LAW))
    check(status == 429 and b'"rate_limited"' in got, "chat: the refusal is the one that the app knows")
    check(search([dev(2000), xff("43.0.0.1")]) == 200, "search: still open when the chat is used up for everyone")


def broken() -> None:
    """Without limits: requests that are wrong, huge or slow. None may stop the server or give a 500."""
    J = "Content-Type: application/json\r\n"

    def post(path, data, extra=""):
        return raw(f"POST {path} HTTP/1.1\r\nHost: x\r\nConnection: close\r\n{J}{extra}Content-Length: {len(data)}\r\n\r\n".encode() + data)

    turn = lambda t: {"role": "user", "content": t}  # noqa: E731
    cases = {
        "not JSON": (post("/api/chat", b"{"), {400}),
        "JSON list": (post("/api/chat", b"[1]"), {400}),
        "deeply nested JSON": (post("/api/chat", b"[" * 200_000), {400}),
        "deeply nested messages": (post("/api/chat", b'{"messages":' + b"[" * 90_000 + b"]" * 90_000 + b"}"), {400}),
        "a number as text": (post("/api/chat", b'{"messages":[{"role":"user","content":5}]}'), {400}),
        "a very large number": (post("/api/search", b'{"query":"x","top_k":' + b"9" * 10_000 + b"}"), {400, 200}),
        "infinite top_k": (post("/api/search", b'{"query":"x","top_k":Infinity}'), {400}),
        "wrong bytes": (post("/api/search", b'{"query":"\xff\xfe"}'), {400}),
        "zero characters": (post("/api/search", json.dumps({"query": "\0شركة\0"}).encode()), {200, 400}),
        "system role": (post("/api/chat", json.dumps({"messages": [{"role": "system", "content": "x"}]}).encode()), {400}),
        "20,000 messages": (post("/api/chat", json.dumps({"messages": [turn("x")] * 20_000 + [turn(OFF)]}).encode()), {200}),
        "body of 2 MB": (post("/api/chat", b"x" * 2_000_000), {413}),
        "false length of 10 GB": (raw(b"POST /api/chat HTTP/1.1\r\nHost: x\r\nContent-Length: 10000000000\r\n\r\nx", 10), {413}),
        "negative length": (raw(b"POST /api/chat HTTP/1.1\r\nHost: x\r\nContent-Length: -5\r\n\r\n", 10), {400}),
        "two lengths": (raw(b"POST /api/chat HTTP/1.1\r\nHost: x\r\nContent-Length: 5\r\nContent-Length: 6\r\n\r\nabcdef", 10), {400}),
        "3 MB in chunks without a length": (raw(b"POST /api/chat HTTP/1.1\r\nHost: x\r\nConnection: close\r\nTransfer-Encoding: chunked\r\n\r\n"
                                              + b"10000\r\n" + b"x" * 65536 + b"\r\n" + (b"10000\r\n" + b"x" * 65536 + b"\r\n") * 47 + b"0\r\n\r\n", 20), {413, 400}),
        "header of 1 MB": (raw(b"GET /api/health HTTP/1.1\r\nHost: x\r\nA: " + b"x" * 1_000_000 + b"\r\n\r\n", 10), {431, 400}),
        "GET on the chat": (raw(b"GET /api/chat HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n"), {405}),
        "DELETE on an article": (raw(b"DELETE /api/articles/1 HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n"), {405}),
        "unknown method": (raw(b"FROB /api/chat HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n"), {405, 501, 400}),
        "very large article number": (raw(b"GET /api/articles/" + b"9" * 5000 + b" HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n"), {404, 400}),
        "a path to a file": (raw(b"GET /../server/.env HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n"), {404}),
        "not HTTP": (raw(b"\x16\x03\x01\x02\x00\x01\x00\r\n\r\n", 10), {400}),
    }
    for name, ((status, got), expected) in cases.items():
        check(status in expected, f"{name}: refused or answered cleanly", status)
        if b"Traceback" in got or b"/srv/" in got:
            check(False, f"{name}: the reply shows the inside of the server")
    check(ready()["status"] == "ok", "the server still answers")


def half_character() -> None:
    """Half of an emoji in a question ("\\ud83d"), which JSON allows and which no text can hold.
    The next callers must keep the full search. The hosted limits are on: one request is enough."""
    def legal():
        status, got = raw(b"POST /api/search HTTP/1.1\r\nHost: x\r\nConnection: close\r\nContent-Type: application/json\r\n"
                          b"X-Device-Id: other\r\nX-Forwarded-For: 49.0.0.2\r\nContent-Length: %d\r\n\r\n" % len(EVERYDAY) + EVERYDAY)
        return status, [a["id"] for a in json.loads(got.split(b"\r\n\r\n", 1)[1]).get("results", [])]
    before = legal()
    model = ready()["embedder"]
    for path, body in (("/api/search", b'{"query":"\\ud83d \xd8\xb4\xd8\xb1\xd9\x83\xd8\xa9"}'),
                       ("/api/chat", b'{"messages":[{"role":"user","content":"\\ud83d \xd8\xb4\xd8\xb1\xd9\x83\xd8\xa9"}]}')):
        got = send(path, body, [("X-Device-Id", "a"), ("X-Forwarded-For", "49.0.0.1")])
        check(got in (200, 400), f"half a character on {path}: refused or answered cleanly", got)
    after = legal()
    check(after == before, "half a character from one caller does not change the search of the others",
          f"before {before}, after {after}")
    check(ready()["embedder"] == model, "the full search is still on after half a character", ready()["embedder"])
    answer = timed(json.loads(EVERYDAY)["query"], "other", "49.0.0.3")
    note("a chat of another caller, just after", f"status {answer[0]}, ends with {answer[3]!r}, {len(answer[2])} pieces")


def slow_callers() -> None:
    held = []
    for n in range(32):  # twice the threads: the head or half the text of a question, then nothing
        s = socket.create_connection(("127.0.0.1", PORT), 10)
        s.sendall(b"POST /api/chat HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nContent-Length: 500\r\n\r\n{\"mess"
                  if n % 2 else b"POST /api/chat HTTP/1.1\r\nHost: x\r\n")
        held.append(s)
    status, first, _, last = timed(LAW, "slow", "44.0.0.1")
    check(status == 200 and last == "done" and first < 3, "32 callers that never finish their request do not block a question", f"{first:.2f} s")
    for _ in range(90):  # more than the 100 connections that waitress accepts
        s = socket.socket()
        s.settimeout(3)
        try:
            s.connect(("127.0.0.1", PORT))
        except OSError:
            continue
        held.append(s)
    start = time.monotonic()
    status = raw(b"GET /api/health HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n", 15)[0]
    note("/api/health with 122 connections that say nothing", f"status {status} after {time.monotonic() - start:.1f} s (0: no reply)")
    [s.close() for s in held]


def load() -> None:
    words = ["التصريح", "الشركاء", "المسير", "رأس المال", "الحصص", "السجل", "الاستثمار", "التاجر"]
    n = 0

    def ask(size):
        nonlocal n
        n += 1
        # Never the same text twice, so that no vector is kept from before.
        text = f"{LAW} ({n}) {words[n % 8]} " + " ".join(words[(n + k) % 8] for k in range(size))
        return lambda d=f"l{n}": timed(text[:1000], d, "45.0.0.1")

    alone = [ask(0)() for _ in range(10)]
    firsts = sorted(r[1] for r in alone)
    note("first word alone, 10 questions", f"median {firsts[5]:.2f} s, worst {firsts[-1]:.2f} s")
    check(firsts[-1] < 3, "first word within 3 s, one question at a time", f"{firsts[-1]:.2f} s")
    for size, label in ((0, "short questions"), (100, "questions of 700 letters")):
        for at_once in (2, 4, 8, 16):
            rows = [r for _ in range(3) for r in together([ask(size) for _ in range(at_once)])]
            firsts = sorted(r[1] for r in rows)
            done = sum(r[0] == 200 and r[3] == "done" for r in rows)
            note(f"first word, {at_once} at once, {label}",
                 f"median {firsts[len(firsts) // 2]:.2f} s, worst {firsts[-1]:.2f} s, {done}/{len(rows)} answered")
            if done != len(rows):
                check(False, f"{at_once} at once, {label}: all answered")
            if at_once == 16:
                check(firsts[-1] < 3, f"first word within 3 s, 16 at once, {label}", f"{firsts[-1]:.2f} s")


def many_phones() -> None:
    """20,000 invented phones, each on its own invented address (the worst case)."""
    def some(start):
        good = 0
        for n in range(start, 20_000, 8):
            good += 200 == send("/api/search", json.dumps({"query": OFF}).encode(),
                 [("X-Device-Id", f"{n:064d}"), ("X-Forwarded-For", f"46.{n >> 16}.{n >> 8 & 255}.{n & 255}")])
        return good
    counted = sum(together([lambda k=k: some(k) for k in range(8)]))
    check(counted == 20_000, "20,000 invented phones, each on its own address: all counted", counted)


def long_use() -> None:
    """400 different long questions, a whole day of the limit for everyone, 8 at a time."""
    def some(start):
        bad = 0
        for n in range(start, 400, 8):
            r = timed((f"{LAW} رقم {n} " * 20)[:1000], f"u{n}", "47.0.0.1")
            bad += r[3] != "done"
        return bad
    check(sum(together([lambda k=k: some(k) for k in range(8)])) == 0, "400 long questions, 8 at a time: all answered")


def pieces() -> None:
    """With an AI that writes a word every half second."""
    status, first, times, last = timed(LAW, "p", "48.0.0.1")
    gaps = [b - a for a, b in zip(times, times[1:])]
    check(status == 200 and last == "done" and len(gaps) > 5 and sum(g > 0.3 for g in gaps) > len(gaps) * 0.8,
          "each word arrives when it is written", f"{len(times)} pieces in {times[-1]:.1f} s")
    note("time from first word to last", f"{times[-1] - first:.1f} s")
    talk = [threading.Thread(target=timed, args=(f"{LAW} {n}", f"q{n}", "48.0.0.2")) for n in range(16)]
    [t.start() for t in talk]
    time.sleep(8)
    start = time.monotonic()
    ready()
    note("/api/health while 16 answers are being written", f"{time.monotonic() - start:.1f} s")
    [t.join() for t in talk]


PARTS = {f.__name__: f for f in (limits, broken, slow_callers, half_character, load, many_phones, long_use, pieces)}


# ---------- the server ----------


def docker(*args: str) -> str:
    r = subprocess.run(["docker", *args], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"docker {args[0]} failed:\n{r.stdout}{r.stderr}")
    return r.stdout.strip()


class Server:
    def __init__(self, image: str, env: dict, command: list[str] = ()):
        self.image, self.name = image, f"attack-{os.getpid()}-{time.monotonic_ns()}"
        started = time.monotonic()
        settings = [x for k, v in {"FAKE_LLM": "1", **env}.items() for x in ("-e", f"{k}={v}")]
        self.id = docker("run", "-d", "--name", self.name, *SIZE, *settings, image, *command)
        self.attack("ready", quiet=True)
        self.start = time.monotonic() - started

    def attack(self, part: str, quiet: bool = False) -> None:
        r = subprocess.run(["docker", "run", "--rm", "--network", f"container:{self.name}", "--entrypoint", "python", "-v",
                            f"{os.path.abspath(__file__)}:/attack.py:ro", self.image, "/attack.py", "--part", part],
                           capture_output=True, text=True)
        if not quiet:
            print(r.stdout, end="", flush=True)
            failures.extend(line[6:] for line in r.stdout.splitlines() if line.startswith("FAIL"))
        if r.returncode:
            print(r.stderr[-3000:], docker("inspect", "--format", "{{json .State}}", self.name), sep="\n")
            raise SystemExit(f"{part} did not finish")

    def memory(self) -> tuple[float, float]:
        """MiB: used by the programs now, and the highest ever, with the files kept at hand."""
        for folder in glob.glob(f"/sys/fs/cgroup/memory/**/{self.id}", recursive=True) + glob.glob(
                f"/sys/fs/cgroup/**/*{self.id}*", recursive=True):
            v1 = os.path.exists(f"{folder}/memory.max_usage_in_bytes")
            if v1 or os.path.exists(f"{folder}/memory.peak"):
                stat = dict(x.split() for x in open(f"{folder}/memory.stat"))
                top = open(f"{folder}/memory." + ("max_usage_in_bytes" if v1 else "peak")).read()
                return int(stat["total_rss" if v1 else "anon"]) / 2**20, int(top) / 2**20
        return -1, -1

    def stop(self) -> None:
        state = json.loads(docker("inspect", self.name))[0]["State"]
        logs = subprocess.run(["docker", "logs", self.name], capture_output=True, text=True)
        logs = logs.stdout + logs.stderr
        docker("rm", "-f", self.name)
        check(state["Running"] and not state["OOMKilled"], "the server never stopped")
        secret = re.findall(r"\b(?:4\d|9\.9|8\.8)\.\d+\.\d+(?:\.\d+)?\b|2001:db8|phone-\d|مسؤولية|الكسكسي", logs)
        check(not secret, "no address, phone id or question in the logs", secret[:3] or "")
        check("Traceback" not in logs, "no crash in the logs", f"{logs.count('Traceback')} crash(es), " + ", ".join(sorted(set(re.findall(r"^\w*Error\b", logs, re.M)))) if "Traceback" in logs else "")
        check(not re.search("ownload|not cached|fell back|not compared", logs), "no download, no index build, no switch to the weaker search in the logs",
              " | ".join(x[:160] for x in logs.splitlines() if re.search("ownload|not cached|fell back|not compared", x))[:500])
        self.logs = logs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("image", nargs="?")
    parser.add_argument("--part", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.part:
        ready() if args.part == "ready" else PARTS[args.part]()
        return
    if not args.image:
        parser.error("give the name of the image")

    print("== The hosted limits")
    s = Server(args.image, {})
    note("start, from docker run to the first answer", f"{s.start:.1f} s")
    s.attack("limits")
    s.stop()

    print("== Load, slow callers, invented phones, long use (limits lifted)")
    s = Server(args.image, NO_LIMITS)
    note("start", f"{s.start:.1f} s")
    note("memory after the start (programs, highest)", "%.0f, %.0f MiB" % s.memory())
    for part in ("load", "slow_callers"):
        s.attack(part)
        note(f"memory after {part}", "%.0f, %.0f MiB" % s.memory())
    before = s.memory()[0]
    s.attack("many_phones")
    grown = s.memory()[0] - before
    note("memory after 20,000 invented phones and addresses", "%.0f, %.0f MiB" % s.memory())
    check(grown < 30, "invented phones do not fill the memory", f"{grown:+.0f} MiB")
    before = s.memory()[0]
    s.attack("long_use")
    note("memory after 400 long questions", "%.0f, %.0f MiB" % s.memory())
    peak = s.memory()[1]
    check(0 < peak <= 1.8 * 1024, "at most 1.8 GiB of memory, files included", f"{peak:.0f} MiB")
    s.stop()

    print("== Broken requests")
    s = Server(args.image, NO_LIMITS)
    s.attack("broken")
    s.stop()

    print("== Half a character, with the hosted limits")
    s = Server(args.image, {})
    s.attack("half_character")
    s.stop()

    print("== An AI that writes slowly")
    s = Server(args.image, NO_LIMITS, ["python", "-c", SLOW])
    s.attack("pieces")
    s.stop()
    if failures:
        sys.exit(f"{len(failures)} check(s) failed:\n- " + "\n- ".join(failures))
    print("all passed")


if __name__ == "__main__":
    main()
