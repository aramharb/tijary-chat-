"""Weighted cosine retrieval over three fields of each article.

Score = 0.45 legal text + 0.20 chapter explanation + 0.00 section explanation
(cosines) + 0.35 keyword match (BM25 on character 3-grams of the text and its
chapter and section titles, keyword.py). Tuned on 500 test questions with
tool/tune_weights.py (the web app used 0.60 / 0.25 / 0.15 with no keywords);
rerun it after changing the data or the model.

Long texts are also cut into parts of about 600 characters for the meaning search
only (split_text); an article's text score is half its whole text, half its best
part (text_score). Callers always get whole articles, each one once.

search() returns the closest articles. search_for_chat() also searches with the
previous question, so that "and for an SARL?" keeps its topic, and adds the
articles next to the strongest ones.

Several embedders can back the search, in order (Gemini, the local model,
another free remote API, then the offline 3-gram index). Each one has its own article vectors,
cached on disk under a key made of its model name and a hash of the split texts, so
a question is only ever compared with vectors from the same model. A backend
builds its vectors the first time it is needed; when it fails (no model
download, API down, quota), the search moves to the next one.

A remote index is built in the background, slowly enough for the provider's
free limit, while the next backend answers. Finished batches are saved to disk
as they arrive: if the build stops halfway (daily limit, server restart), the
next question after a pause resumes it, and when laws are added only the new
texts are sent.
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

from .embedder import EmbedError, Embedder, OverBudget, TextBudget
from .keyword import KeywordIndex

log = logging.getLogger("legal_chatbot.retrieval")

FIELDS = (("text", 0.45), ("chapterExplanation", 0.20), ("sectionExplanation", 0.0))
# Keyword (BM25) score added to the cosines; see keyword.py.
KEYWORD_WEIGHT = 0.35
KEYWORD = {"ngram": 3, "titles": True}
SPLIT_FIELDS = ("text",)
PART_CHARS = 600
# A text this much longer than a part stays whole, so no part is a tiny leftover.
PART_SLACK = 150
# Chat: the best articles plus their neighbours, up to these limits.
MAX_CHAT_ARTICLES = 10
MAX_CHAT_CHARS = 7000
# Follow-ups: how much "previous question + latest one" counts (merge_follow_up).
SHORT_QUESTION_WORDS = 7
SHORT_WEIGHT = 0.5
LONG_WEIGHT = 0.2
FAILED_BACKEND_REST_S = 120.0
# Building a remote index: small batches fill the per-minute limit evenly and
# lose little when one fails.
INDEX_BATCH = 30
EMBED_LIMIT_PER_MINUTE = 100  # texts, index and questions together (Gemini's free tier)
QUESTION_RESERVE = 10  # texts a minute that index building leaves for questions
INDEX_RETRY_WAIT_S = 60.0
INDEX_MAX_FAILURES = 5  # in a row, then rest and resume at a later question


_SENTENCE_END = re.compile(r"\n+|(?<=[.؟?!؛;])\s+")
_CLAUSE_END = re.compile(r"(?<=[،,:])\s+")
_SPACE = re.compile(r"\s+")


def split_text(text: str, size: int = PART_CHARS, slack: int = PART_SLACK) -> list[str]:
    """The text in parts of at most `size` characters (the last one may use the
    slack), cut at a line or sentence end, else after a comma, else at a space."""
    text = text.strip()
    parts = []
    while len(text) > size + slack:
        cut = None
        for pattern in (_SENTENCE_END, _CLAUSE_END, _SPACE):
            # Not too early: a very short part says little on its own.
            cut = max((m.start() for m in pattern.finditer(text, 0, size + 1) if m.start() >= size // 4), default=None)
            if cut is not None:
                break
        cut = size if cut is None else cut
        parts.append(text[:cut].strip())
        text = text[cut:].strip()
    return [*parts, text]


def field_parts(article: dict, name: str, split: bool = True) -> list[str]:
    """What is embedded for one field of an article: the whole text, then its
    parts if it is long."""
    text = article.get(name) or ""
    parts = split_text(text) if split and name in SPLIT_FIELDS else []
    return [text, *parts] if len(parts) > 1 else [text]


def text_score(similarities: np.ndarray, starts: np.ndarray) -> np.ndarray:
    """One score per article (last axis): the mean of its whole text and of its
    best part. The best part alone ranked everyday questions worse, because long
    articles get more chances to match; parts of 400 characters did too."""
    return (similarities[..., starts] + np.maximum.reduceat(similarities, starts, axis=-1)) / 2


def follow_up_text(previous: str, question: str) -> str:
    """What is searched, besides the question itself, to keep the topic."""
    return f"{previous}\n{question}"


def merge_follow_up(latest: np.ndarray, combined: np.ndarray, question: str) -> np.ndarray:
    """Weighted mean of the scores of the latest question and of "previous
    question + latest one". A short question ("and for an SARL?") leans on the
    previous one; a longer one mostly stands on its own, so that a new topic is
    not mixed with the old one. Chosen with tool/score_search.py."""
    weight = SHORT_WEIGHT if len(question.split()) <= SHORT_QUESTION_WORDS else LONG_WEIGHT
    return (1 - weight) * latest + weight * combined


def _place(article: dict) -> tuple:
    return article.get("law"), article.get("chapter"), article.get("section")


def add_neighbours(
    articles: list[dict], best: list[int], max_articles: int = MAX_CHAT_ARTICLES, max_chars: int = MAX_CHAT_CHARS
) -> list[int]:
    """`best` (positions, strongest first), then the articles just before and
    after them in the same law, chapter and section, while they fit."""
    out = list(best)
    chars = sum(len(articles[i]["text"]) for i in out)
    for i in best:
        for n in (i + 1, i - 1):
            if len(out) >= max_articles:
                return out
            if n in out or not 0 <= n < len(articles) or _place(articles[n]) != _place(articles[i]):
                continue
            if chars + len(articles[n]["text"]) <= max_chars:
                out.append(n)
                chars += len(articles[n]["text"])
    return out


def _normalize(m: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(m, axis=-1, keepdims=True)
    return np.divide(m, norms, out=np.zeros_like(m, dtype=np.float32), where=norms > 0)


def _text_key(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _write_npz(path: Path, **arrays: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.stem + ".tmp.npz")
    np.savez(tmp, **arrays)
    os.replace(tmp, path)  # never leave a half-written file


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
        self.cache_dir = cache_dir
        self._clock = clock
        self._sleep = sleep
        self._spawn = spawn
        if not isinstance(embedders, (list, tuple)):
            embedders = [embedders]
        if not embedders:
            raise ValueError("at least one embedder is needed")
        # A higher setting means a paid tier with a higher limit.
        limit = max(EMBED_LIMIT_PER_MINUTE, texts_per_minute)
        index_limit = min(texts_per_minute, limit - QUESTION_RESERVE)
        self._backends = [_Backend(e, TextBudget(limit, clock, sleep, index_limit)) for e in embedders]
        # Per field: the texts to embed, and where each article's parts start.
        self._parts: dict[str, list[str]] = {}
        self._starts: dict[str, np.ndarray] = {}
        for name, _ in FIELDS:
            parts = [field_parts(a, name) for a in articles]
            self._parts[name] = [p for ps in parts for p in ps]
            self._starts[name] = np.cumsum([0] + [len(ps) for ps in parts[:-1]])
        # Made of the split texts: new data or a new splitting rule rebuilds the index.
        layout = [[a["id"] for a in articles], self._parts, {n: s.tolist() for n, s in self._starts.items()}]
        self._data_hash = hashlib.sha256(json.dumps(layout, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        self.keywords = KeywordIndex(articles, **KEYWORD)
        self.last_backend: str | None = None
        if warm:
            # Build the first backend that works now, so the first question is fast.
            next(self._usable(), None)
            # And the first local one, which must be ready to step in when a
            # remote one is slow, limited or still building its index.
            next((b for b in self._backends if not b.remote and self._ensure(b)), None)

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

    def _progress_path(self, embedder: Embedder) -> Path | None:
        """Vectors by text, for one model whatever the data: see _load_progress."""
        name = hashlib.sha256(embedder.name.encode()).hexdigest()[:16]
        return self.cache_dir / f"texts-{name}.npz" if self.cache_dir else None

    def _load_progress(self, embedder: Embedder, texts: list[str]) -> dict[str, np.ndarray]:
        """The vectors already received for these texts, before a restart or a
        change of the law data."""
        path = self._progress_path(embedder)
        if not path or not path.exists():
            return {}
        try:
            with np.load(path, allow_pickle=False) as z:
                if str(z["model"]) != embedder.name:
                    return {}
                rows = dict(zip(z["keys"].tolist(), z["vectors"], strict=True))
        except Exception:  # noqa: BLE001
            return {}  # a damaged file only means sending the texts again
        return {t: rows[k] for t in texts if (k := _text_key(t)) in rows}

    def _save_progress(self, embedder: Embedder, vectors: dict[str, np.ndarray]) -> None:
        path = self._progress_path(embedder)
        if not path:
            return
        try:
            _write_npz(
                path,
                model=np.array(embedder.name),
                keys=np.array([_text_key(t) for t in vectors]),
                vectors=np.stack(list(vectors.values())),
            )
        except OSError as e:
            log.warning("index progress not saved: %s (%s)", embedder.name, type(e).__name__)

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
                matrices = self._load(b.embedder)
                if matrices is None and not b.remote:
                    matrices = self._build(b.embedder)
                elif not b.remote and hasattr(b.embedder, "load"):
                    # The vectors came from the disk: load the model now too, not
                    # during a question that has already waited for a remote API.
                    b.embedder.load()
                b.matrices = matrices
                if matrices is None and may_start:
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
        if any(m.shape[0] != len(self._parts[name]) for name, m in matrices.items()):
            return None
        return matrices

    def _build(self, embedder: Embedder) -> dict[str, np.ndarray]:
        matrices = {}
        for name, _ in FIELDS:
            texts = self._parts[name]
            m = _normalize(np.asarray(embedder.encode(texts), dtype=np.float32))
            if m.ndim != 2 or m.shape[0] != len(texts):
                raise ValueError("embedder returned the wrong shape")
            # Empty fields score 0, as in the web app.
            m[[i for i, t in enumerate(texts) if not t.strip()]] = 0.0
            matrices[name] = m
        self._save(embedder, matrices)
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
        texts = dict.fromkeys(t for name, _ in FIELDS for t in self._parts[name])
        if not b.vectors:
            b.vectors = self._load_progress(b.embedder, list(texts))
        todo = [t for t in texts if t.strip() and t not in b.vectors]
        size = min(INDEX_BATCH, b.budget.index_limit)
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
                if path := self._progress_path(b.embedder):
                    path.unlink(missing_ok=True)
                raise ValueError("vectors of different sizes")
            failures = 0
            b.vectors.update(zip(batch, m))
            self._save_progress(b.embedder, b.vectors)
            todo = todo[size:]

    def _assemble(self, vectors: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        empty = np.zeros_like(next(iter(vectors.values())))  # empty fields score 0
        return {name: np.stack([vectors.get(t, empty) for t in self._parts[name]]) for name, _ in FIELDS}

    def _save(self, embedder: Embedder, matrices: dict[str, np.ndarray]) -> None:
        path = self._path(embedder)
        if path:
            _write_npz(path, model=np.array(embedder.name), **matrices)

    def search(self, query: str, top_k: int = 5) -> list[tuple[dict, float]]:
        """The closest articles, best first."""
        scores = self._scores([query])[0]
        return self._pick(scores, self._top(scores, top_k))

    def search_for_chat(
        self,
        question: str,
        previous: str | None = None,
        top_k: int = 5,
        max_articles: int = MAX_CHAT_ARTICLES,
        max_chars: int = MAX_CHAT_CHARS,
    ) -> list[tuple[dict, float]]:
        """The articles to answer from: the closest ones, then their neighbours.
        `previous` is the user's question before this one, if any."""
        if previous and previous != question:
            latest, combined = self._scores([question, follow_up_text(previous, question)])
            scores = merge_follow_up(latest, combined, question)
        else:
            scores = self._scores([question])[0]
        return self._pick(scores, add_neighbours(self.articles, self._top(scores, top_k), max_articles, max_chars))

    @staticmethod
    def _top(scores: np.ndarray, top_k: int) -> list[int]:
        return [int(i) for i in np.argsort(-scores, kind="stable")[:top_k]]

    def _pick(self, scores: np.ndarray, positions: list[int]) -> list[tuple[dict, float]]:
        return [(self.articles[i], float(scores[i])) for i in positions]

    def _scores(self, queries: list[str]) -> np.ndarray:
        """(queries x articles) scores, all queries embedded in one request."""
        last_error: Exception | None = None
        for b in self._usable():
            try:
                if b.remote:
                    vectors = b.embedder.encode(queries, allow=b.budget.try_take)
                else:
                    vectors = b.embedder.encode(queries)
                q = _normalize(np.asarray(vectors, dtype=np.float32))
                matrices = b.matrices
                if q.shape != (len(queries), matrices["text"].shape[1]):
                    raise ValueError("query and article vectors differ in size")
            except OverBudget as e:  # nothing wrong with the backend: only this question skips it
                last_error = e
                log.info("search skipped %s (its limit for this minute is used up)", b.embedder.name)
                continue
            except Exception as e:  # noqa: BLE001
                last_error = e
                b.resting_until = self._clock() + FAILED_BACKEND_REST_S
                log.warning("search fell back from %s (%s)", b.embedder.name, type(e).__name__)
                continue
            scores = np.zeros((len(queries), len(self.articles)), dtype=np.float32)
            for name, weight in FIELDS:
                scores += weight * text_score(q @ matrices[name].T, self._starts[name])
            if KEYWORD_WEIGHT:
                scores += KEYWORD_WEIGHT * np.stack([self.keywords.scores(query) for query in queries])
            self.last_backend = b.embedder.name
            return scores
        raise RuntimeError("no embedder could answer") from last_error
