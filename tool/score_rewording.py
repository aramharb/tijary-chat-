"""Scores what the chat sends to the model without and with reworded questions
(server/app/rewording.py), through the chat's own code (main.ChatSearch).

    python tool/score_rewording.py --fetch                # asks the AI, slowly; needs its key
    python tool/score_rewording.py --embedder local       # scores with the saved rewordings
    python tool/score_rewording.py --embedder hash

--fetch asks one model of providers.REWORD_MODELS (--model, default the first) once for each
question, without the 2.5 s limit, and saves the answers and their times in
data/eval/cache/rewordings.json (ignored by git). Run it again to ask only for the missing
ones; delete the file after a change of the prompt. A question without a saved answer is
searched as the server does when the AI fails, and the report says how many were reworded.

For each set: the questions for which a right article is among those sent, and those refused.
For the off-topic sets: the questions let in. "held-out" is the "test" part of
questions.json. --questions FILE adds a set with articleIds.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

from app.config import EMBEDDING_MODEL, Config, load_env_file  # noqa: E402
from app.data import load_articles  # noqa: E402
from app.embedder import HashEmbedder, SentenceTransformerEmbedder  # noqa: E402
from app.llm import LlmError  # noqa: E402
from app.main import ChatSearch  # noqa: E402
from app.providers import reword_routes  # noqa: E402
from app.relevance import EvidenceFilter  # noqa: E402
from app.retrieval import Retriever  # noqa: E402
from app.rewording import RewordClient, Rewording  # noqa: E402

SETS = ("dev-register", "dev-everyday", "questions-new-laws", "questions-real", "expanded", "followups", "held-out")
OFF_TOPIC = ("dev-off-topic", "followups-off-topic")


def key(question, previous=""):
    return json.dumps([question, previous], ensure_ascii=False)


def read(name):
    if name == "held-out":
        return [{**x, "articleIds": [x["articleId"]]} for x in read("questions") if x["split"] == "test"]
    path = Path(name) if name.endswith(".json") else ROOT / "data" / "eval" / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def fetch(saved, path, items, per_minute, model):
    load_env_file(ROOT / "server" / ".env")
    routes = [r for r in reword_routes() if model in (None, r.model)]
    if not routes:
        raise SystemExit("no key for this model of REWORD_MODELS")
    client = RewordClient(routes[0], timeout_s=20)
    todo = [k for k in dict.fromkeys(key(x["question"], x.get("previous", "")) for x in items) if k not in saved]
    failed = 0
    for k in todo:
        started = time.monotonic()
        try:
            answer = client.ask(*json.loads(k))
        except LlmError as e:
            failed += 1
            print(f"{client.label}: {e}", flush=True)
            time.sleep(min(60, e.retry_after or 0))
        else:
            saved[k] = {**answer._asdict(), "s": round(time.monotonic() - started, 3)}
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(saved, ensure_ascii=False, indent=0), encoding="utf-8")
        time.sleep(max(0.0, 60 / per_minute - (time.monotonic() - started)))
    times = sorted(v["s"] for v in saved.values())
    if times:
        print(f"{len(saved)} saved, {failed} of {len(todo)} calls failed; median {times[len(times) // 2]:.2f} s, "
              f"slowest {times[-1]:.2f} s, over 2.5 s: {sum(t > 2.5 for t in times)}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--embedder", choices=["local", "hash"], default="local")
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--model", help="the model of REWORD_MODELS to ask")
    p.add_argument("--per-minute", type=float, default=10)
    p.add_argument("--saved", type=Path, default=ROOT / "data" / "eval" / "cache" / "rewordings.json")
    p.add_argument("--within", type=float, help="ignore the answers slower than this, in seconds")
    p.add_argument("--questions", action="append", default=[], help="one more set, with articleIds")
    p.add_argument("--off-topic", action="append", default=[], help="one more off-topic set")
    p.add_argument("--missed", action="store_true", help="list the questions whose article is not sent")
    args = p.parse_args()

    good = {Path(n).stem: read(n) for n in (*SETS, *args.questions)}
    off = {Path(n).stem: read(n) for n in (*OFF_TOPIC, *args.off_topic)}
    saved = json.loads(args.saved.read_text(encoding="utf-8")) if args.saved.is_file() else {}
    if args.fetch:
        fetch(saved, args.saved, [x for items in (*off.values(), *good.values()) for x in items], args.per_minute, args.model)
        return

    def reword(question, previous=""):
        a = saved.get(key(question, previous))
        if a is None or (args.within and a["s"] > args.within):
            return None
        return Rewording(a["in_scope"], a["question"], a["text"], a.get("law"))

    cfg = Config()
    articles = load_articles(cfg.laws_path)
    embedder = HashEmbedder() if args.embedder == "hash" else SentenceTransformerEmbedder(EMBEDDING_MODEL)
    retriever, evidence = Retriever(articles, embedder, cfg.cache_dir), EvidenceFilter(articles)
    chats = {"without": ChatSearch(retriever, evidence, cfg), "with": ChatSearch(retriever, evidence, cfg, reword)}
    for name, items in (*good.items(), *off.items()):
        line = []
        for label, chat in chats.items():
            found = [chat.find(x["question"], [{"role": "user", "content": x["previous"]}] if x.get("previous") else [])
                     for x in items]
            asked = sum(f.reworded for f in found)
            refused = [x["question"] for x, f in zip(items, found) if f.articles is None]
            if name in good:
                sent = [bool({a["id"] for a, _ in f.articles or []} & set(x["articleIds"])) for x, f in zip(items, found)]
                line.append(f"{label}: sent {sum(sent)}, refused {len(refused)}")
                if args.missed and label == "with":
                    print("\n".join(f"   missed: {x['question']}" for x, ok in zip(items, sent) if not ok))
            else:
                line.append(f"{label}: let in {len(items) - len(refused)}")
        print(f"{args.embedder} {name}, {len(items)} questions ({asked} searched reworded). " + "; ".join(line), flush=True)


if __name__ == "__main__":
    main()
