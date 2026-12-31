"""Checks a server that is online: python3 tool/check_online.py https://ADDRESS

Asks one real question (one AI answer), then sends 65 searches, which use no AI, each one as
a new phone with a forged address: the last 5 must be refused."""
import json
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

MODEL = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"
QUESTION = "ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟"
SEARCHES = 60  # a minute for one address (Dockerfile)


def call(url: str, body: dict | None = None, device: str = "check", forged: str = "") -> tuple[int, str]:
    headers = {"Content-Type": "application/json", "X-Device-Id": device}
    if forged:
        headers["X-Forwarded-For"] = forged
    request = urllib.request.Request(url, json.dumps(body).encode() if body else None, headers)
    try:
        with urllib.request.urlopen(request, timeout=280) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, ""


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    base = sys.argv[1].rstrip("/")
    results = []
    status, text = call(f"{base}/api/health")
    health = json.loads(text) if status == 200 else {}
    results.append(("the server answers", status == 200))
    results.append(("the full search is on", health.get("embedder") == MODEL))
    routes = health.get("llm_routes", [])
    results.append(("no paid AI provider", not any(r.startswith(("huggingface:", "meta:", "xai:")) for r in routes)))
    status, text = call(f"{base}/api/chat", {"messages": [{"role": "user", "content": QUESTION}]})
    events = [json.loads(line[5:]) for line in text.splitlines() if line.startswith("data:")]
    results.append(("a question gets an answer", bool(events) and events[-1]["type"] == "done"))
    with ThreadPoolExecutor(6) as pool:  # all within the same minute
        codes = list(pool.map(
            lambda n: call(f"{base}/api/search", {"query": "شركة"}, f"check-{n}", f"203.0.113.{n}")[0],
            range(SEARCHES + 5)))
    results.append(("changing the phone or the address does not pass the limit",
                    codes.count(200) == SEARCHES and codes.count(429) == 5))
    for what, ok in results:
        print(("OK      " if ok else "PROBLEM ") + what)
    if not all(ok for _, ok in results):
        sys.exit("Something is wrong: copy these lines into the chat with Claude (they hold no key).")


if __name__ == "__main__":
    main()
