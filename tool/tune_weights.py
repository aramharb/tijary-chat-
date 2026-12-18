"""Finds the best search weights for the three fields of each article.

Each article is scored as  w_text * cos(question, text)
                         + w_chapter * cos(question, chapterExplanation)
                         + w_section * cos(question, sectionExplanation)
(server/app/retrieval.py). This script embeds the 500 test questions in
data/eval/questions.json (each tied to the article that answers it), tries
every weight mix on a grid (weights sum to 1), and scores each mix by:

  recall@3  the right article is in the top 3 sent to the model (main goal)
  top-1     the right article is first
  MRR       mean of 1 / rank of the right article

The mix is chosen on the "train" questions only (best recall@3, then MRR,
then top-1); the "test" questions show how it does on questions it never saw.

    pip install -r server/requirements.txt      # local model (downloads it once)
    python tool/tune_weights.py                 # paraphrase-multilingual-mpnet-base-v2
    python tool/tune_weights.py --embedder hash # offline 3-gram index, no download

Writes a JSON report (default data/eval/report-<embedder>.json). Free: no API.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

from app.config import EMBEDDING_MODEL  # noqa: E402
from app.embedder import HashEmbedder, SentenceTransformerEmbedder  # noqa: E402
from app.retrieval import FIELDS, _normalize  # noqa: E402

FIELD_NAMES = [name for name, _ in FIELDS]
OLD_WEIGHTS = (0.60, 0.25, 0.15)  # before tuning (web app)
SERVER_WEIGHTS = tuple(w for _, w in FIELDS)  # what the server uses now


def field_similarities(embedder, articles, questions):
    """sims[f] is a (questions x articles) cosine matrix for field f."""
    q = _normalize(np.asarray(embedder.encode([x["question"] for x in questions]), dtype=np.float32))
    sims = []
    for name in FIELD_NAMES:
        texts = [a.get(name) or "" for a in articles]
        m = _normalize(np.asarray(embedder.encode(texts), dtype=np.float32))
        m[[i for i, t in enumerate(texts) if not t.strip()]] = 0.0  # as the server does
        sims.append(q @ m.T)
    return np.stack(sims)  # (3, Q, A)


def ranks(sims, weights, gold):
    """1-based rank of the right article for each question (ties count against it)."""
    scores = np.tensordot(np.asarray(weights, dtype=np.float32), sims, axes=1)  # (Q, A)
    right = scores[np.arange(len(gold)), gold][:, None]
    return 1 + (scores > right).sum(axis=1)


def metrics(r):
    return {
        "top1": round(float((r == 1).mean()), 4),
        "recall3": round(float((r <= 3).mean()), 4),
        "recall5": round(float((r <= 5).mean()), 4),
        "mrr": round(float((1.0 / r).mean()), 4),
    }


def grid(step):
    n = round(1 / step)
    for i in range(n + 1):
        for j in range(n + 1 - i):
            yield (round(i * step, 4), round(j * step, 4), round((n - i - j) * step, 4))


def key(m):
    return (m["recall3"], m["mrr"], m["top1"])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--embedder", choices=["local", "hash"], default="local")
    p.add_argument("--step", type=float, default=0.05)
    p.add_argument("--laws", default=str(ROOT / "data" / "laws.json"))
    p.add_argument("--questions", default=str(ROOT / "data" / "eval" / "questions.json"))
    p.add_argument("--out")
    args = p.parse_args()

    articles = json.loads(Path(args.laws).read_text(encoding="utf-8"))
    questions = json.loads(Path(args.questions).read_text(encoding="utf-8"))
    pos = {a["id"]: i for i, a in enumerate(articles)}
    gold = np.array([pos[q["articleId"]] for q in questions])
    train = np.array([q["split"] == "train" for q in questions])

    embedder = SentenceTransformerEmbedder(EMBEDDING_MODEL) if args.embedder == "local" else HashEmbedder()
    t0 = time.time()
    sims = field_similarities(embedder, articles, questions)
    embed_s = time.time() - t0

    def score(w, mask):
        return metrics(ranks(sims[:, mask], w, gold[mask]))

    results = [{"weights": w, "train": score(w, train)} for w in grid(args.step)]
    results.sort(key=lambda r: key(r["train"]), reverse=True)
    best = results[0]["weights"]

    report = {
        "embedder": embedder.name,
        "questions": len(questions),
        "train": int(train.sum()),
        "test": int((~train).sum()),
        "fields": FIELD_NAMES,
        "step": args.step,
        "mixes_tried": len(results),
        "embed_seconds": round(embed_s, 1),
        "old": {"weights": OLD_WEIGHTS, "train": score(OLD_WEIGHTS, train),
                "test": score(OLD_WEIGHTS, ~train), "all": score(OLD_WEIGHTS, train | ~train)},
        "server": {"weights": SERVER_WEIGHTS, "test": score(SERVER_WEIGHTS, ~train),
                   "all": score(SERVER_WEIGHTS, train | ~train)},
        "best": {"weights": best, "train": score(best, train),
                 "test": score(best, ~train), "all": score(best, train | ~train)},
        "single_field": {n: score(w, train | ~train) for n, w in
                         zip(FIELD_NAMES, [(1, 0, 0), (0, 1, 0), (0, 0, 1)])},
        "top10_on_train": results[:10],
    }
    out = Path(args.out or ROOT / "data" / "eval" / f"report-{args.embedder}.json")
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    for name in ("old", "server", "best"):
        r = report[name]
        line = (f"{name} weights {tuple(r['weights'])}: test recall@3 {r['test']['recall3']}, "
                f"top-1 {r['test']['top1']}, MRR {r['test']['mrr']} | all 500 recall@3 "
                f"{r['all']['recall3']}, top-1 {r['all']['top1']}, MRR {r['all']['mrr']}")
        print(line)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::notice title={args.embedder} {name}::{line}")
    if os.environ.get("GITHUB_ACTIONS"):
        top = "; ".join(f"{r['weights']} r3 {r['train']['recall3']} mrr {r['train']['mrr']}"
                        for r in results[:8])
        print(f"::notice title={args.embedder} top8 train::{top}")
        single = "; ".join(f"{n} r3 {m['recall3']} top1 {m['top1']}" for n, m in report["single_field"].items())
        print(f"::notice title={args.embedder} single fields::{single}")
    print(f"report: {out}")


if __name__ == "__main__":
    main()
