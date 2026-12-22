"""Scores the search before and after a change of rules, without tuning.

Question sets: the held-out "test" questions of data/eval/questions.json, the
everyday-wording questions of questions-real.json ("articleIds": any of them is
a hit), and the follow-up pairs of followups.json. For each set:

  top-1, top-3, top-5  the right article is in the first 1, 3, 5
  sent                 it is among all the articles the chat sends (the 5 best
                       and, with the new rules, their neighbours)

"before" searches whole texts and sends 5 articles; "after" is what the server
does now (split texts, neighbours). Also compares rules for follow-up questions
and says which articles are sent for the question that used to miss article 19.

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
from tune_weights import (  # noqa: E402
    FIELDS,
    KEYWORD,
    ROOT,
    SERVER_WEIGHTS,
    field_parts,
    field_similarities,
    keyword_scores,
    make_embedder,
)

from app.config import load_env_file  # noqa: E402
from app.embedder import EmbedError, RemoteEmbedder, TextBudget  # noqa: E402
from app.providers import embed_route  # noqa: E402
from app.retrieval import INDEX_BATCH, add_neighbours, follow_up_text, merge_follow_up  # noqa: E402

TOP = 5
# The owner's question that returned articles 28 to 30, in a few wordings.
ARTICLE_19 = (
    "ما هي الامتيازات التي يمنحها قانون الاستثمار؟",
    "ما هي امتيازات قانون الاستثمار؟",
    "ما هي الحوافز في قانون الاستثمار؟",
)


def reciprocal_ranks(scores, k=10):
    order = np.argsort(np.argsort(-scores, axis=-1, kind="stable"), axis=-1)
    return 1.0 / (k + 1 + order)


def mix(weight):
    return lambda a, b, questions: (1 - weight) * a + weight * b


# How the scores of the latest question (a) and of "previous + latest" (b) are merged.
MERGE_RULES = {
    "latest question only (before)": lambda a, b, questions: a,
    "previous + latest only": lambda a, b, questions: b,
    "best of both": lambda a, b, questions: np.maximum(a, b),
    "mean": mix(0.5),
    "0.8 latest + 0.2 both": mix(0.2),
    "0.3 latest + 0.7 both": mix(0.7),
    "reciprocal ranks": lambda a, b, questions: reciprocal_ranks(a) + reciprocal_ranks(b),
    "server now (by length)": lambda a, b, questions: np.stack([merge_follow_up(*x) for x in zip(a, b, questions)]),
}


def top(scores, k=TOP):
    return [int(i) for i in np.argsort(-scores, kind="stable")[:k]]


def measure(scores, gold, articles, neighbours):
    """gold: for each question, the positions of the articles that answer it."""
    order = np.argsort(-scores, axis=1, kind="stable")
    rank = np.array([1 + min(row.tolist().index(g) for g in gs) for row, gs in zip(order, gold)])
    sent = [add_neighbours(articles, row[:TOP].tolist()) if neighbours else row[:TOP].tolist() for row in order]
    out = {f"top{k}": round(float((rank <= k).mean()), 4) for k in (1, 3, 5)}
    out["mrr"] = round(float((1 / rank).mean()), 4)
    out["sent"] = round(float(np.mean([bool(set(gs) & set(s)) for gs, s in zip(gold, sent)])), 4)
    out["articles_sent"] = round(float(np.mean([len(s) for s in sent])), 2)
    return out, rank


def say(title, line):
    print(f"{title}: {line}")
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::notice title={title}::{line}")


def show(m):
    return (f"top-1 {m['top1']:.3f}, top-3 {m['top3']:.3f}, top-5 {m['top5']:.3f}, MRR {m['mrr']:.3f}, "
            f"sent {m['sent']:.3f} ({m['articles_sent']} articles)")


def texts_to_fetch(articles, held_out, real, pairs, train):
    """Most useful first, because the daily limit may stop the run."""
    for name in sorted((n for n, _ in FIELDS), key=lambda n: -dict(FIELDS)[n]):
        for a in articles:
            yield from field_parts(a, name)
    yield from ARTICLE_19
    yield from (q["question"] for q in real)
    for p in pairs:
        yield p["question"]
        yield follow_up_text(p["previous"], p["question"])
    yield from (q["question"] for q in held_out)
    yield from (a["text"] for a in articles)  # whole texts, for "before"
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
    p.add_argument("--out")
    args = p.parse_args()

    def read(*path):
        return json.loads(ROOT.joinpath("data", *path).read_text(encoding="utf-8"))

    articles = read("laws.json")
    questions = read("eval", "questions.json")
    held_out = [q for q in questions if q["split"] == "test"]
    real, pairs = read("eval", "questions-real.json"), read("eval", "followups.json")
    pos = {a["id"]: i for i, a in enumerate(articles)}
    embedder = make_embedder(args.embedder)
    known = lambda text: True  # noqa: E731
    if args.embedder == "gemini":
        if args.fetch:
            fetch(embedder, texts_to_fetch(articles, held_out, real, pairs, [q for q in questions if q["split"] == "train"]),
                  args.minutes, args.per_minute)
        known = embedder.__contains__
        if not all(known(t) for a in articles for n, _ in FIELDS for t in field_parts(a, n)):
            raise SystemExit("Gemini not measured: article vectors are missing, run again with --fetch")

    def scores(texts, split=True):
        sims = np.concatenate([field_similarities(embedder, articles, texts, split), keyword_scores(articles, texts, KEYWORD)[None]])
        return np.tensordot(np.asarray(SERVER_WEIGHTS, dtype=np.float32), sims, axes=1)

    report = {"embedder": embedder.name, "weights": SERVER_WEIGHTS, "sets": {}}
    whole = all(known(a["text"]) for a in articles)
    if not whole:
        print("before: not measured (whole-text vectors are missing)")
    for name, items in (("held-out questions", held_out), ("real questions", real)):
        found = [q for q in items if known(q["question"])]
        if not found:
            print(f"{name}: not measured")
            continue
        texts = [q["question"] for q in found]
        gold = [[pos[i] for i in q.get("articleIds") or [q["articleId"]]] for q in found]
        entry = {"n": len(found), "of": len(items)}
        title = f"{args.embedder} {name} ({len(found)} of {len(items)})"
        if whole:
            old = scores(texts, split=False)
            entry["before"], _ = measure(old, gold, articles, neighbours=False)
            say(f"{title} before", show(entry["before"]))
        new = scores(texts)
        entry["after"], rank = measure(new, gold, articles, neighbours=True)
        say(f"{title} after", show(entry["after"]))
        styles = sorted({q["style"] for q in found if "style" in q})
        entry["by_style"] = {s: measure(new[m], [g for g, k in zip(gold, m) if k], articles, True)[0]
                             for s in styles for m in [np.array([q["style"] == s for q in found])]}
        entry["misses"] = [
            {"question": q["question"], "want": [articles[g]["id"] for g in gs], "rank": int(r),
             "got": [articles[i]["id"] for i in top(row)]}
            for q, gs, r, row in zip(found, gold, rank, new) if r > TOP
        ]
        report["sets"][name] = entry

    # Each real question after another, unrelated one: what searching with the
    # previous question costs when the topic changes.
    # Not for Gemini: it would double the texts to send.
    if args.embedder != "gemini":
        pairs = pairs + [
            {"previous": real[(i + 97) % len(real)]["question"], "question": q["question"],
             "articleIds": q["articleIds"], "kind": "unrelated"} for i, q in enumerate(real)
        ]
    found = [x for x in pairs if known(x["question"]) and known(follow_up_text(x["previous"], x["question"]))]
    if found:
        asked = [x["question"] for x in found]
        latest = scores(asked)
        combined = scores([follow_up_text(x["previous"], x["question"]) for x in found])
        gold = [[pos[i] for i in x["articleIds"]] for x in found]
        report["follow_ups"] = {}
        for name, rule in MERGE_RULES.items():
            merged = rule(latest, combined, asked)
            entry = {}
            for kind in dict.fromkeys(x["kind"] for x in found):
                m = np.array([x["kind"] == kind for x in found])
                entry[kind], _ = measure(merged[m], [g for g, k in zip(gold, m) if k], articles, neighbours=True)
                entry[kind]["n"] = int(m.sum())
            report["follow_ups"][name] = entry
            say(f"{args.embedder} follow-ups, {name}", " | ".join(
                f"{k} ({m['n']}): top-1 {m['top1']:.3f}, top-5 {m['top5']:.3f}, sent {m['sent']:.3f}" for k, m in entry.items()))
    else:
        print("follow-ups: not measured")

    report["article_19"] = []
    for question in ARTICLE_19:
        if not known(question):
            print("article 19: not measured")
            continue
        entry = {"question": question}
        for label, split in (("before", False), ("after", True)):
            if not split and not whole:
                continue
            row = scores([question], split)[0]
            sent = add_neighbours(articles, top(row)) if split else top(row)
            entry[label] = {"rank": 1 + top(row, len(articles)).index(pos[19]), "sent": [articles[i]["id"] for i in sent]}
        report["article_19"].append(entry)
        say(f"{args.embedder} article 19", question + " " + "; ".join(
            f"{k}: rank {v['rank']}, sent {v['sent']} {'found' if 19 in v['sent'] else 'STILL MISSED'}"
            for k, v in entry.items() if k != "question"))

    out = Path(args.out or ROOT / "data" / "eval" / f"report-search-{args.embedder}.json")
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"report: {out}")


if __name__ == "__main__":
    main()
