"""Exercise the production ranking path on the evaluation sets, with no LLM calls.

Run python tool/benchmark_retrieval.py [--embedder hash]. Question vectors are
batched and cached by model and questions under the ignored tool/out directory.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
from app.config import EMBEDDING_MODEL, load_env_file
from app.data import load_articles
from app.embedder import HashEmbedder, SentenceTransformerEmbedder
from app.retrieval import Retriever
from app.relevance import EvidenceFilter, in_scope


def vector_path(model, questions):
    digest = hashlib.sha256(json.dumps([model.name, questions]).encode()).hexdigest()
    return ROOT / "tool" / "out" / f"eval-{digest[:20]}.npy"


class BatchedQueries:
    """Use the real model for article indexing and precompute only test queries."""

    def __init__(self, model, questions):
        self.name = model.name
        self.model = model
        path = vector_path(model, questions)
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            np.save(path, model.encode(questions))
        vectors = np.load(path, allow_pickle=False)
        self.by_question = dict(zip(questions, vectors, strict=True))

    def encode(self, texts):
        if len(texts) == 1 and texts[0] in self.by_question:
            return np.array([self.by_question[texts[0]]])
        return self.model.encode(texts)


def datasets():
    folder = ROOT / "data" / "eval"
    result = {}
    for key in ("questions", "questions-real", "expanded"):
        rows = json.loads((folder / f"{key}.json").read_text(encoding="utf-8"))
        for row in rows:
            result.setdefault(row.get("split", key), []).append(row)
    return result


def benchmark(model):
    articles = load_articles(ROOT / "data" / "laws.json")
    groups = datasets()
    texts = [q["question"] for group in groups.values() for q in group]
    engine = Retriever(articles, BatchedQueries(model, texts), ROOT / "server" / "cache")
    available = {a["id"] for a in articles}
    evidence = EvidenceFilter(articles)
    report = {}
    for name, rows in groups.items():
        ranks = []
        accepted = retained = filtered_hits = 0
        for row in rows:
            valid = set(row.get("articleIds") or [row["articleId"]])
            if not valid <= available:
                raise ValueError(f"Unknown reference in {name} question {row['id']}")
            hits = engine.search(row["question"], len(articles))
            if in_scope(row["question"]):
                accepted += 1
                kept = evidence.select(row["question"], hits[:3])
                retained += len(kept)
                filtered_hits += any(a["id"] in valid for a, _ in kept)
            ranks.append(next((i for i, (a, _) in enumerate(hits, 1) if a["id"] in valid), 0))
        report[name] = {
            "n": len(rows),
            "top1": ranks.count(1),
            "top3": sum(0 < rank <= 3 for rank in ranks),
            "in_scope": accepted,
            "articles_after_filter": retained,
            "top3_after_filter": filtered_hits,
            "mrr": round(sum(1 / rank for rank in ranks if rank) / len(rows), 4),
        }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--embedder", choices=("local", "hash"), default="local")
    args = parser.parse_args()
    load_env_file(ROOT / "server" / ".env")
    model = HashEmbedder() if args.embedder == "hash" else SentenceTransformerEmbedder(EMBEDDING_MODEL)
    print(json.dumps(benchmark(model), indent=2))
