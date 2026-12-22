"""Scores the search, without tuning, on a set of questions.

For a held-out check of the weights chosen by tool/tune_weights.py. Each
question lists every article that answers it ("articleIds", best first); a
hit is any of them. Compares the weights before tuning, the semantic-only
tuned weights and what the server uses now.

    python tool/score_search.py                                  # data/eval/questions-real.json, local model
    python tool/score_search.py --embedder hash                  # offline
    python tool/score_search.py --questions data/eval/questions.json
"""
import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tune_weights import (  # noqa: E402
    EMBEDDING_MODEL,
    scoring_profile,
    ROOT,
    HashEmbedder,
    SentenceTransformerEmbedder,
    field_similarities,
    keyword_scores,
)

MIXES = {
    "before tuning (0.60/0.25/0.15, no keywords)": (0.60, 0.25, 0.15, 0.0),
    "semantic tuned (0.80/0.20/0, no keywords)": (0.80, 0.20, 0.0, 0.0),
}


def best_ranks(scores, gold_sets):
    out = []
    for row, gold in zip(scores, gold_sets):
        best = max(gold, key=lambda g: (row[g], -g))
        out.append(1 + int((row > row[best]).sum()) + int((row[:best] == row[best]).sum()))
    return np.array(out)


def metrics(r):
    return {"n": int(len(r)), "top1": round(float((r == 1).mean()), 4),
            "recall3": round(float((r <= 3).mean()), 4), "mrr": round(float((1.0 / r).mean()), 4)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--embedder", choices=["local", "hash"], default="local")
    p.add_argument("--questions", default=str(ROOT / "data" / "eval" / "questions-real.json"))
    p.add_argument("--out")
    args = p.parse_args()

    articles = json.loads((ROOT / "data" / "laws.json").read_text(encoding="utf-8"))
    questions = json.loads(Path(args.questions).read_text(encoding="utf-8"))
    pos = {a["id"]: i for i, a in enumerate(articles)}
    gold = [[pos[i] for i in q.get("articleIds") or [q["articleId"]]] for q in questions]
    styles = sorted({q.get("style", "all") for q in questions})

    embedder = SentenceTransformerEmbedder(EMBEDDING_MODEL) if args.embedder == "local" else HashEmbedder()
    weights, KEYWORD = scoring_profile(embedder.name)
    semantic = field_similarities(embedder, articles, questions)
    with_list = np.concatenate([semantic, keyword_scores(articles, questions, KEYWORD)[None]])
    without_list = np.concatenate([semantic, keyword_scores(articles, questions, {**KEYWORD, "glossary": False})[None]])

    report = {"embedder": embedder.name, "questions": args.questions, "mixes": {}}
    for name, w in {**MIXES, "server, no word list": weights, "server now": weights}.items():
        sims = without_list if name == "server, no word list" else with_list
        scores = np.tensordot(np.asarray(w, dtype=np.float32), sims, axes=1)
        r = best_ranks(scores, gold)
        entry = {"weights": w, "all": metrics(r),
                 "by_style": {s: metrics(r[[q.get("style", "all") == s for q in questions]]) for s in styles}}
        if name == "server now":
            entry["misses"] = [
                {"question": q["question"], "style": q.get("style"), "want": q.get("articleIds") or [q["articleId"]], "rank": int(k),
                 "got": [articles[i]["id"] for i in np.argsort(-scores[n], kind="stable")[:3]]}
                for n, (q, k) in enumerate(zip(questions, r)) if k > 3
            ]
        report["mixes"][name] = entry
        line = f"{name}: top-1 {entry['all']['top1']}, top-3 {entry['all']['recall3']}, MRR {entry['all']['mrr']} | " + \
            "; ".join(f"{s} top-3 {m['recall3']}" for s, m in entry["by_style"].items())
        print(line)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::notice title={args.embedder} {Path(args.questions).stem} {name}::{line}")
    misses = report["mixes"]["server now"]["misses"]
    if os.environ.get("GITHUB_ACTIONS"):
        short = [f"{m['style']} r{m['rank']} want {m['want'][0]} got {m['got'][0]}: {m['question'][:70]}" for m in misses[:20]]
        print(f"::notice title={args.embedder} {Path(args.questions).stem} misses::" + " || ".join(short)[:3800])
    out = Path(args.out or ROOT / "data" / "eval" / f"report-real-{args.embedder}.json")
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(misses)} misses at top-3; report: {out}")


if __name__ == "__main__":
    main()
