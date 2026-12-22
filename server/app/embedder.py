"""Text embeddings: the local multilingual model, free remote APIs as fallbacks,
and a character 3-gram index that works offline and is always last.

Each embedder has a stable name that includes its model. Stored embeddings are
keyed by that name, and a question is always embedded by the same model as the
articles it is compared with (see retrieval.py).
"""
import hashlib
import logging
import re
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

    def __init__(self, message: str = "", retryable: bool = False):
        self.retryable = retryable
        super().__init__(message)


class TextBudget:
    """Allows at most `limit` texts in any minute; take() waits for room.

    The window is a second longer than a minute because requests don't all take
    the same time to reach the provider.
    """

    WINDOW_S = 61.0

    def __init__(self, limit: int, clock: Callable[[], float], sleep: Callable[[float], None]):
        self.limit = max(1, limit)
        self._clock = clock
        self._sleep = sleep
        self._sent: deque[tuple[float, int]] = deque()

    def take(self, n: int) -> None:
        if n > self.limit:
            raise ValueError("more texts than the limit allows")
        while True:
            now = self._clock()
            while self._sent and now - self._sent[0][0] >= self.WINDOW_S:
                self._sent.popleft()
            if sum(count for _, count in self._sent) + n <= self.limit:
                self._sent.append((now, n))
                return
            self._sleep(max(0.01, self._sent[0][0] + self.WINDOW_S - now))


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

    def encode(self, texts: list[str]) -> np.ndarray:
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer  # heavy import

                self._model = SentenceTransformer(self.name)
            except Exception as e:  # noqa: BLE001 (any load failure skips this embedder)
                raise EmbedError(f"local model unavailable: {type(e).__name__}") from None
        # Repeated chapter descriptions only need to be encoded once.
        unique = list(dict.fromkeys(texts))
        vectors = self._model.encode(unique, convert_to_numpy=True, show_progress_bar=False)
        by_text = dict(zip(unique, vectors, strict=True))
        return np.asarray([by_text[t] for t in texts])


class RemoteEmbedder:
    """An OpenAI-compatible /embeddings endpoint (Gemini, OpenRouter...).

    encode() is for questions: it sends texts in batches, retries 429 and 5xx
    with backoff, and raises EmbedError when it gives up. The article index is
    built with encode_once(), one request per call, so that retrieval.py can
    count every try against the provider's limit. Never logs text.
    """

    remote = True

    def __init__(
        self,
        route: Route,
        batch_size: int = 64,
        timeout_s: float = 20,
        retries: int = 2,
        sleep: Callable[[float], None] = time.sleep,
        session: requests.Session | None = None,
    ):
        self.route = route
        self.name = f"{route.provider}:{route.model}"
        self.batch_size = batch_size
        self.timeout_s = timeout_s
        self.retries = retries
        self._sleep = sleep
        self._http = session or requests

    def encode(self, texts: list[str]) -> np.ndarray:
        rows: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            # The APIs refuse empty strings; empty fields score 0 anyway.
            batch = [t if t.strip() else " " for t in texts[start : start + self.batch_size]]
            rows.extend(self._call(batch))
        return np.asarray(rows, dtype=np.float32)

    def encode_once(self, texts: list[str]) -> np.ndarray:
        """One request, no retry. EmbedError.retryable tells if trying later can help."""
        return np.asarray(self._request(texts), dtype=np.float32)

    def _call(self, batch: list[str]) -> list[list[float]]:
        attempt = 0
        while True:
            try:
                return self._request(batch)
            except EmbedError as e:
                if not e.retryable or attempt >= self.retries:
                    log.warning("embedding failed: %s %s", self.name, e)
                    raise
            self._sleep(min(4.0, 0.5 * 2**attempt))
            attempt += 1

    def _request(self, batch: list[str]) -> list[list[float]]:
        url = self.route.base_url.rstrip("/") + "/embeddings"
        headers = {"Authorization": f"Bearer {self.route.api_key}", **dict(self.route.headers)}
        try:
            r = self._http.post(
                url, headers=headers, json={"model": self.route.model, "input": batch}, timeout=self.timeout_s
            )
        except requests.RequestException as e:
            raise EmbedError(type(e).__name__, retryable=True) from None
        if r.status_code != 200:
            # Bad key, unknown model...: retrying won't help.
            raise EmbedError(f"status {r.status_code}", retryable=r.status_code in (429, 500, 502, 503, 504))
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
