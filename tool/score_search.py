"""Scores what the chat sends to the model, with the server's own ranking.

Question sets: the held-out "test" questions of data/eval/questions.json, the
everyday-wording questions of questions-real.json, expanded.json, the questions about
the laws added later (questions-new-laws.json, reported apart), everyday questions about
the added laws (dev-everyday.json, on which the limits of examples.py were chosen), and
the follow-up pairs of followups.json. Counts of questions, any labelled article is a hit:

  top-1, top-3, top-5  the right article is in the first 1, 3, 5
  sent                 it is among the articles the chat sends: the 5 best and their
                       neighbours, after the server's scope and evidence filters
                       (relevance.py); a refused question sends nothing

Each set is scored without and with neighbours, and with whole and split texts.
Follow-ups compare main.retrieval_question alone with the chat's full rule, both
decided by main.chat_search. followups-off-topic.json counts the off-topic questions
asked after a business question that the chat refuses, dev-off-topic.json those asked
alone. --questions FILE scores one more set, such as a tester's.

    python tool/score_search.py                    # local model
    python tool/score_search.py --embedder hash    # offline
    python tool/score_search.py --embedder gemini --fetch   # needs GEMINI_API_KEY

--fetch sends the texts Gemini has not embedded yet, slowly enough for the free
tier, and saves them after each batch in data/eval/cache/ (ignored by git). It
stops when the limit is reached; run it again later to continue. Without
--fetch, --embedder gemini uses only the saved vectors.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tune_weights import FIELDS, ROOT, field_parts, make_embedder  # noqa: E402

from app.config import load_env_file  # noqa: E402
from app.embedder import EmbedError, RemoteEmbedder, TextBudget  # noqa: E402
from app.main import chat_search, retrieval_question, scope_check  # noqa: E402
from app.providers import embed_route  # noqa: E402
from app.relevance import EvidenceFilter  # noqa: E402
from app.retrieval import INDEX_BATCH, Retriever, add_neighbours, follow_up_text, merge_follow_up  # noqa: E402

TOP = 5
# The owner's question that returned articles 28 to 30, in a few wordings.
ARTICLE_19 = (
    "ما هي الامتيازات التي يمنحها قانون الاستثمار؟",
    "ما هي امتيازات قانون الاستثمار؟",
    "ما هي الحوافز في قانون الاستثمار؟",
)


def measure(server, evidence, questions, scores, gold, neighbours, refused=None):
    """gold: for each question, the ids of the articles that answer it.
    refused: for each question, True if the chat refuses it."""
    if refused is None:
        covers = scope_check(server)
        refused = [chat_search(q, [], covers) is None for q in questions]
    ranks, sent = [], []
    for question, row, ids, no in zip(questions, scores, gold, refused):
        order = server._order(question, row)
        found = [n for n, i in enumerate(order, 1) if server.articles[i]["id"] in ids]
        ranks.append(found[0] if found else len(order) + 1)
        best = order[:TOP]
        if neighbours:
            best = add_neighbours(server.articles, best, skip=server.repealed)
        kept = [] if no else evidence.select(question, server._pick(row, best))
        sent.append({a["id"] for a, _ in kept})
    out = {f"top{k}": sum(r <= k for r in ranks) for k in (1, 3, 5)}
    out["sent"] = sum(bool(s & ids) for s, ids in zip(sent, gold))
    out["articles_sent"] = round(float(np.mean([len(s) for s in sent])), 1)
    out["refused"] = sum(refused)
    out["n"] = len(ranks)
    return out


def say(title, line):
    print(f"{title}: {line}")
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::notice title={title}::{line}")


def show(m):
    return (f"top-1 {m['top1']}, top-3 {m['top3']}, top-5 {m['top5']}, sent {m['sent']} of {m['n']} "
            f"({m['articles_sent']} articles, {m['refused']} refused)")


def texts_to_fetch(articles, sets, pairs, train):
    """Most useful first, because the daily limit may stop the run."""
    for name in sorted((n for n, _ in FIELDS), key=lambda n: -dict(FIELDS)[n]):
        for a in articles:
            yield from field_parts(a, name)
    yield from ARTICLE_19
    yield from (q["question"] for name in ("real", "expanded", "new-laws", "dev-everyday") for q in sets[name])
    for p in pairs:
        yield retrieval_question(p["question"], [{"role": "user", "content": p["previous"]}])
        yield follow_up_text(p["previous"], p["question"])
    yield from (q["question"] for q in sets["held-out"])
    yield from (q["question"] for q in train)


def fetch(saved, texts, minutes, per_minute):
    load_env_file(ROOT / "server" / ".env")
    route = embed_route("gemini")
    if route is None:
        raise SystemExit("Gemini not measured: GEMINI_API_KEY is not set")
    api = RemoteEmbedder(route, timeout_s=30)
    budget = TextBudget(per_minute, time.monotonic, time.sleep)
    todo = [t for t in dict.fromkeys(texts) if t not in saved]
    size = min(INDEX_BATCH, per_minute)
    stop_at = time.monotonic() + minutes * 60
    failures = 0
    while todo and time.monotonic() < stop_at:
        budget.take(len(todo[:size]))
        try:
            saved.add(todo[:size], api.encode_once(todo[:size]))
        except EmbedError as e:
            failures += 1
            print(f"batch failed: {e}; {len(todo)} texts left", flush=True)
            if not e.retryable or failures > 1:
                break  # probably the daily limit: continue another day
            time.sleep(65)
            continue
        failures = 0
        todo = todo[size:]
    print(f"{len(saved.vectors)} vectors saved, {len(todo)} texts left to send")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--embedder", choices=["local", "hash", "gemini"], default="local")
    p.add_argument("--fetch", action="store_true", help="send the missing texts to Gemini first")
    p.add_argument("--minutes", type=float, default=9, help="longest --fetch, then run it again")
    p.add_argument("--per-minute", type=int, default=90)
    p.add_argument("--questions", type=Path, help="one more set of questions with articleIds")
    p.add_argument("--out")
    args = p.parse_args()

    def read(*path):
        return json.loads(ROOT.joinpath("data", *path).read_text(encoding="utf-8"))

    articles = read("laws.json")
    questions = read("eval", "questions.json")
    sets = {
        "held-out": [q for q in questions if q["split"] == "test"],
        "real": read("eval", "questions-real.json"),
        "expanded": read("eval", "expanded.json"),
        "new-laws": read("eval", "questions-new-laws.json"),
        "dev-everyday": read("eval", "dev-everyday.json"),
    }
    if args.questions:
        sets[args.questions.stem] = json.loads(args.questions.read_text(encoding="utf-8"))
    pairs = read("eval", "followups.json")
    off_topic = read("eval", "followups-off-topic.json")
    embedder = make_embedder(args.embedder)
    known = lambda text: True  # noqa: E731
    if args.embedder == "gemini":
        if args.fetch:
            train = [q for q in questions if q["split"] == "train"]
            fetch(embedder, texts_to_fetch(articles, sets, pairs, train), args.minutes, args.per_minute)
        known = embedder.__contains__
        if not all(known(t) for a in articles for n, _ in FIELDS for t in field_parts(a, n)):
            raise SystemExit("Gemini not measured: article vectors are missing, run again with --fetch")

    cache = ROOT / "server" / "cache" if args.embedder != "gemini" else None
    servers = {split: Retriever(articles, embedder, cache, split=split) for split in (False, True)}
    used = args.embedder == "gemini"  # how the server searches with this model
    evidence = EvidenceFilter(articles)
    report = {"embedder": embedder.name, "sets": {}}
    for name, items in sets.items():
        found = [q for q in items if known(q["question"])]
        if not found:
            print(f"{name}: not measured")
            continue
        texts = [q["question"] for q in found]
        gold = [set(q.get("articleIds") or [q["articleId"]]) for q in found]
        report["sets"][name] = {}
        for split, server in servers.items():
            rows = server._scores(texts)
            for neighbours in (False, True):
                label = f"{'split' if split else 'whole'} texts, {'with' if neighbours else 'no'} neighbours"
                label += " (server)" if neighbours and split == used else ""
                m = report["sets"][name][label] = measure(server, evidence, texts, rows, gold, neighbours)
                say(f"{args.embedder} {name}, {label}", show(m))

    server = servers[used]
    covers = scope_check(server)
    # Each real question after another, unrelated one: what searching with the
    # previous question costs when the topic changes.
    # Not for Gemini: it would double the texts to send.
    if args.embedder != "gemini":
        real = sets["real"]
        pairs = pairs + [
            {"previous": real[(i + 97) % len(real)]["question"], "question": q["question"],
             "articleIds": q["articleIds"], "kind": "unrelated"} for i, q in enumerate(real)
        ]
    carried = [retrieval_question(x["question"], [{"role": "user", "content": x["previous"]}]) for x in pairs]
    # The chat's own decision for each pair: the query and the previous question, or None.
    searches = [chat_search(x["question"], [{"role": "user", "content": x["previous"]}], covers) for x in pairs]
    ready = [(x, c, s) for x, c, s in zip(pairs, carried, searches) if known(c) and known(follow_up_text(x["previous"], x["question"]))]
    report["follow_ups"] = {}
    if ready:
        found, carried, searches = zip(*ready)
        latest = server._scores(list(carried))
        combined = server._scores([follow_up_text(x["previous"], x["question"]) for x in found])
        merged = np.stack([
            merge_follow_up(a, b, c) if s and s[1] else a
            for a, b, c, s in zip(latest, combined, carried, searches)
        ])
        for name, rows in (("latest question or retrieval_question", latest), ("chat rule (server)", merged)):
            for kind in dict.fromkeys(x["kind"] for x in found):
                m = [i for i, x in enumerate(found) if x["kind"] == kind]
                entry = measure(server, evidence, [carried[i] for i in m], rows[m],
                                [set(found[i]["articleIds"]) for i in m], True, [searches[i] is None for i in m])
                report["follow_ups"][f"{name}, {kind}"] = entry
                say(f"{args.embedder} {kind}, {name}", show(entry))
    else:
        print("follow-ups: not measured")

    passed = [x["question"] for x in off_topic
              if chat_search(x["question"], [{"role": "user", "content": x["previous"]}], covers)]
    report["off_topic_follow_ups"] = {"n": len(off_topic), "refused": len(off_topic) - len(passed), "passed": passed}
    say("off-topic follow-ups", f"{len(off_topic) - len(passed)} of {len(off_topic)} refused"
        + (f", let through: {' | '.join(passed)}" if passed else ""))

    alone = [x["question"] for x in read("eval", "dev-off-topic.json")]
    passed = [q for q in alone if chat_search(q, [], covers)]
    report["off_topic"] = {"n": len(alone), "refused": len(alone) - len(passed), "passed": passed}
    say(f"{args.embedder} off-topic questions", f"{len(alone) - len(passed)} of {len(alone)} refused"
        + (f", let through: {' | '.join(passed)}" if passed else ""))

    report["article_19"] = {}
    for question in filter(known, ARTICLE_19):
        sent = [a["id"] for a, _ in evidence.select(question, server.search_for_chat(question))]
        report["article_19"][question] = sent
        say(f"{args.embedder} article 19", f"{question} sent {sent} {'found' if 19 in sent else 'STILL MISSED'}")

    out = Path(args.out or ROOT / "data" / "eval" / f"report-search-{args.embedder}.json")
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"report: {out}")


if __name__ == "__main__":
    main()
