"""Weighted cosine retrieval over three fields of each article.

Each backend uses its own cosine weights and BM25 settings. The fields stored
in the cache stay the same when the ranking profile changes.

Several embedders can back the search, in order (local model, free remote
APIs, then the offline 3-gram index). Each one has its own article vectors,
cached on disk under a key made of its model name and a hash of the data, so
a question is only ever compared with vectors from the same model. A backend
builds its vectors the first time it is needed; when it fails (no model
download, API down, quota), the search moves to the next one.

A remote index is built in the background, slowly enough for the provider's
free limit, while the next backend answers. If it stops halfway, the finished
batches are kept in memory and the next question after a pause resumes it.
"""
import hashlib
import json
import logging
import os
import re
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import numpy as np

from .config import EMBEDDING_MODEL
from .embedder import EmbedError, Embedder, HashEmbedder, TextBudget
from .keyword import KeywordIndex, fold

log = logging.getLogger("legal_chatbot.retrieval")

FIELDS = (("text", 0.45), ("chapterExplanation", 0.20), ("sectionExplanation", 0.0))
# Keyword (BM25) score added to the cosines; see keyword.py.
KEYWORD_WEIGHT = 0.35
KEYWORD = {"ngram": 3, "titles": True}


def scoring_profile(model: str):
    """Return weights in cache field order, then BM25, and the keyword options."""
    if model == EMBEDDING_MODEL:
        return (0.60, 0.0, 0.10, 0.30), {"ngram": 4, "titles": True, "b": 0.85}
    if model == HashEmbedder.name:
        return (0.30, 0.30, 0.0, 0.40), {"ngram": 3, "titles": True, "b": 0.85}
    # Retain the previous mix for unbenchmarked remote embedding models.
    return tuple(w for _, w in FIELDS) + (KEYWORD_WEIGHT,), KEYWORD


FAILED_BACKEND_REST_S = 120.0
# Building a remote index: small batches fill the per-minute limit evenly and
# lose little when one fails.
INDEX_BATCH = 30
INDEX_RETRY_WAIT_S = 60.0
INDEX_MAX_FAILURES = 5  # in a row, then rest and resume at a later question


def _normalize(m: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(m, axis=-1, keepdims=True)
    return np.divide(m, norms, out=np.zeros_like(m, dtype=np.float32), where=norms > 0)


def _spawn_thread(job: Callable[[], None]) -> None:
    threading.Thread(target=job, name="build-index", daemon=True).start()


class _Backend:
    def __init__(self, embedder: Embedder, budget: TextBudget):
        self.embedder = embedder
        self.budget = budget
        self.remote = getattr(embedder, "remote", False)
        self.building = False  # a background build is running
        self.vectors: dict[str, np.ndarray] = {}  # finished texts of an unfinished remote index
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
        sleep: Callable[[float], None] = time.sleep,
        spawn: Callable[[Callable[[], None]], None] = _spawn_thread,
        texts_per_minute: int = 90,
    ):
        self.articles = articles
        self.citations = {
            fold(f"{a['article']} من {a['law']}"): i
            for i, a in enumerate(articles) if a.get("law") and a.get("article")
        }
        self.definitions = {}
        self.exact_text = {}
        self.leads = []
        self.repealed = set()
        for i, article in enumerate(articles):
            if (article.get("versionNote") or "").startswith("ملغى "):
                self.repealed.add(i)
            body = fold(article.get("text") or "")
            if body.strip():
                self.exact_text.setdefault(body.strip(), set()).add(i)
            body = re.sub(r"^(?:\([^\n]+\)\s*)+", "", body)
            self.leads.append(body[:160])
            match = re.match(r"يقصد ب(.{2,60}?) علي معني ", body)
            if not match:
                match = re.match(r"([^،.:\n]{3,40}?)،? (?:هي|هو) ", body)
            if match:
                self.definitions.setdefault(match[1], set()).add(i)
        self.cache_dir = cache_dir
        self._clock = clock
        self._sleep = sleep
        self._spawn = spawn
        if not isinstance(embedders, (list, tuple)):
            embedders = [embedders]
        if not embedders:
            raise ValueError("at least one embedder is needed")
        self._backends = [_Backend(e, TextBudget(texts_per_minute, clock, sleep)) for e in embedders]
        self._data_hash = hashlib.sha256(
            json.dumps(self.articles, ensure_ascii=False, sort_keys=True).encode()
        ).hexdigest()
        self.keywords = {}
        for backend in self._backends:
            _, options = scoring_profile(backend.embedder.name)
            key = tuple(sorted(options.items()))
            if key not in self.keywords:
                self.keywords[key] = KeywordIndex(articles, **options)
        self.last_backend: str | None = None
        if warm:
            # Build the first backend that works now, so the first question is fast.
            next(self._usable(), None)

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

    def _usable(self) -> Iterator[_Backend]:
        """The backends that can answer now, in order, preparing them on the way."""
        building = False
        for b in self._backends:
            if b.resting_until > self._clock() and b is not self._backends[-1]:
                continue
            # One remote index at a time: while one is on its way, the next
            # provider's quota is not spent on a second one.
            if self._ensure(b, may_start=not building):
                yield b
            building = building or b.building

    def _ensure(self, b: _Backend, may_start: bool = True) -> bool:
        """Loads or builds the backend's article vectors. False if it can't
        answer yet; a remote index is then being built in the background."""
        if b.matrices is not None:
            return True
        if b.building or b.resting_until > self._clock():
            return False
        with b.lock:
            if b.matrices is not None:
                return True
            if b.building:
                return False
            try:
                b.matrices = self._load(b.embedder)
                if b.matrices is None and not b.remote:
                    b.matrices = self._build(b.embedder)
                elif b.matrices is None and may_start:
                    b.building = True
                    self._spawn(lambda: self._build_remote(b))
                return b.matrices is not None
            except Exception as e:  # noqa: BLE001
                b.building = False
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
        try:
            self._save(embedder, matrices)
        except OSError as e:
            log.warning("search index not cached: %s (%s)", embedder.name, type(e).__name__)
        return matrices

    def _build_remote(self, b: _Backend) -> None:
        """Background job: embeds the missing texts, then makes the index usable."""
        try:
            self._embed_missing(b)
            matrices = self._assemble(b.vectors)
            b.matrices = matrices  # from here on, searches use it
            b.vectors = {}
            log.info("search index ready: %s", b.embedder.name)
            try:
                self._save(b.embedder, matrices)
            except OSError as e:
                log.warning("search index not cached: %s (%s)", b.embedder.name, type(e).__name__)
        except Exception as e:  # noqa: BLE001
            b.resting_until = self._clock() + FAILED_BACKEND_REST_S
            log.warning(
                "search index paused: %s (%s, %d texts done)", b.embedder.name, type(e).__name__, len(b.vectors)
            )
        finally:
            b.building = False

    def _embed_missing(self, b: _Backend) -> None:
        # Chapters and sections repeat across articles: each text is sent once.
        texts = dict.fromkeys(a.get(name) or "" for name, _ in FIELDS for a in self.articles)
        todo = [t for t in texts if t.strip() and t not in b.vectors]
        size = min(INDEX_BATCH, b.budget.limit)
        failures = 0
        while todo:
            batch = todo[:size]
            b.budget.take(len(batch))  # retries count too
            try:
                m = _normalize(np.asarray(b.embedder.encode_once(batch), dtype=np.float32))
            except Exception as e:  # noqa: BLE001
                failures += 1
                reason = e if isinstance(e, EmbedError) else type(e).__name__
                log.warning("index batch failed: %s (%s, try %d)", b.embedder.name, reason, failures)
                if not getattr(e, "retryable", False) or failures >= INDEX_MAX_FAILURES:
                    raise
                self._sleep(INDEX_RETRY_WAIT_S)
                continue
            if m.ndim != 2 or m.shape[0] != len(batch):
                raise ValueError("embedder returned the wrong shape")
            if b.vectors and m.shape[1] != len(next(iter(b.vectors.values()))):
                b.vectors = {}  # the model changed under the same name: start over
                raise ValueError("vectors of different sizes")
            failures = 0
            b.vectors.update(zip(batch, m))
            todo = todo[size:]

    def _assemble(self, vectors: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        empty = np.zeros_like(next(iter(vectors.values())))  # empty fields score 0
        return {
            name: np.stack([vectors.get(a.get(name) or "", empty) for a in self.articles]) for name, _ in FIELDS
        }

    def _save(self, embedder: Embedder, matrices: dict[str, np.ndarray]) -> None:
        path = self._path(embedder)
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.stem + ".tmp.npz")
            np.savez(tmp, model=np.array(embedder.name), **matrices)
            os.replace(tmp, path)  # never leave a half-written cache

    def search(self, query: str, top_k: int = 3) -> list[tuple[dict, float]]:
        last_error: Exception | None = None
        for b in self._usable():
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
            weights, options = scoring_profile(b.embedder.name)
            for (name, _), weight in zip(FIELDS, weights):
                if weight:
                    scores += weight * (matrices[name] @ q)
            if weights[-1]:
                scores += weights[-1] * self.keywords[tuple(sorted(options.items()))].scores(query)
            # An explicit citation takes precedence over semantic similarity.
            question = fold(query)
            order = np.argsort(-scores, kind="stable").tolist()
            cited = {i for label, i in self.citations.items() if label in question}
            # Keep archived provisions accessible by citation, out of general answers.
            order = [i for i in order if i not in self.repealed or i in cited]
            if cited:
                order.sort(key=lambda i: i not in cited)
            else:
                preferred = self.exact_text.get(question.strip()) or self._subject_matches(question)
                if preferred:
                    order.sort(key=lambda i: i not in preferred)
            order = order[:top_k]
            self.last_backend = b.embedder.name
            return [(self.articles[i], float(scores[i])) for i in order]
        raise RuntimeError("no embedder could answer") from last_error

    def _subject_matches(self, question: str) -> set[int]:
        """Prefer the provision defining the subject for narrow definition questions."""
        subject = re.sub(r"^(?:من هو|ما هو|ما هي|ما تعريف|عرف|كيف نعرف|شنوه|شنو)\s+", "",
                         question.strip(" ؟?."))
        if subject != question.strip(" ؟?."):
            matches = self.definitions.get(subject.removeprefix("ال")) or self.definitions.get(subject)
            if matches:
                return matches
            for term, rows in self.definitions.items():
                if subject.startswith(term + " و"):
                    return rows
        # Shareholder counts are often in the definition of the company form.
        # A provision for a different legal form can contain the same numbers.
        if ("مساهم" in question and re.search(r"كم |قداش|عدد|الحد الادني", question)
                and not re.search(r"نصاب|جلسه|تصويت|حضور", question)):
            for term, rows in self.definitions.items():
                if term.startswith(("الشركه ", "شركه ")) and term.removeprefix("ال") in question:
                    return {i for i in rows if "مساهم" in self.leads[i]}
        if "رقم معاملات" in question or "رقم المعاملات" in question:
            for term, rows in self.definitions.items():
                if term in question:
                    return {i for i in rows if "معاملات" in self.articles[i]["text"]}
        return set()
