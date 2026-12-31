"""Runs the server image as Cloud Run would (1 processor, 2 GiB) with no network and no
key, and checks that it answers, keeps its limits and holds no secret.

    docker build -t tijary-chat .
    python tool/check_image.py tijary-chat
    python tool/check_image.py tijary-chat --planted TEXT   # TEXT must be nowhere in the image

Prints the image size, the start time and the peak memory. Needs only Docker and Python.
"""
import argparse
import gzip
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import time

MODEL = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"
MAX_MEMORY_MIB = 1.8 * 1024
AT_ONCE = 16  # THREADS in server/run.py
ALL_PER_DAY = 110  # instead of 400, to reach it quickly
HOSTED = {
    "EMBED_PROVIDERS": "local,hash", "PRELOAD_LOCAL": "1", "RATE_PER_MINUTE": "10", "RATE_PER_DAY": "50",
    "RATE_ADDRESS_PER_MINUTE": "30", "RATE_ADDRESS_PER_DAY": "200", "RATE_ALL_PER_DAY": "400", "RATE_ADDRESS_AT_ONCE": "6",
    "LLM_PROVIDERS": "openrouter,groq,cerebras,gemini,mistral", "FORWARDED_FOR_FROM_END": "1",
}

# Runs inside the container from its first second: the highest memory seen. Files read from
# the image also count for the kernel, but it takes that part back when memory is short.
WATCH = r"""
import json, os, time
v2 = os.path.exists("/sys/fs/cgroup/memory.current")
base = "/sys/fs/cgroup/" + ("" if v2 else "memory/")
top = {"needed": 0, "programs": 0}
while not os.path.exists("/tmp/stop"):
    stat = dict(line.split() for line in open(base + "memory.stat"))
    used = int(open(base + ("memory.current" if v2 else "memory.usage_in_bytes")).read())
    top["needed"] = max(top["needed"], used - int(stat["inactive_file" if v2 else "total_inactive_file"]))
    top["programs"] = max(top["programs"], int(stat["anon" if v2 else "total_rss"]))
    time.sleep(0.05)
try:
    top["with_files"] = int(open(base + ("memory.peak" if v2 else "memory.max_usage_in_bytes")).read())
except OSError:
    pass
print(json.dumps(top))
"""

# Runs inside the container, which has no network: asks the server questions.
ASK = r"""
import http.client, json, threading, time
QUESTIONS = ["ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟", "كيف أسجل شركتي في السجل الوطني للمؤسسات؟",
    "ما هو نظام المبادر الذاتي؟", "ما هي مزايا قانون المؤسسات الناشئة؟", "ركبت في الكار وتجرحت في الطريق، شكون يعوضني؟",
    "ما هي التزامات التاجر؟", "ما هو الحد الأدنى لرأس مال شركة خفية الاسم؟", "ما هي حوافز الاستثمار؟"]
def call(method, path, body=None, device="d", address="41.0.0.1", forged="9.9.9.9"):
    c = http.client.HTTPConnection("127.0.0.1", 8080, timeout=120)
    start = time.monotonic()
    c.request(method, path, json.dumps(body) if body else None,
              {"Content-Type": "application/json", "X-Device-Id": device, "X-Forwarded-For": f"{forged}, {address}"})
    r = c.getresponse()
    first, events = None, []
    for line in iter(r.readline, b""):
        if line.startswith(b"data:"):
            events.append(json.loads(line[5:]))
            first = first or time.monotonic() - start
    return r.status, events, first
def chat(question, **who):
    history = [{"role": "user", "content": QUESTIONS[0]}, {"role": "assistant", "content": "جواب"}]
    return call("POST", "/api/chat", {"messages": [*history, {"role": "user", "content": question}]}, **who)
out = {}
deadline = time.monotonic() + 240
while True:
    try:
        c = http.client.HTTPConnection("127.0.0.1", 8080, timeout=30)
        c.request("GET", "/api/health")
        out["health"] = json.loads(c.getresponse().read())
        break
    except OSError:
        if time.monotonic() > deadline:
            raise SystemExit("the server did not start")
        time.sleep(0.05)
out["ready_at"] = time.time()
status, events, first = chat(QUESTIONS[0])
out["chat"] = {"status": status, "last": events[-1]["type"], "pieces": sum(e["type"] == "delta" for e in events),
               "sources": sum(len(e["sources"]) for e in events if e["type"] == "sources"), "first_word_s": first}
few = []
threads = [threading.Thread(target=lambda n=n: few.append(chat(QUESTIONS[n], device=f"few{n}", address=f"41.1.1.{n}")[2])) for n in range(4)]
[t.start() for t in threads]; [t.join() for t in threads]
out["four_first_word_s"] = max(few)
# Many at once, each one from another place and with a text not asked before.
at_once, results = AT_ONCE, []
def one(n):
    results.append(chat(f"{QUESTIONS[n % 8]} ({n}) " + QUESTIONS[(n + 1) % 8] * (n % 5), device=f"load{n}", address=f"41.1.0.{n}"))
started = time.monotonic()
for wave in range(3):
    threads = [threading.Thread(target=one, args=(wave * at_once + n,)) for n in range(at_once)]
    [t.start() for t in threads]; [t.join() for t in threads]
out["load"] = {"chats": len(results), "done": sum(s == 200 and e[-1]["type"] == "done" for s, e, _ in results),
               "slowest_first_word_s": max(f or 999 for _, _, f in results), "seconds": time.monotonic() - started}
off = "كيف أطبخ الكسكسي؟"  # refused without a search, so quick
out["address"] = [call("POST", "/api/chat", {"messages": [{"role": "user", "content": off}]}, device=f"new{n}",
                       address="41.2.0.1", forged=f"8.8.{n}.8")[0] for n in range(32)]
out["search"] = [call("POST", "/api/search", {"query": off}, device=f"new{n}", address="41.2.0.1", forged=f"8.8.{n}.8")[0]
                 for n in range(62)]
out["everyone"] = [call("POST", "/api/chat", {"messages": [{"role": "user", "content": off}]}, device=f"all{n}",
                        address=f"41.3.0.{n}")[0] for n in range(ALL_PER_DAY)].count(200)
c = http.client.HTTPConnection("127.0.0.1", 8080, timeout=30)
c.request("GET", "/api/health")
out["model"] = json.loads(c.getresponse().read())["embedder"]
open("/tmp/stop", "w").close()
print(json.dumps(out))
"""


def docker(*args: str, text: str | None = None) -> str:
    r = subprocess.run(["docker", *args], input=text, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"docker {args[0]} failed:\n{r.stdout}{r.stderr}")
    return r.stdout.strip()


def check(ok: bool, what: str, failures: list[str]) -> None:
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        failures.append(what)


def look_in_layers(image: str, planted: str | None) -> tuple[list[str], int]:
    """The files that should not be in the image, layer by layer, and its compressed size."""
    found, size = [], 0
    with tempfile.TemporaryDirectory() as folder:
        saved = os.path.join(folder, "image.tar")
        docker("save", image, "-o", saved)
        with tarfile.open(saved) as image_tar:
            for blob in image_tar:
                if not blob.isfile():
                    continue
                packed = image_tar.extractfile(blob).read(2) == b"\x1f\x8b"
                f = image_tar.extractfile(blob)
                try:
                    layer = tarfile.open(fileobj=f, mode="r|*")
                except tarfile.ReadError:  # the settings and the history of the image
                    f = image_tar.extractfile(blob)
                    if planted and planted.encode() in f.read():
                        found.append(f"{blob.name}: planted text")
                    continue
                size += blob.size if packed else _gzip_size(image_tar.extractfile(blob))
                for entry in layer:
                    name = entry.name.rsplit("/", 1)[-1]
                    if name == ".env" or name.startswith(".env.") or (planted and planted in entry.name):
                        found.append(entry.name)
                    if planted and entry.isfile() and _contains(layer.extractfile(entry), planted.encode()):
                        found.append(f"{entry.name}: planted text")
    return found, size


def _gzip_size(f) -> int:
    class Count:
        n = 0

        def write(self, data):
            self.n += len(data)
            return len(data)

        def flush(self):
            pass

    count = Count()
    with gzip.GzipFile(fileobj=count, mode="wb", compresslevel=1) as out:
        while data := f.read(1 << 22):
            out.write(data)
    return count.n


def _contains(f, text: bytes) -> bool:
    tail = b""
    while data := f.read(1 << 22):
        if text in tail + data:
            return True
        tail = data[-len(text):]
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("image")
    parser.add_argument("--planted", help="an invented key put in server/.env before the build")
    args = parser.parse_args()
    failures: list[str] = []

    config = json.loads(docker("image", "inspect", args.image))[0]
    env = dict(e.split("=", 1) for e in config["Config"]["Env"])
    check(all(env.get(k) == v for k, v in HOSTED.items()), "the image has the hosted settings", failures)
    check(not [k for k in env if k.endswith("_API_KEY") or k == "HF_TOKEN"], "no key among its settings", failures)
    check(config["Config"].get("User") not in (None, "", "root", "0"), "it does not run as root", failures)

    name = f"check-image-{os.getpid()}"
    started = time.time()
    try:
        docker("run", "-d", "--name", name, "--network", "none", "--read-only", "--tmpfs", "/tmp",
               "--memory", "2g", "--memory-swap", "2g", "--cpus", "1",
               "-e", "FAKE_LLM=1", "-e", f"RATE_ALL_PER_DAY={ALL_PER_DAY}", args.image)
        watch = subprocess.Popen(["docker", "exec", "-i", name, "python", "-c", WATCH], stdout=subprocess.PIPE, text=True)
        script = ASK.replace("AT_ONCE", str(AT_ONCE)).replace("ALL_PER_DAY", str(ALL_PER_DAY))
        asked = subprocess.run(["docker", "exec", "-i", name, "python", "-"], input=script, capture_output=True, text=True)
        state = json.loads(docker("inspect", name))[0]["State"]
        logs = subprocess.run(["docker", "logs", name], capture_output=True, text=True)
        logs = logs.stdout + logs.stderr
        if asked.returncode:
            print(logs[-3000:], asked.stdout, asked.stderr, json.dumps(state), sep="\n")
            raise SystemExit("the server did not answer")
        out, memory = json.loads(asked.stdout), json.loads(watch.communicate(timeout=30)[0])
        asked_to_stop = time.time()
        docker("stop", name)
        stopped_in = time.time() - asked_to_stop
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)

    print(json.dumps(out, ensure_ascii=False))
    chat, load = out["chat"], out["load"]
    check(out["health"]["embedder"] == MODEL and out["model"] == MODEL, "the local model answers the searches", failures)
    check(chat["status"] == 200 and chat["last"] == "done" and chat["pieces"] > 3 and chat["sources"] > 0,
          "a chat streams to its end, with sources", failures)
    check(chat["first_word_s"] < 3, "first word within 3 s", failures)
    check(load["done"] == load["chats"], f"{AT_ONCE} chats at once, 3 times: all answered", failures)
    check(out["address"] == [200] * 30 + [429] * 2, "30 chats a minute for one address, whatever the device or a forged header",
          failures)
    check(out["search"] == [200] * 60 + [429] * 2, "60 searches a minute for one address, counted apart", failures)
    check(out["everyone"] == ALL_PER_DAY - 1 - 4 - load["chats"] - 30, "the limit for everyone together", failures)
    check(not state["OOMKilled"] and state["Running"], "never stopped for lack of memory", failures)
    needed = memory["needed"] / 2**20
    check(needed <= MAX_MEMORY_MIB, "at most 1.8 GiB of memory", failures)
    check(stopped_in < 8, "it stops when asked", failures)
    check("not cached" not in logs and "WARNING" not in logs and not re.search(r"\b(41\.\d|8\.8|9\.9)\.\d", logs),
          "nothing was built, no warning, no address in the logs", failures)

    found, packed = look_in_layers(args.image, args.planted)
    check(not found, f"no .env file{' and no planted text' if args.planted else ''} in any layer {found[:5]}", failures)

    lines = [
        f"image: {config['Size'] / 2**30:.2f} GiB by Docker's count, {packed / 2**30:.2f} GiB compressed",
        f"start, from docker run to the first answer: {out['ready_at'] - started:.1f} s",
        f"first word: {chat['first_word_s']:.2f} s alone, {out['four_first_word_s']:.2f} s at worst with 4 at once, {load['slowest_first_word_s']:.2f} s at worst with {AT_ONCE} at once",
        f"peak memory: {needed:.0f} MiB needed ({memory['programs'] / 2**20:.0f} MiB of programs)"
        + (f", {memory['with_files'] / 2**20:.0f} MiB with the files the system keeps at hand" if "with_files" in memory else ""),
    ]
    print("\n".join(lines))
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as f:
            f.write("### Server image (1 processor, 2 GiB, no network)\n" + "".join(f"- {line}\n" for line in lines))
    if failures:
        sys.exit(f"{len(failures)} check(s) failed")


if __name__ == "__main__":
    main()
