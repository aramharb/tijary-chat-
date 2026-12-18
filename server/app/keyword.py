"""Keyword matching (BM25) over the articles, added to the embedding score.

Free and offline. Arabic text is folded (diacritics, alef/ya/ta marbuta
forms), common prefixes and suffixes are stripped, Latin company-form
abbreviations users type (SARL, SUARL, SA, SNC...) are expanded to the Arabic
words the code uses, and French and dialect words in a question get the law's
Arabic terms added (glossary.py). Scores are divided by the best score of the question, so
the keyword score runs from 0 to 1 like a cosine.
"""
import math
import re
from collections import Counter

import numpy as np

from .glossary import expand

_MARKS = re.compile(r"[\u064B-\u0652\u0670\u0640]")
_NON_WORD = re.compile(r"[^\w]+")
_DIGIT_OR_LATIN = re.compile(r"[0-9a-z_]")

# What users type -> the words of the companies code. Longest first.
ABBREVIATIONS = (
    ("suarl", "شركة الشخص الواحد ذات المسؤولية المحدودة"),
    ("sarl", "شركة ذات مسؤولية محدودة"),
    ("snc", "شركة المفاوضة"),
    ("scs", "شركة المقارضة البسيطة"),
    ("sca", "شركة المقارضة بالاسهم"),
    ("sa", "شركة خفية الاسم"),
    ("pdg", "رئيس مدير عام"),
    ("ag", "جلسة عامة"),
    ("rne", "السجل الوطني للمؤسسات"),
)
_ABBR = [(re.compile(rf"\b{a}\b", re.IGNORECASE), b) for a, b in ABBREVIATIONS]

STOPWORDS = frozenset(
    "في من الى على عن او ثم ان اذا هل ما ماذا كيف كم متى اين هي هو هذا هذه ذلك تلك التي الذي الذين "
    "مع كل بعد قبل عند لا لم لن قد كان يكون تكون به بها له لها لهم منه منها عليه عليها فيه فيها "
    "او ام بين حتى غير اي ايضا وذلك يجب يمكن نجم شنوه كيفاش باش متاع متاعي عندي".split()
)
_PREFIXES = ("وبال", "وال", "بال", "كال", "فال", "لل", "ال", "و", "ف", "ب", "ل")
_SUFFIXES = ("هما", "كم", "هم", "ها", "ات", "ون", "ين", "ان", "يه", "ه", "ي")


def fold(text: str) -> str:
    for pattern, words in _ABBR:
        text = pattern.sub(f" {words} ", text)
    text = _MARKS.sub("", text)
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه"), ("ؤ", "و"), ("ئ", "ي")):
        text = text.replace(a, b)
    return text.lower()


def stem(word: str) -> str:
    for p in _PREFIXES:
        if word.startswith(p) and len(word) - len(p) >= 3:
            word = word[len(p):]
            break
    for s in _SUFFIXES:
        if word.endswith(s) and len(word) - len(s) >= 3:
            word = word[: -len(s)]
            break
    return word


def tokens(text: str, ngram: int = 0) -> list[str]:
    """Stemmed words, or character n-grams of the stemmed words when ngram > 0."""
    words = [w for w in _NON_WORD.split(fold(text or "")) if w and w not in STOPWORDS]
    words = [w if _DIGIT_OR_LATIN.search(w) else stem(w) for w in words]
    words = [w for w in words if len(w) > 1 and w not in STOPWORDS]
    if not ngram:
        return words
    grams = []
    for w in words:
        w = f"_{w}_"
        grams.extend(w[i : i + ngram] for i in range(max(1, len(w) - ngram + 1)))
    return grams


class KeywordIndex:
    """BM25 over each article's text plus its chapter and section titles."""

    def __init__(self, articles: list[dict], ngram: int = 0, titles: bool = True,
                 k1: float = 1.5, b: float = 0.75, glossary: bool = True):
        self.ngram, self.k1, self.b, self.glossary = ngram, k1, b, glossary
        docs = []
        for a in articles:
            parts = [a.get("text") or ""]
            if titles:
                parts += [a.get("chapter") or "", a.get("section") or ""]
            docs.append(Counter(tokens(" ".join(parts), ngram)))
        self.docs = docs
        self.lengths = np.array([sum(d.values()) for d in docs], dtype=np.float32)
        self.avg = float(self.lengths.mean()) if len(docs) else 1.0
        df = Counter(t for d in docs for t in d)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query: str) -> np.ndarray:
        """BM25 of every article, divided by the best one (0 to 1)."""
        out = np.zeros(len(self.docs), dtype=np.float32)
        terms = set(tokens(expand(query) if self.glossary else query, self.ngram))
        norm = self.k1 * (1 - self.b + self.b * self.lengths / self.avg)
        for t in terms:
            idf = self.idf.get(t)
            if idf is None:
                continue
            tf = np.array([d.get(t, 0) for d in self.docs], dtype=np.float32)
            out += idf * tf * (self.k1 + 1) / (tf + norm)
        best = out.max() if len(out) else 0.0
        return out / best if best > 0 else out
