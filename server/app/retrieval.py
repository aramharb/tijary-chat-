"""Weighted cosine retrieval over three fields of each article.

Same weights as the web app: 0.60 legal text, 0.25 chapter explanation,
0.15 section explanation. Embeddings are cached on disk, keyed by the
embedding model and a hash of the data, so a restart does not recompute them.
"""
import hashlib
import json
from pathlib import Path

import numpy as np

from .embedder import Embedder

FIELDS = (("text", 0.60), ("chapterExplanation", 0.25), ("sectionExplanation", 0.15))


def _normalize(m: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(m, axis=-1, keepdims=True)
    return np.divide(m, norms, out=np.zeros_like(m, dtype=np.float32), where=norms > 0)


class Retriever:
    def __init__(self, articles: list[dict], embedder: Embedder, cache_dir: Path | None = None):
        self.articles = articles
        self.embedder = embedder
        self.matrices = self._load_or_build(cache_dir)

    def _key(self) -> str:
        blob = json.dumps(self.articles, ensure_ascii=False, sort_keys=True).encode()
        return hashlib.sha256(blob + self.embedder.name.encode()).hexdigest()[:16]

    def _load_or_build(self, cache_dir: Path | None) -> dict[str, np.ndarray]:
        path = cache_dir / f"embeddings-{self._key()}.npz" if cache_dir else None
        if path and path.exists():
            with np.load(path) as z:
                return {name: z[name] for name, _ in FIELDS}
        matrices = {}
        for name, _ in FIELDS:
            texts = [a.get(name) or "" for a in self.articles]
            m = _normalize(np.asarray(self.embedder.encode(texts), dtype=np.float32))
            # Empty fields score 0, as in the web app.
            m[[i for i, t in enumerate(texts) if not t.strip()]] = 0.0
            matrices[name] = m
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            np.savez(path, **matrices)
        return matrices

    def search(self, query: str, top_k: int = 5) -> list[tuple[dict, float]]:
        q = _normalize(np.asarray(self.embedder.encode([query]), dtype=np.float32))[0]
        scores = np.zeros(len(self.articles), dtype=np.float32)
        for name, weight in FIELDS:
            scores += weight * (self.matrices[name] @ q)
        order = np.argsort(-scores, kind="stable")[:top_k]
        return [(self.articles[i], float(scores[i])) for i in order]
