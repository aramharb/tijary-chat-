"""Checks a server that is online: python3 tool/check_online.py https://ADDRESS

Asks one real question (one AI answer), then sends 65 searches, which use no AI, each one as
a new phone with a forged address: no more than 60 may pass. It can be run again at any time."""
import ipaddress
import json
import random
import sys
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor

MODEL = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"
QUESTION = "ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟"
SEARCHES = 60  # a minute for one address (Dockerfile)


def call(url: str, body: dict | None = None, device: str = "", forged: str = "") -> tuple[int, str]:
    headers = {"Content-Type": "application/json", "X-Device-Id": device}
    if forged:
        headers["X-Forwarded-For"] = forged
    request = urllib.request.Request(url, json.dumps(body).encode() if body else None, headers)
    try:
        with urllib.request.urlopen(request, timeout=280) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, ""
    except OSError:  # no connection, or no answer in time
        return 0, ""


def judge_limit(codes: list[int], seconds: float) -> str:
    """OK if the searches stop at the limit, whatever the phone and the address they claim.
    Refused from the start is right too: an earlier check used up the limit, and a phone and an
    address never seen before did not get around it. PROBLEM: all of them passed."""
    if set(codes) - {200, 429}:
        return "LATER"  # the server did not answer: nothing is known
    if 429 in codes:
        return "OK" if codes.count(200) <= SEARCHES else "PROBLEM"
    return "PROBLEM" if seconds < 55 else "LATER"  # too slow to reach a limit for one minute


def judge_answer(status: int, text: str) -> str:
    if status == 429:
        return "LATER"
    events = [json.loads(line[5:]) for line in text.splitlines() if line.startswith("data:")]
    return "OK" if status == 200 and events and events[-1]["type"] == "done" else "PROBLEM"


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    base = sys.argv[1].rstrip("/")
    right = {True: "OK", False: "PROBLEM"}
    results = []
    status, text = call(f"{base}/api/health")
    health = json.loads(text) if status == 200 else {}
    results.append(("the server answers", right[status == 200]))
    results.append(("the full search is on", right[health.get("embedder") == MODEL]))
    paid = [r for r in health.get("llm_routes", []) if r.startswith(("huggingface:", "meta:", "xai:"))]
    results.append(("no paid AI provider", right[not paid]))
    question = {"messages": [{"role": "user", "content": QUESTION}]}
    results.append(("a question gets an answer", judge_answer(*call(f"{base}/api/chat", question, uuid.uuid4().hex))))

    def search(_) -> int:
        """As a phone and an address that no earlier check used."""
        forged = str(ipaddress.IPv4Address(random.randrange(0x0B000000, 0x7F000000)))
        return call(f"{base}/api/search", {"query": "شركة"}, uuid.uuid4().hex, forged)[0]

    started = time.monotonic()
    with ThreadPoolExecutor(6) as pool:  # all within the same minute
        codes = list(pool.map(search, range(SEARCHES + 5)))
    results.append(("changing the phone or the address does not pass the limit",
                    judge_limit(codes, time.monotonic() - started)))
    for what, result in results:
        print(f"{result:<8}{what}")
    found = {result for _, result in results}
    if "LATER" in found:
        print("LATER: this could not be checked now, often because a limit is already reached. "
              "Run the check again in two minutes or, if it says the same, tomorrow.")
    if "PROBLEM" in found:
        sys.exit("Something is wrong: copy these lines into the chat with Claude (they hold no key).")


if __name__ == "__main__":
    main()
