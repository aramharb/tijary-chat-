"""Text embeddings: the real multilingual model, or a light fake for tests."""
import hashlib
import re
from typing import Protocol

import numpy as np


class Embedder(Protocol):
    name: str

    def encode(self, texts: list[str]) -> np.ndarray: ...


class SentenceTransformerEmbedder:
    """paraphrase-multilingual-mpnet-base-v2 (768 dims, CPU). Loaded once."""

    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer  # heavy import

        self.name = model_name
        self._model = SentenceTransformer(model_name)

    def encode(self, texts: list[str]) -> np.ndarray:
        return self._model.encode(texts, convert_to_numpy=True, show_progress_bar=False)


_ARABIC_MARKS = re.compile(r"[\u064B-\u0652\u0670\u0640]")


def _fold(text: str) -> str:
    text = _ARABIC_MARKS.sub("", text)
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه")):
        text = text.replace(a, b)
    return text.lower()


class HashEmbedder:
    """Character 3-gram hashing (512 dims). For tests and CI only: no download."""

    name = "hash-3gram-512"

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
