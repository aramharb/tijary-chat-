"""Weighted cosine retrieval over three fields of each article.

Score = 0.45 legal text + 0.20 chapter explanation + 0.00 section explanation
(cosines) + 0.35 keyword match (BM25 on character 3-grams of the text and its
chapter and section titles, keyword.py). Tuned on 500 test questions with
tool/tune_weights.py (the web app used 0.60 / 0.25 / 0.15 with no keywords);
rerun it after changing the data or the model.

Several embedders can back the search, in order (local model, free remote
APIs, then the offline 3-gram index). Each one has its own article vectors,
cached on disk under a key made of its model name and a hash of the data, so
a question is only ever compared with vectors from the same model. A backend
builds its vectors the first time it is needed; when it fails (no model
download, API down, quota), the search moves to the next one.
"""
import hashlib
import json
import logging
import os
import threading
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np

from .embedder import Embedder
from .keyword import KeywordIndex

log = logging.getLogger("legal_chatbot.retrieval")

FIELDS = (("text", 0.45), ("chapterExplanation", 0.20), ("sectionExplanation", 0.0))
# Keyword (BM25) score added to the cosines; see keyword.py.
KEYWORD_WEIGHT = 0.35
KEYWORD = {"ngram": 3, "titles": True}
FAILED_BACKEND_REST_S = 120.0


def _normalize(m: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(m, axis=-1, keepdims=True)
    return np.divide(m, norms, out=np.zeros_like(m, dtype=np.float32), where=norms > 0)


class _Backend:
    def __init__(self, embedder: Embedder):
        self.embedder = embedder
        self.matrices: dict[str, np.ndarray] | None = None
        self.resting_until = 0.0
        self.lock = threading.Lock()


class Retriever:
    def __init__(
        self,
        articles: list[dict],
        embedders: "Embedder | list[Embedder]",
        cache_dir: Path | None = None,
        warm: bool = True,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.articles = articles
        self.cache_dir = cache_dir
        self._clock = clock
        if not isinstance(embedders, (list, tuple)):
            embedders = [embedders]
        if not embedders:
            raise ValueError("at least one embedder is needed")
        self._backends = [_Backend(e) for e in embedders]
        self._data_hash = hashlib.sha256(
            json.dumps(self.articles, ensure_ascii=False, sort_keys=True).encode()
        ).hexdigest()
        self.keywords = KeywordIndex(articles, **KEYWORD)
        self.last_backend: str | None = None
        if warm:
            # Build the first backend that works now, so the first question is fast.
            for b in self._backends:
                if self._ensure(b):
                    break

    # Kept for callers that use a single embedder.
    @property
    def embedder(self) -> Embedder:
        return self._backends[0].embedder

    @property
    def names(self) -> list[str]:
        return [b.embedder.name for b in self._backends]

    def ready(self) -> list[str]:
        return [b.embedder.name for b in self._backends if b.matrices is not None]

    def _key(self, embedder: Embedder) -> str:
        return hashlib.sha256((self._data_hash + embedder.name).encode()).hexdigest()[:16]

    def _path(self, embedder: Embedder) -> Path | None:
        return self.cache_dir / f"embeddings-{self._key(embedder)}.npz" if self.cache_dir else None

    def _ensure(self, b: _Backend) -> bool:
        """Loads or builds the backend's article vectors. False if it can't."""
        if b.matrices is not None:
            return True
        if b.resting_until > self._clock():
            return False
        with b.lock:
            if b.matrices is not None:
                return True
            try:
                b.matrices = self._load(b.embedder) or self._build(b.embedder)
                return True
            except Exception as e:  # noqa: BLE001
                b.resting_until = self._clock() + FAILED_BACKEND_REST_S
                log.warning("embedder unavailable: %s (%s)", b.embedder.name, type(e).__name__)
                return False

    def _load(self, embedder: Embedder) -> dict[str, np.ndarray] | None:
        path = self._path(embedder)
        if not path or not path.exists():
            return None
        try:
            with np.load(path, allow_pickle=False) as z:
                if "model" in z.files and str(z["model"]) != embedder.name:
                    return None
                matrices = {name: z[name] for name, _ in FIELDS}
        except Exception:  # noqa: BLE001
            return None  # a damaged cache file is rebuilt
        if any(m.shape[0] != len(self.articles) for m in matrices.values()):
            return None
        return matrices

    def _build(self, embedder: Embedder) -> dict[str, np.ndarray]:
        matrices = {}
        for name, _ in FIELDS:
            texts = [a.get(name) or "" for a in self.articles]
            m = _normalize(np.asarray(embedder.encode(texts), dtype=np.float32))
            if m.ndim != 2 or m.shape[0] != len(texts):
                raise ValueError("embedder returned the wrong shape")
            # Empty fields score 0, as in the web app.
            m[[i for i, t in enumerate(texts) if not t.strip()]] = 0.0
            matrices[name] = m
        path = self._path(embedder)
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.stem + ".tmp.npz")
            np.savez(tmp, model=np.array(embedder.name), **matrices)
            os.replace(tmp, path)  # never leave a half-written cache
        return matrices

    def search(self, query: str, top_k: int = 3) -> list[tuple[dict, float]]:
        last_error: Exception | None = None
        for b in self._backends:
            if b.resting_until > self._clock() and b is not self._backends[-1]:
                continue
            if not self._ensure(b):
                continue
            try:
                q = _normalize(np.asarray(b.embedder.encode([query]), dtype=np.float32))[0]
                matrices = b.matrices
                if q.shape[0] != matrices["text"].shape[1]:
                    raise ValueError("query and article vectors differ in size")
            except Exception as e:  # noqa: BLE001
                last_error = e
                b.resting_until = self._clock() + FAILED_BACKEND_REST_S
                log.warning("search fell back from %s (%s)", b.embedder.name, type(e).__name__)
                continue
            scores = np.zeros(len(self.articles), dtype=np.float32)
            for name, weight in FIELDS:
                scores += weight * (matrices[name] @ q)
            if KEYWORD_WEIGHT:
                scores += KEYWORD_WEIGHT * self.keywords.scores(query)
            order = np.argsort(-scores, kind="stable")[:top_k]
            self.last_backend = b.embedder.name
            return [(self.articles[i], float(scores[i])) for i in order]
        raise RuntimeError("no embedder could answer") from last_error
