"""Text embeddings: free remote APIs (Gemini first), the local multilingual model,
and a character 3-gram index that works offline and is always last.

Each embedder has a stable name that includes its model. Stored embeddings are
keyed by that name, and a question is always embedded by the same model as the
articles it is compared with (see retrieval.py).
"""
import hashlib
import logging
import queue
import re
import threading
import time
from collections import deque
from collections.abc import Callable
from typing import Protocol

import numpy as np
import requests

from .providers import Route

log = logging.getLogger("legal_chatbot.embed")


class EmbedError(Exception):
    """An embedding call failed. The message never contains the key or any text."""

    def __init__(self, message: str = "", retryable: bool = False, status: int | None = None):
        self.retryable = retryable
        self.status = status  # HTTP status, if the provider answered
        super().__init__(message)


class OverBudget(EmbedError):
    """Not sent: it would have passed the provider's limit for this minute."""


class TextBudget:
    """Allows at most `limit` texts in any minute, index building and questions
    together.

    Index building uses take(), which waits for room and leaves a few texts for
    questions. A question uses try_take(), which never waits.

    The window is a second longer than a minute because requests don't all take
    the same time to reach the provider.
    """

    WINDOW_S = 61.0

    def __init__(
        self,
        limit: int,
        clock: Callable[[], float],
        sleep: Callable[[float], None],
        index_limit: int | None = None,
    ):
        self.limit = max(1, limit)
        self.index_limit = min(self.limit, max(1, index_limit or self.limit))
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._sent: deque[tuple[float, int]] = deque()

    def _wait_s(self, n: int, limit: int) -> float:
        """0 after counting n texts as sent, or how long until there may be room."""
        with self._lock:
            now = self._clock()
            while self._sent and now - self._sent[0][0] >= self.WINDOW_S:
                self._sent.popleft()
            if sum(count for _, count in self._sent) + n <= limit:
                self._sent.append((now, n))
                return 0.0
            return max(0.01, self._sent[0][0] + self.WINDOW_S - now) if self._sent else self.WINDOW_S

    def take(self, n: int) -> None:
        if n > self.index_limit:
            raise ValueError("more texts than the limit allows")
        while wait := self._wait_s(n, self.index_limit):
            self._sleep(wait)

    def try_take(self, n: int) -> bool:
        return self._wait_s(n, self.limit) == 0


class Embedder(Protocol):
    name: str

    def encode(self, texts: list[str]) -> np.ndarray: ...


class SentenceTransformerEmbedder:
    """paraphrase-multilingual-mpnet-base-v2 (768 dims, CPU). Loaded on first use,
    so a missing download or a missing torch only skips this embedder."""

    remote = False

    def __init__(self, model_name: str):
        self.name = model_name
        self._model = None

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer  # heavy import

                self._model = SentenceTransformer(self.name)
            except Exception as e:  # noqa: BLE001 (any load failure skips this embedder)
                raise EmbedError(f"local model unavailable: {type(e).__name__}") from None

    def encode(self, texts: list[str]) -> np.ndarray:
        self.load()
        # Repeated chapter descriptions only need to be encoded once.
        unique = list(dict.fromkeys(texts))
        vectors = self._model.encode(unique, convert_to_numpy=True, show_progress_bar=False)
        by_text = dict(zip(unique, vectors, strict=True))
        return np.asarray([by_text[t] for t in texts])


class RemoteEmbedder:
    """An OpenAI-compatible /embeddings endpoint (Gemini, OpenRouter...).

    encode() is for questions: someone is waiting, so it gives up after
    question_timeout_s in all, retries once at most (network errors and 5xx) and
    not at all on a 429. The article index is built with encode_once(), one
    request with its own longer timeout, so that retrieval.py can pace and resume
    it. Never logs text.
    """

    remote = True

    def __init__(
        self,
        route: Route,
        batch_size: int = 64,
        timeout_s: float = 20,
        question_timeout_s: float = 4,
        retries: int = 1,
        sleep: Callable[[float], None] = time.sleep,
        session: requests.Session | None = None,
    ):
        self.route = route
        self.name = f"{route.provider}:{route.model}"
        self.batch_size = batch_size
        self.timeout_s = timeout_s
        self.question_timeout_s = question_timeout_s
        self.retries = retries
        self._sleep = sleep
        self._http = session or requests

    def encode(self, texts: list[str], allow: Callable[[int], bool] = lambda n: True) -> np.ndarray:
        """`allow` is asked before each request, retries included, whether that
        many texts may still be sent now."""
        deadline = time.monotonic() + self.question_timeout_s
        done: queue.Queue = queue.Queue(1)

        def work() -> None:
            try:
                rows: list[list[float]] = []
                for start in range(0, len(texts), self.batch_size):
                    # The APIs refuse empty strings; empty fields score 0 anyway.
                    batch = [t if t.strip() else " " for t in texts[start : start + self.batch_size]]
                    rows.extend(self._call(batch, allow, deadline))
                done.put(rows)
            except Exception as e:  # noqa: BLE001 (raised again below)
                done.put(e)

        # In a thread because the HTTP timeouts bound each read, not the whole
        # request: a server that sends one byte a second would never time out.
        threading.Thread(target=work, name="embed-question", daemon=True).start()
        try:
            result = done.get(timeout=self.question_timeout_s)
        except queue.Empty:
            result = EmbedError("timeout", retryable=True)
        if isinstance(result, Exception):
            if isinstance(result, EmbedError) and not isinstance(result, OverBudget):
                log.warning("embedding failed: %s %s", self.name, result)
            raise result
        return np.asarray(result, dtype=np.float32)

    def encode_once(self, texts: list[str]) -> np.ndarray:
        """One request, no retry. EmbedError.retryable tells if trying later can help."""
        return np.asarray(self._request(texts, self.timeout_s), dtype=np.float32)

    def _call(self, batch: list[str], allow: Callable[[int], bool], deadline: float) -> list[list[float]]:
        attempt = 0
        while True:
            if not allow(len(batch)):
                raise OverBudget("limit for this minute used up")
            try:
                return self._request(batch, max(0.1, deadline - time.monotonic()))
            except EmbedError as e:
                pause = 0.3
                if (
                    not e.retryable
                    or e.status == 429
                    or attempt >= self.retries
                    or time.monotonic() + pause >= deadline
                ):
                    raise
            self._sleep(pause)
            attempt += 1

    def _request(self, batch: list[str], timeout_s: float) -> list[list[float]]:
        url = self.route.base_url.rstrip("/") + "/embeddings"
        headers = {"Authorization": f"Bearer {self.route.api_key}", **dict(self.route.headers)}
        try:
            r = self._http.post(
                url, headers=headers, json={"model": self.route.model, "input": batch}, timeout=timeout_s
            )
        except requests.RequestException as e:
            raise EmbedError(type(e).__name__, retryable=True) from None
        if r.status_code != 200:
            # Bad key, unknown model...: retrying won't help.
            raise EmbedError(
                f"status {r.status_code}",
                retryable=r.status_code in (429, 500, 502, 503, 504),
                status=r.status_code,
            )
        try:
            data = sorted(r.json()["data"], key=lambda d: d.get("index", 0))
            rows = [d["embedding"] for d in data]
        except (ValueError, KeyError, TypeError, AttributeError):
            raise EmbedError("bad response") from None
        if len(rows) != len(batch):
            raise EmbedError("wrong number of vectors")
        return rows


_ARABIC_MARKS = re.compile(r"[\u064B-\u0652\u0670\u0640]")


def _fold(text: str) -> str:
    text = _ARABIC_MARKS.sub("", text)
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه")):
        text = text.replace(a, b)
    return text.lower()


class HashEmbedder:
    """Character 3-gram hashing (512 dims). For tests and CI only: no download."""

    name = "hash-3gram-512"
    remote = False

    def __init__(self, dims: int = 512):
        self.dims = dims

    def encode(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dims), dtype=np.float32)
        for row, text in enumerate(texts):
            t = f" {_fold(text or '')} "
            for i in range(len(t) - 2):
                h = int.from_bytes(hashlib.md5(t[i : i + 3].encode()).digest()[:4], "little")
                out[row, h % self.dims] += 1.0
        return out
