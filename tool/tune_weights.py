"""Finds the best search weights for the three fields of each article.

Each article is scored as  w_text * cos(question, best part of the text)
                         + w_chapter * cos(question, chapterExplanation)
                         + w_section * cos(question, sectionExplanation)
(server/app/retrieval.py). This script embeds the 500 test questions in
data/eval/questions.json (each tied to the article that answers it), tries
every weight mix on a grid (weights sum to 1) together with a keyword
(BM25) score from server/app/keyword.py, and scores each mix by:

  recall@5  the right article is in the top 5 always sent to the model (main goal)
  recall@3  the right article is in the top 3
  top-1     the right article is first
  MRR       mean of 1 / rank of the right article

The mix is chosen on the "train" questions only (best recall@5, then
MRR, then top-1); the "test" questions show how it does on questions it never saw.

    pip install -r server/requirements.txt      # local model (downloads it once)
    python tool/tune_weights.py                 # paraphrase-multilingual-mpnet-base-v2
    python tool/tune_weights.py --embedder hash # offline 3-gram index, no download
    python tool/tune_weights.py --embedder gemini   # saved vectors only, see below

Gemini vectors are fetched once by "score_search.py --embedder gemini --fetch" and
kept in data/eval/cache/ (ignored by git). This script never calls an API; it leaves
out the questions whose vectors have not been fetched yet.

Writes a JSON report (default data/eval/report-<embedder>.json).
"""
import argparse
import hashlib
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
from app.keyword import KeywordIndex  # noqa: E402
from app.providers import CATALOG  # noqa: E402
from app.retrieval import FIELDS, _normalize, field_parts, scoring_profile, text_score  # noqa: E402

FIELD_NAMES = [name for name, _ in FIELDS] + ["keyword"]
OLD_WEIGHTS = (0.60, 0.25, 0.15, 0.0)  # before tuning (web app)
# Keyword index variants tried (see server/app/keyword.py).
VARIANTS = {
    "words+titles": {"ngram": 0, "titles": True},
    "words": {"ngram": 0, "titles": False},
    "char3+titles": {"ngram": 3, "titles": True},
    "char4+titles": {"ngram": 4, "titles": True},
    "char3+titles-b85": {"ngram": 3, "titles": True, "b": 0.85},
    "char4+titles-b85": {"ngram": 4, "titles": True, "b": 0.85},
}


class SavedVectors:
    """Gemini vectors kept on disk, so that each text is sent only once, ever."""

    def __init__(self, folder=ROOT / "data" / "eval" / "cache"):
        self.name = "gemini:" + CATALOG["gemini"].embed_models[0]
        self.path = Path(folder) / f"{self.name.replace(':', '-')}.npz"
        self.vectors = {}
        if self.path.exists():
            with np.load(self.path, allow_pickle=False) as z:
                self.vectors = dict(zip(z["keys"].tolist(), z["vectors"]))

    @staticmethod
    def _key(text):
        return hashlib.sha256(text.encode()).hexdigest()

    def __contains__(self, text):
        return not text.strip() or self._key(text) in self.vectors

    def add(self, texts, vectors):
        self.vectors.update(zip(map(self._key, texts), np.asarray(vectors, dtype=np.float32)))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name("tmp.npz")
        np.savez(tmp, keys=np.array(list(self.vectors)), vectors=np.stack(list(self.vectors.values())))
        os.replace(tmp, self.path)

    def encode(self, texts):
        empty = np.zeros_like(next(iter(self.vectors.values())))
        return np.stack([self.vectors[self._key(t)] if t.strip() else empty for t in texts])


def make_embedder(name):
    if name == "gemini":
        return SavedVectors()
    return SentenceTransformerEmbedder(EMBEDDING_MODEL) if name == "local" else HashEmbedder()


def field_similarities(embedder, articles, texts, split=True):
    """sims[f] is a (questions x articles) cosine matrix for field f, scored as
    the server does. split=False is the old rule: whole texts."""
    q = _normalize(np.asarray(embedder.encode(texts), dtype=np.float32))
    sims = []
    for name, _ in FIELDS:
        per_article = [field_parts(a, name, split) for a in articles]
        parts = [p for ps in per_article for p in ps]
        m = _normalize(np.asarray(embedder.encode(parts), dtype=np.float32))
        m[[i for i, t in enumerate(parts) if not t.strip()]] = 0.0
        sims.append(text_score(q @ m.T, np.cumsum([0] + [len(ps) for ps in per_article[:-1]])))
    return np.stack(sims)  # (3, Q, A)


def keyword_scores(articles, texts, options):
    index = KeywordIndex(articles, **options)
    return np.stack([index.scores(t) for t in texts])  # (Q, A)


def ranks(sims, weights, gold):
    """One-based ranks with the server's stable corpus order for equal scores."""
    scores = np.tensordot(np.asarray(weights, dtype=np.float32), sims, axes=1)  # (Q, A)
    right = scores[np.arange(len(gold)), gold][:, None]
    earlier = np.arange(scores.shape[1]) < gold[:, None]
    return 1 + ((scores > right) | ((scores == right) & earlier)).sum(axis=1)


def metrics(r):
    return {
        "top1": round(float((r == 1).mean()), 4),
        "recall3": round(float((r <= 3).mean()), 4),
        "recall5": round(float((r <= 5).mean()), 4),
        "mrr": round(float((1.0 / r).mean()), 4),
    }


def grid(step):
    """Every (text, chapter, section, keyword) mix on the grid, summing to 1."""
    n = round(1 / step)
    for i in range(n + 1):
        for j in range(n + 1 - i):
            for k in range(n + 1 - i - j):
                yield tuple(round(x * step, 4) for x in (i, j, k, n - i - j - k))


def key(m):
    return (m["recall5"], m["mrr"], m["top1"])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--embedder", choices=["local", "hash", "gemini"], default="local")
    p.add_argument("--step", type=float, default=0.05)
    p.add_argument("--split", action="store_true", help="split long texts, as the server does for Gemini")
    p.add_argument("--laws", default=str(ROOT / "data" / "laws.json"))
    p.add_argument("--questions", default=str(ROOT / "data" / "eval" / "questions.json"))
    p.add_argument("--out")
    args = p.parse_args()

    articles = json.loads(Path(args.laws).read_text(encoding="utf-8"))
    questions = json.loads(Path(args.questions).read_text(encoding="utf-8"))
    embedder = make_embedder(args.embedder)
    if args.embedder == "gemini":
        questions = [q for q in questions if q["question"] in embedder]
        if {q["split"] for q in questions} != {"train", "test"}:
            raise SystemExit("Gemini not measured: its vectors are missing (score_search.py --embedder gemini --fetch)")
    texts = [q["question"] for q in questions]
    pos = {a["id"]: i for i, a in enumerate(articles)}
    gold = np.array([pos[q["articleId"]] for q in questions])
    train = np.array([q["split"] == "train" for q in questions])

    SERVER_WEIGHTS, KEYWORD = scoring_profile(embedder.name)
    t0 = time.time()
    semantic = field_similarities(embedder, articles, texts, args.split or args.embedder == "gemini")
    embed_s = time.time() - t0
    all_q = np.ones(len(questions), dtype=bool)

    by_variant, results = {}, []
    for vname, options in VARIANTS.items():
        sims = np.concatenate([semantic, keyword_scores(articles, texts, options)[None]])
        by_variant[vname] = sims
        for w in grid(args.step):
            m = metrics(ranks(sims[:, train], w, gold[train]))
            results.append({"variant": vname, "weights": w, "train": m})
    results.sort(key=lambda r: key(r["train"]), reverse=True)
    best_variant, best = results[0]["variant"], results[0]["weights"]
    server_variant = next(n for n, o in VARIANTS.items() if o == KEYWORD) if KEYWORD in VARIANTS.values() else best_variant

    def score(w, mask, variant=None):
        sims = by_variant[variant or best_variant]
        return metrics(ranks(sims[:, mask], w, gold[mask]))

    best_per_variant = {}
    for r in results:
        best_per_variant.setdefault(r["variant"], r)
    no_keyword = max((r for r in results if r["weights"][3] == 0 and r["variant"] == best_variant),
                     key=lambda r: key(r["train"]))["weights"]

    report = {
        "embedder": embedder.name,
        "questions": len(questions),
        "train": int(train.sum()),
        "test": int((~train).sum()),
        "fields": FIELD_NAMES,
        "split_texts": args.split or args.embedder == "gemini",
        "step": args.step,
        "mixes_tried": len(results),
        "embed_seconds": round(embed_s, 1),
        "old": {"weights": OLD_WEIGHTS, "train": score(OLD_WEIGHTS, train),
                "test": score(OLD_WEIGHTS, ~train), "all": score(OLD_WEIGHTS, all_q)},
        "server": {"weights": SERVER_WEIGHTS, "variant": server_variant,
                   "test": score(SERVER_WEIGHTS, ~train, server_variant),
                   "all": score(SERVER_WEIGHTS, all_q, server_variant)},
        "no_keyword": {"weights": no_keyword, "test": score(no_keyword, ~train), "all": score(no_keyword, all_q)},
        "best": {"weights": best, "variant": best_variant, "keyword": VARIANTS[best_variant],
                 "train": score(best, train), "test": score(best, ~train), "all": score(best, all_q)},
        "best_per_variant": {n: {"weights": r["weights"], "train": r["train"], "test": score(r["weights"], ~train, n)}
                             for n, r in best_per_variant.items()},
        "single_field": {n: score(w, all_q) for n, w in
                         zip(FIELD_NAMES, [(1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)])},
        "top10_on_train": results[:10],
    }
    out = Path(args.out or ROOT / "data" / "eval" / f"report-{args.embedder}.json")
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    for name in ("old", "server", "no_keyword", "best"):
        r = report[name]
        line = (f"{name} {r.get('variant', '')} weights {tuple(r['weights'])}: test recall@5 {r['test']['recall5']}, "
                f"recall@3 {r['test']['recall3']}, top-1 {r['test']['top1']}, MRR {r['test']['mrr']} | all {len(questions)} recall@5 "
                f"{r['all']['recall5']}, top-1 {r['all']['top1']}, MRR {r['all']['mrr']}")
        print(line)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::notice title={args.embedder} {name}::{line}")
    if os.environ.get("GITHUB_ACTIONS"):
        top = "; ".join(f"{n} {r['weights']} train r5 {r['train']['recall5']} test r5 {r['test']['recall5']}"
                        for n, r in report["best_per_variant"].items())
        print(f"::notice title={args.embedder} per variant::{top}")
        single = "; ".join(f"{n} r5 {m['recall5']} top1 {m['top1']}" for n, m in report["single_field"].items())
        print(f"::notice title={args.embedder} single fields::{single}")
    print(f"report: {out}")


if __name__ == "__main__":
    main()
