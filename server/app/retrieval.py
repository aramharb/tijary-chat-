"""Weighted cosine retrieval over three fields of each article.

Each backend uses its own cosine weights and BM25 settings (scoring_profile). The
fields stored in the cache stay the same when the ranking profile changes. The two
large texts, the Commercial Code and the licences, rank lower when the question is not
about them (_Subjects), unless it is closest to example questions on them (examples.py).
After the scores, _order() puts cited articles and definitions
first and leaves out repealed ones.

For the remote models, long texts are also cut into parts of about 600 characters for
the meaning search only (split_text); an article's text score is half its whole text, half its best
part (text_score). Callers always get whole articles, each one once.

search() returns the closest articles. search_for_chat() also searches with the
previous question, so that "and for an SARL?" keeps its topic, and adds the
articles next to the strongest ones.

Several embedders can back the search, in order (Gemini, the local model,
another free remote API, then the offline 3-gram index). Each one has its own article vectors,
cached on disk under a key made of its model name and a hash of the data, so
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
from collections import Counter, OrderedDict
from collections.abc import Callable, Collection, Iterator
from pathlib import Path

import numpy as np

from .config import EMBEDDING_MODEL
from .embedder import EmbedError, Embedder, HashEmbedder, OverBudget, TextBudget
from .examples import LIMITS, Examples, Judgement, Limits
from .glossary import expand
from .keyword import KeywordIndex, fold, tokens
from .relevance import COMMERCIAL_CODE, LICENCES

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
# How much the reworded question counts next to the question as asked. Chosen on the
# questions of data/eval/dev-*.json; the default, for the remote models, was not measured.
REWORDED_WEIGHT = {EMBEDDING_MODEL: 0.65, HashEmbedder.name: 0.8}
REWORDED_WEIGHT_DEFAULT = 0.5
# With a reworded question, the closest articles to the question as asked that are always
# sent, and what the articles of the law named by the AI gain.
KEPT_FROM_QUESTION = 2
LAW_BONUS = 0.1
FAILED_BACKEND_REST_S = 120.0
# Building a remote index: small batches fill the per-minute limit evenly and
# lose little when one fails.
INDEX_BATCH = 30
EMBED_LIMIT_PER_MINUTE = 100  # texts, index and questions together (Gemini's free tier)
QUESTION_RESERVE = 10  # texts a minute that index building leaves for questions
INDEX_RETRY_WAIT_S = 60.0
INDEX_MAX_FAILURES = 5  # in a row, then rest and resume at a later question


# Taken off the score of a Commercial Code article or a licence when the question is
# about neither, less the lift of examples.py. Chosen on the train questions of data/eval/questions.json.
OFF_SUBJECT = 0.2
COMMERCIAL_LAW = "المجلة التجارية"
LICENCE_LABEL = "النشاط عدد"  # articles of the annexes of decree 2018-417
# Words that say a licence is for doing something, not what it is about.
_LICENCE_FORM = frozenset(tokens(
    "ترخيص تراخيص رخصة رخص الموافقة المسبقة النهائية المبدئية مسبق إسناد شهادة بطاقة قرار مصادقة نشاط أنشطة "
    "ممارسة تعاطي إحداث فتح استغلال إنجاز إنشاء بعث تكوين القيام متعلقة"
))


QUESTION_CACHE = 64  # question vectors kept in memory, for the local models


class _Subjects:
    """Which articles a question cannot be about: the Commercial Code when it names
    none of its subjects, and a licence when it neither asks about licences nor uses a
    word of that licence's title that is rare in the other laws ("صيدلية")."""

    RARE = 0.02  # share of the other articles that use the word

    def __init__(self, articles: list[dict]):
        self.size = len(articles)
        self.code = np.array([a.get("law") == COMMERCIAL_LAW for a in articles], dtype=bool)
        self.licence = np.array([(a.get("article") or "").startswith(LICENCE_LABEL) for a in articles], dtype=bool)
        self.added = self.code | self.licence
        self.others = np.flatnonzero(~self.added)
        uses = Counter(t for i in self.others for t in set(tokens(articles[i].get("text") or "")))
        self.by_word: dict[str, list[int]] = {}
        for i in np.flatnonzero(self.licence):
            title = set(tokens(articles[i]["text"].split("\n")[0])) - _LICENCE_FORM
            for word in title:
                if uses[word] <= self.RARE * len(self.others):
                    self.by_word.setdefault(word, []).append(int(i))

    def off(self, query: str) -> np.ndarray:
        """True for each article the question is not about."""
        out = np.zeros(self.size, dtype=bool)
        if not self.added.any():
            return out
        text = fold(query)
        if not COMMERCIAL_CODE.search(text):
            out |= self.code
        if not LICENCES.search(text):
            out |= self.licence
            named = [i for t in set(tokens(expand(query))) for i in self.by_word.get(t, ())]
            out[named] = False
        return out


def scoring_profile(model: str):
    """Return weights in cache field order, then BM25, and the keyword options."""
    if model == EMBEDDING_MODEL:
        return (0.60, 0.0, 0.10, 0.30), {"ngram": 4, "titles": True, "b": 0.85}
    if model == HashEmbedder.name:
        return (0.30, 0.30, 0.0, 0.40), {"ngram": 3, "titles": True, "b": 0.85}
    # Retain the previous mix for unbenchmarked remote embedding models.
    return tuple(w for _, w in FIELDS) + (KEYWORD_WEIGHT,), KEYWORD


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
    articles: list[dict],
    best: list[int],
    max_articles: int = MAX_CHAT_ARTICLES,
    max_chars: int = MAX_CHAT_CHARS,
    skip: Collection[int] = (),
) -> list[int]:
    """`best` (positions, strongest first), then the articles just before and
    after them in the same law, chapter and section, while they fit. `skip`:
    positions never added (repealed articles)."""
    out = list(best)
    chars = sum(len(articles[i]["text"]) for i in out)
    for i in best:
        for n in (i + 1, i - 1):
            if len(out) >= max_articles:
                return out
            if n in out or n in skip or not 0 <= n < len(articles) or _place(articles[n]) != _place(articles[i]):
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


# Encoded after a failure, to tell a broken model from a question it cannot read.
PLAIN_TEXT = "شركة"


class _Backend:
    def __init__(self, embedder: Embedder, budget: TextBudget, articles: list[dict], split: bool | None):
        self.embedder = embedder
        self.budget = budget
        self.remote = getattr(embedder, "remote", False)
        self.weights, self.keyword_options = scoring_profile(embedder.name)
        # The other models search whole texts, as their profiles were tuned, and
        # keep using the index files that come with the repository.
        self.split = self.remote if split is None else split
        # Per field: the texts to embed, and where each article's parts start.
        self.parts: dict[str, list[str]] = {}
        self.starts: dict[str, np.ndarray] = {}
        for name, _ in FIELDS:
            parts = [field_parts(a, name, self.split) for a in articles]
            self.parts[name] = [p for ps in parts for p in ps]
            self.starts[name] = np.cumsum([0] + [len(ps) for ps in parts[:-1]])
        # New data or a new splitting rule rebuilds the index.
        layout = [[a["id"] for a in articles], self.parts] if self.split else articles
        self.data_hash = hashlib.sha256(json.dumps(layout, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        self.building = False  # a background build is running
        self.vectors: dict[str, np.ndarray] = {}  # finished texts of an unfinished remote index
        self.matrices: dict[str, np.ndarray] | None = None
        self.resting_until = 0.0
        self.lock = threading.Lock()
        self.examples: np.ndarray | None = None  # vectors of the example questions
        self.questions: OrderedDict[str, np.ndarray] = OrderedDict()  # and of the last questions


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
        split: bool | None = None,  # None: only for remote models
    ):
        self.articles = articles
        self.citations = {
            fold(f"{a['article']} من {a['law']}"): i
            for i, a in enumerate(articles) if a.get("law") and a.get("article")
        }
        # A licence label is found in one text only, so it is a citation without the law's name.
        self.citations.update(
            (fold(a["article"]), i) for i, a in enumerate(articles) if (a.get("article") or "").startswith(LICENCE_LABEL)
        )
        self.definitions = {}
        self.exact_text = {}
        self.leads = []
        self.repealed = set()
        for i, article in enumerate(articles):
            if article.get("repealedBy"):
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
        # A higher setting means a paid tier with a higher limit.
        limit = max(EMBED_LIMIT_PER_MINUTE, texts_per_minute)
        index_limit = min(texts_per_minute, limit - QUESTION_RESERVE)
        self._backends = [_Backend(e, TextBudget(limit, clock, sleep, index_limit), articles, split) for e in embedders]
        self.subjects = _Subjects(articles)
        self.laws = np.array([a.get("law") for a in articles], dtype=object)
        self.examples = Examples()
        self.keywords = {}  # word statistics of every article
        self.other_keywords = {}  # and without the Commercial Code and the licences
        for b in self._backends:
            key = tuple(sorted(b.keyword_options.items()))
            if key not in self.keywords:
                self.keywords[key] = KeywordIndex(articles, **b.keyword_options)
                self.other_keywords[key] = KeywordIndex(
                    [articles[i] for i in self.subjects.others], **b.keyword_options
                ) if self.subjects.added.any() else None
        self.last_backend: str | None = None
        if warm:
            # Build the first backend that works now, so the first question is fast.
            next(self._usable(), None)
            # And the vectors of the first local one, which steps in when a remote one
            # is slow, limited or still building its index. Its model is loaded by the
            # first question that needs it, or at startup with PRELOAD_LOCAL=1.
            next((b for b in self._backends if not b.remote and self._ensure(b)), None)
            next(self._judges(), None)  # and of the one that compares questions with the examples

    # Kept for callers that use a single embedder.
    @property
    def embedder(self) -> Embedder:
        return self._backends[0].embedder

    @property
    def names(self) -> list[str]:
        return [b.embedder.name for b in self._backends]

    def ready(self) -> list[str]:
        return [b.embedder.name for b in self._backends if b.matrices is not None]

    def _backend(self, embedder: Embedder) -> _Backend:
        return next(b for b in self._backends if b.embedder is embedder)

    def _key(self, embedder: Embedder) -> str:
        return hashlib.sha256((self._backend(embedder).data_hash + embedder.name).encode()).hexdigest()[:16]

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

    def _rest_if_broken(self, b: _Backend) -> None:
        """After a failed question. A local model rests only if it cannot encode a plain word
        either: otherwise one odd question would take the search away from everyone."""
        if not b.remote and b.matrices is not None:
            try:
                q = np.asarray(b.embedder.encode([PLAIN_TEXT]))
                if q.shape == (1, b.matrices["text"].shape[1]) and np.isfinite(q).all():
                    return
            except Exception:  # noqa: BLE001
                pass
        b.resting_until = self._clock() + FAILED_BACKEND_REST_S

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
        parts = self._backend(embedder).parts
        if any(m.shape[0] != len(parts[name]) for name, m in matrices.items()):
            return None
        return matrices

    def _build(self, embedder: Embedder) -> dict[str, np.ndarray]:
        matrices = {}
        for name, _ in FIELDS:
            texts = self._backend(embedder).parts[name]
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
            matrices = self._assemble(b)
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
        texts = dict.fromkeys(t for name, _ in FIELDS for t in b.parts[name])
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

    @staticmethod
    def _assemble(b: _Backend) -> dict[str, np.ndarray]:
        empty = np.zeros_like(next(iter(b.vectors.values())))  # empty fields score 0
        return {name: np.stack([b.vectors.get(t, empty) for t in b.parts[name]]) for name, _ in FIELDS}

    def _save(self, embedder: Embedder, matrices: dict[str, np.ndarray]) -> None:
        path = self._path(embedder)
        if path:
            _write_npz(path, model=np.array(embedder.name), **matrices)

    def search(self, query: str, top_k: int = 5) -> list[tuple[dict, float]]:
        """The closest articles, best first."""
        scores = self._scores([query])[0]
        return self._pick(scores, self._order(query, scores)[:top_k])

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
        scores, _ = self._chat_scores(question, previous)
        best = self._order(question, scores)[:top_k]
        return self._pick(scores, add_neighbours(self.articles, best, max_articles, max_chars, self.repealed))

    def search_reworded(
        self, question: str, previous: str | None, reworded: str, top_k: int, law: str | None = None
    ) -> list[tuple[dict, float]]:
        """The articles closest to the question and to the same question in the wording
        of the laws (rewording.py), without neighbours. `law`: the one that probably
        answers. The closest ones to the question alone always keep a place, the last
        ones if need be, in case the rewording is wrong."""
        scores, asked = self._chat_scores(question, previous, reworded, law)
        best = self._order(question, scores)
        kept = self._order(question, asked)[:KEPT_FROM_QUESTION]
        room = top_k
        while room and len(set(best[:room]) | set(kept)) > top_k:
            room -= 1
        best = best[:room]
        return self._pick(scores, best + [i for i in kept if i not in best])

    def _chat_scores(
        self, question: str, previous: str | None, reworded: str | None = None, law: str | None = None
    ) -> tuple[np.ndarray, np.ndarray]:
        """The scores to rank by, and those of the question without its rewording."""
        follow_up = bool(previous) and previous != question
        queries = [question]
        if follow_up:
            queries.append(follow_up_text(previous, question))
        if reworded:
            queries.append(reworded)
        rows, backend = self._scores_by(queries, bool(reworded))
        asked = merge_follow_up(rows[0], rows[1], question) if follow_up else rows[0]
        if not reworded:
            return asked, asked
        weight = REWORDED_WEIGHT.get(backend, REWORDED_WEIGHT_DEFAULT)
        scores = (1 - weight) * asked + weight * rows[-1]
        if law:
            scores[self.laws == law] += LAW_BONUS
        return scores, asked

    def _order(self, query: str, scores: np.ndarray) -> list[int]:
        """Positions of the articles, best first."""
        # An explicit citation takes precedence over semantic similarity.
        question = fold(query)
        order = np.argsort(-scores, kind="stable").tolist()
        cited = {i for label, i in self.citations.items() if label in question} - self.repealed
        # Repealed articles stay readable in the app but never support an answer.
        order = [i for i in order if i not in self.repealed]
        if cited:
            order.sort(key=lambda i: i not in cited)
        else:
            preferred = self.exact_text.get(question.strip()) or self._subject_matches(question)
            if preferred:
                order.sort(key=lambda i: i not in preferred)
        return order

    def _pick(self, scores: np.ndarray, positions: list[int]) -> list[tuple[dict, float]]:
        return [(self.articles[i], float(scores[i])) for i in positions]

    def _scores(self, queries: list[str]) -> np.ndarray:
        """(queries x articles) scores, all queries embedded in one request."""
        return self._scores_by(queries)[0]

    def _scores_by(self, queries: list[str], reworded: bool = False) -> tuple[np.ndarray, str]:
        """The scores, and the name of the model that gave them. reworded: the last query
        is the first one in legal wording, so a subject named in either is the subject."""
        last_error: Exception | None = None
        for b in self._usable():
            try:
                q = self._question_vectors(b, queries)
                matrices = b.matrices
                if q.shape != (len(queries), matrices["text"].shape[1]):
                    raise ValueError("query and article vectors differ in size")
            except OverBudget as e:  # nothing wrong with the backend: only this question skips it
                last_error = e
                log.info("search skipped %s (its limit for this minute is used up)", b.embedder.name)
                continue
            except Exception as e:  # noqa: BLE001
                last_error = e
                self._rest_if_broken(b)
                log.warning("search fell back from %s (%s)", b.embedder.name, type(e).__name__)
                continue
            scores = np.zeros((len(queries), len(self.articles)), dtype=np.float32)
            for (name, _), weight in zip(FIELDS, b.weights):
                if weight:
                    scores += weight * text_score(q @ matrices[name].T, b.starts[name])
            if b.weights[-1]:
                scores += b.weights[-1] * np.stack([self._keyword_scores(b, query) for query in queries])
            penalties = self._penalties(queries)
            if reworded:
                penalties = np.minimum(penalties, np.minimum(penalties[0], penalties[-1]))
            scores -= penalties
            self.last_backend = b.embedder.name
            return scores, b.embedder.name
        raise RuntimeError("no embedder could answer") from last_error

    def _question_vectors(self, b: _Backend, queries: list[str]) -> np.ndarray:
        if b.remote:
            return _normalize(np.asarray(b.embedder.encode(queries, allow=b.budget.try_take), dtype=np.float32))
        # The scope check, the penalties and the search ask for the same vectors.
        known = {q: b.questions[q] for q in queries if q in b.questions}
        if missing := [q for q in dict.fromkeys(queries) if q not in known]:
            known.update(zip(missing, _normalize(np.asarray(b.embedder.encode(missing), dtype=np.float32)), strict=True))
            with b.lock:
                b.questions.update((q, known[q]) for q in missing[-QUESTION_CACHE:])
                while len(b.questions) > QUESTION_CACHE:
                    b.questions.popitem(last=False)
        return np.stack([known[q] for q in queries])

    def covers(self, question: str) -> bool:
        """Whether the question is close enough to what the laws answer to be searched."""
        judged = self._judge([question])
        return judged is not None and bool(judged.covered[0])

    def doubtful(self, question: str) -> bool:
        """Whether covers() let the question in, but only just."""
        judged = self._judge([question])
        return judged is not None and bool(judged.doubtful[0])

    def _judges(self) -> Iterator[tuple[_Backend, Limits]]:
        """The local models that can compare a question with the examples: a remote one
        would spend its quota on off-topic questions. A model that only steps in for
        another one is used once it is loaded, so that nobody waits for it."""
        if not self.examples.texts:
            return
        for n, b in enumerate(self._backends):
            limits = LIMITS.get(b.embedder.name)
            if b.remote or limits is None or b.resting_until > self._clock():
                continue
            if (n == 0 or getattr(b.embedder, "loaded", True)) and self._ensure(b):
                yield b, limits

    def _judge(self, queries: list[str]) -> Judgement | None:
        for b, limits in self._judges():
            try:
                q = self._question_vectors(b, queries)
                if b.examples is None:
                    b.examples = self._example_vectors(b.embedder)
                closest = text_score(q @ b.matrices["text"].T, b.starts["text"]).max(axis=1)
                return self.examples.judge(q, b.examples, closest, limits)
            except Exception as e:  # noqa: BLE001
                self._rest_if_broken(b)
                log.warning("examples not compared by %s (%s)", b.embedder.name, type(e).__name__)
        return None

    def _examples_path(self, embedder: Embedder) -> Path | None:
        text = json.dumps([embedder.name, self.examples.texts], ensure_ascii=False)
        key = hashlib.sha256(text.encode()).hexdigest()[:16]
        return self.cache_dir / f"examples-{key}.npz" if self.cache_dir else None

    def _example_vectors(self, embedder: Embedder) -> np.ndarray:
        texts = self.examples.texts
        path = self._examples_path(embedder)
        try:
            if path and path.exists():
                with np.load(path, allow_pickle=False) as z:
                    if len(z["vectors"]) == len(texts):
                        return z["vectors"]
        except Exception:  # noqa: BLE001
            pass  # a damaged file is written again
        vectors = _normalize(np.asarray(embedder.encode(texts), dtype=np.float32))
        try:
            if path:
                _write_npz(path, vectors=vectors)
        except OSError as e:
            log.warning("example vectors not cached: %s (%s)", embedder.name, type(e).__name__)
        return vectors

    def _penalties(self, queries: list[str]) -> np.ndarray:
        """(queries x articles) what the articles on another subject lose."""
        off = np.stack([self.subjects.off(query) for query in queries]).astype(np.float32)
        if off.any() and (judged := self._judge(queries)) is not None:
            for rows, lift in zip((self.subjects.code, self.subjects.licence), judged.lift.T, strict=True):
                off[:, rows] *= 1 - lift[:, None]
        return OFF_SUBJECT * off

    def _keyword_scores(self, b: _Backend, query: str) -> np.ndarray:
        """BM25 of every article. The other laws keep their own word statistics, as
        before the Commercial Code and the licences were added: a word that is rare in
        them may be common in the licences, which would hide the article that uses it."""
        key = tuple(sorted(b.keyword_options.items()))
        scores = self.keywords[key].scores(query)
        if self.other_keywords[key] is not None:
            scores[self.subjects.others] = self.other_keywords[key].scores(query)
        return scores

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
