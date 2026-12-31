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
    asked = messages[-1]["content"]
    if "BREAKFIRST" in asked:
        raise RuntimeError("before the first word")
    for n, word in enumerate(fast(self, messages)):
        if n == 3 and "BREAKLATER" in asked:
            raise (l.LlmError if "KNOWN" in asked else RuntimeError)("in the middle")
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


ODD = {  # as they are written in JSON
    "half an emoji": r"\ud83d شركة", "the other half": r"\ude00 شركة", "halves the wrong way round": r"\ude00\ud83d شركة",
    "only halves": r"\ud83d\ud83d", "900 halves": r"\udfff" * 900 + "شركة", "zero characters": r"\u0000شركة\u0000",
    "a word cut by halves": r"شر\ud800كة", "not a character (FFFF)": r"\uffff\ufffe\ufdd0 شركة", "private use": r"\ue000\uf8ff شركة",
    "byte order mark": r"\ufeffشركة", "text turned round": r"\u202eشركة\u202c", "line separators": r"شركة\u2028\u2029\u0085",
    "only invisible": r"\u200b\u200c\u200d\u2060", "invisible tags": r"\udb40\udc41" * 200 + "شركة", "unassigned": r"\udb80\udc00\udbff\udffd شركة",
    "900 vowel signs on a letter": "ش" + r"\u064e" * 900, "signs of the search model": "<s></s><mask><pad><unk> شركة " * 20,
    "ligatures that grow 18 times": r"\ufdfa" * 990, "990 lengthening strokes": "ـ" * 990, "990 opening brackets": "(" * 990,
    "990 digits": "الفصل " + "9" * 990, "160 times the word article": "الفصل " * 160, "990 quotes": '\\"' * 990,
    "990 spaces in a word": "شركة" + " " * 990 + "كة", "Chinese, Hebrew, emoji": r"公司 חברה 👨\u200d👩\u200d👧",
}


def odd_text() -> None:
    """Text that no search model can read, or that could slow it down, in a search, a question and
    the conversation before it. The next callers must keep the full search."""
    def legal():
        status, got = raw(b"POST /api/search HTTP/1.1\r\nHost: x\r\nConnection: close\r\nContent-Type: application/json\r\n"
                          b"X-Device-Id: other\r\nX-Forwarded-For: 49.0.0.2\r\nContent-Length: %d\r\n\r\n" % len(EVERYDAY) + EVERYDAY)
        return status, [(a["id"], a["score"]) for a in json.loads(got.split(b"\r\n\r\n", 1)[1]).get("results", [])]
    before, model = legal(), ready()["embedder"]
    check(bool(before[1]) and "mpnet" in model, "the full search answers before", before)
    law = json.dumps(LAW)
    slowest = 0.0
    for name, odd in ODD.items():
        requests = {
            "search": ("/api/search", f'{{"query":"{odd}"}}'),
            "chat": ("/api/chat", f'{{"messages":[{{"role":"user","content":"{odd}"}}]}}'),
            "earlier question": ("/api/chat", f'{{"messages":[{{"role":"user","content":"{odd}"}},{{"role":"assistant","content":"x"}},'
                                              '{"role":"user","content":"وكم المبلغ؟"}]}'),
            "earlier answer": ("/api/chat", f'{{"messages":[{{"role":"user","content":{law}}},{{"role":"assistant","content":"{odd}"}},'
                                            '{"role":"user","content":"وكم المبلغ؟"}]}'),
        }
        codes, bad = [], ""
        for where, (path, body) in requests.items():
            start = time.monotonic()
            status, got = raw(b"POST %s HTTP/1.1\r\nHost: x\r\nConnection: close\r\nContent-Type: application/json\r\nX-Device-Id: a\r\n"
                              b"X-Forwarded-For: 49.0.0.1\r\nContent-Length: %d\r\n\r\n" % (path.encode(), len(body.encode())) + body.encode())
            slowest = max(slowest, time.monotonic() - start)
            codes.append(status)
            ended = b'"done"' in got or b'"results"' in got or status == 400
            if status not in (200, 400) or not ended or time.monotonic() - start > 3 or legal() != before or ready()["embedder"] != model:
                bad += f" {where}"
        check(not bad, f"{name}: clean reply, the others keep the full search", f"{codes}{bad}")
    note("slowest of these", f"{slowest:.2f} s")
    body = json.dumps({"query": "ab شركة"}).replace("ab", r"\ud83d").encode("utf-16")
    got = send("/api/search", body, [("X-Forwarded-For", "49.0.0.1")])
    check(got in (200, 400) and legal() == before, "half an emoji in a UTF-16 request", got)


class Open:
    """A question whose answer is still being written."""

    def __init__(self, address: str, device: str, question: str = LAW):
        body = body_of(question)
        self.s = socket.create_connection(("127.0.0.1", PORT), 60)
        self.s.sendall(f"POST /api/chat HTTP/1.1\r\nHost: x\r\nConnection: close\r\nContent-Type: application/json\r\nX-Device-Id: {device}\r\n"
                       f"X-Forwarded-For: {address}\r\nContent-Length: {len(body)}\r\n\r\n".encode() + body)

    def status(self) -> int:
        return int(self.s.recv(4096).split(b" ", 2)[1])

    def rest(self) -> bytes:
        got = b""
        while piece := self.s.recv(65536):
            got += piece
        return got

    def hang_up(self, hard: bool = False) -> None:
        if hard:  # a reset instead of a goodbye, like a phone that lost its network
            self.s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, b"\1\0\0\0\0\0\0\0")
        self.s.close()


def at_once() -> None:
    """At most 6 answers at once for one address, with an AI that writes for 12 s."""
    count = 0

    def open_many(address, n):
        nonlocal count
        count += n
        talks = [Open(address, f"o{count + k}") for k in range(n)]
        return talks, together([t.status for t in talks])

    def free(address, within=8.0) -> bool:
        """All 6 places can be taken again."""
        until = time.monotonic() + within
        while time.monotonic() < until:
            talks, codes = open_many(address, 6)
            [t.hang_up() for t in talks]
            if codes == [200] * 6:
                return True
            time.sleep(3)  # let these few go too
        return False

    talks, codes = open_many("50.0.0.1", 20)
    check(sorted(codes) == [200] * 6 + [429] * 14, "20 questions in the same instant: 6 answered, 14 refused", codes)
    got = [chat([("X-Device-Id", f"new{n}"), ("X-Forwarded-For", f"9.9.9.{n}, 50.0.0.1")], LAW) for n in range(3)]
    check(got == [429] * 3, "a new phone and a forged address get no seventh place", got)
    start = time.monotonic()
    ready()
    took = time.monotonic() - start
    check(took < 1, "one address at its limit does not block the server", f"/api/health in {took:.2f} s")
    others, codes = open_many("50.0.0.2", 6)
    check(codes == [200] * 6, "another address has its own 6", codes)
    start = time.monotonic()
    ready()
    note("/api/health with 12 answers being written", f"{time.monotonic() - start:.2f} s")
    ends = together([t.rest for t in talks + others])
    check(sum(b'"done"' in e for e in ends) == 12, "the 12 answers end normally", sum(b'"done"' in e for e in ends))
    check(free("50.0.0.1"), "the places come back when the answers end")
    for hard in (False, True):
        for _ in range(3):
            talks, codes = open_many("50.0.1.1", 6)
            time.sleep(0.7)
            [t.hang_up(hard) for t in talks]
            time.sleep(3)
        check(free("50.0.1.1"), f"the places come back after 18 callers {'lost the network' if hard else 'hung up'}", codes)
    for n in range(20):
        Open("50.0.2.1", f"gone{n}").hang_up(n % 2 == 0)  # before any reply
    time.sleep(3)
    check(free("50.0.2.1"), "the places come back after 20 callers who left before the reply")
    for n_word, word in enumerate(("BREAKFIRST", "BREAKLATER", "BREAKLATER KNOWN")):
        address = f"50.0.3.{n_word}"
        ends = [Open(address, f"e{n}", f"{LAW} {word}").rest() for n in range(8)]
        check(all(b"200 OK" in e and b'"type": "error"' in e for e in ends) and free(address), f"the places come back after 8 failed answers ({word})",
              sum(b'"type": "error"' in e for e in ends))
    bad = [send("/api/chat", b"[" * 200_000, [("X-Forwarded-For", "50.0.4.1")]) for _ in range(8)]
    bad += [chat([("X-Forwarded-For", "50.0.4.1")]) for _ in range(8)]  # off topic: no AI
    check(bad == [400] * 8 + [200] * 8 and free("50.0.4.1"), "8 broken and 8 off-topic questions keep no place", bad)


def counted_refusals() -> None:
    """RATE_ADDRESS_PER_DAY=10: questions refused for want of a place use up nothing."""
    codes = []
    talks = [Open("51.0.0.1", f"c{n}") for n in range(16)]
    codes = together([t.status for t in talks])
    [t.hang_up() for t in talks]
    time.sleep(4)
    more = [chat([("X-Device-Id", f"d{n}"), ("X-Forwarded-For", "51.0.0.1")]) for n in range(6)]
    check(codes.count(200) == 6 and more == [200] * 4 + [429] * 2, "questions refused for want of a place are not counted",
          f"{codes.count(200)} of 16, then {more}")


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
                # Accepted on 31 December 2026: reported, not failed (README, "Known limit").
                print(f"KNOWN first word within 3 s, 16 at once, {label}: {'yes' if firsts[-1] < 3 else 'no'}  [{firsts[-1]:.2f} s]", flush=True)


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


PARTS = {f.__name__: f for f in (limits, broken, slow_callers, odd_text, at_once, counted_refusals, load,
                                     many_phones, long_use, pieces)}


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


def hosted(image: str) -> None:
    s = Server(image, {})
    note("start, from docker run to the first answer", f"{s.start:.1f} s")
    s.attack("limits")
    s.stop()


def heavy(image: str) -> None:
    s = Server(image, NO_LIMITS)
    for part in ("load", "slow_callers"):
        s.attack(part)
        note(f"memory after {part} (programs, highest)", "%.0f, %.0f MiB" % s.memory())
    before = s.memory()[0]
    s.attack("many_phones")
    grown = s.memory()[0] - before
    check(grown < 30, "invented phones do not fill the memory", f"{grown:+.0f} MiB")
    s.attack("long_use")
    note("memory after 400 long questions", "%.0f, %.0f MiB" % s.memory())
    peak = s.memory()[1]
    check(0 < peak <= 1.8 * 1024, "at most 1.8 GiB of memory, files included", f"{peak:.0f} MiB")
    s.stop()


def one_part(part: str, settings: dict, command: list[str] = ()):
    def section(image: str) -> None:
        s = Server(image, settings, command)
        s.attack(part)
        note("memory (programs, highest)", "%.0f, %.0f MiB" % s.memory())
        s.stop()
    return section


SLOWLY = ["python", "-c", SLOW]
SECTIONS = {
    "Hosted limits": hosted,
    "Load, slow callers, invented phones, long use, limits lifted": heavy,
    "Broken requests": one_part("broken", NO_LIMITS),
    "Text that is not text": one_part("odd_text", NO_LIMITS),
    "An AI that writes slowly": one_part("pieces", NO_LIMITS, SLOWLY),
    "Places of one address": one_part("at_once", NO_LIMITS | {"RATE_ADDRESS_AT_ONCE": "6"}, SLOWLY),
    "Places and counts": one_part("counted_refusals", {"RATE_ADDRESS_PER_DAY": "10"}, SLOWLY),
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("image", nargs="?")
    parser.add_argument("--part", help=argparse.SUPPRESS)
    parser.add_argument("--only", default="", help="run only the sections whose title has this text")
    args = parser.parse_args()
    if args.part:
        ready() if args.part == "ready" else PARTS[args.part]()
        return
    if not args.image:
        parser.error("give the name of the image")

    for title, section in SECTIONS.items():
        if args.only in title:
            print(f"== {title}", flush=True)
            section(args.image)
    if failures:
        sys.exit(f"{len(failures)} check(s) failed:\n- " + "\n- ".join(failures))
    print("all passed")


if __name__ == "__main__":
    main()
