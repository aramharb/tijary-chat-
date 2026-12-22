"""Keyword matching (BM25) over the articles, added to the embedding score.

Free and offline. Arabic text is folded (diacritics, alef/ya/ta marbuta
forms), common prefixes and suffixes are stripped, Latin company-form
abbreviations users type (SARL, SUARL, SA, SNC...) are expanded to the Arabic
words the code uses, and French and dialect words in a question get the law's
Arabic terms added (glossary.py). The score mixes character n-grams with whole
words and word pairs ("مسؤولية محدودة"), so long articles that only share
letters with the question do not win. It is divided by the best score of the
question, so it runs from 0 to 1 like a cosine.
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
# Words that only shape a question (standard Arabic and dialect), dropped from
# questions and never from the law text.
FILLERS = (
    "قداش قدش لازم لازمو لازمني يلزم يلزمني يلزمنا ينجم نجمو ينجمو ينجموا تنجم وين شكون علاش وقتاش توا برشا فما "
    "الكل كيف كي موش مش نحب نحبو يحب تحب نعمل نعملو يعمل تعمل يصير يصيرلو باهي اما ولا والا وقت مبعد متاعنا متاعو "
    "متاعها متاعهم تاع عنا عندنا عندو عندها عندهم انا انت احنا نحن حنا اللي الي هاذا هاذي حاجه كيفما خاطر اريد نريد "
    "انوي ارغب استطيع نستطيع يستطيع يمكنني يمكننا يمكنه يحق لي لدي لدينا حسب بالنسبه ماهي ماهو اذن فقط كذلك هناك "
    "توجد يوجد يجوز ينبغي يعني نعرف"
).split()
_PREFIXES = ("وبال", "وال", "بال", "كال", "فال", "لل", "ال", "و", "ف", "ب", "ل")
_SUFFIXES = ("هما", "كم", "هم", "ها", "ات", "ون", "ين", "ان", "يه", "ه", "ي")


def fold(text: str) -> str:
    for pattern, words in _ABBR:
        text = pattern.sub(f" {words} ", text)
    text = _MARKS.sub("", text)
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه"), ("ؤ", "و"), ("ئ", "ي")):
        text = text.replace(a, b)
    return text.lower()


_FILLERS = frozenset(FILLERS)
_LICENCE_WORDS = re.compile(r"رخص|ترخيص|تراخيص|كراس|نشاط|بطاق|autoris|licen|permis|agrement|agrément|activit")
ANNEX_LABEL = "النشاط عدد"  # label of the licensed activities of decree 2018-417
OFF_TOPIC = 0.15  # taken off the keyword score (0 to 1) of an article on another subject


# The company types of the companies code: in a question, and in the chapter or
# section title of an article.
COMPANY_TYPES = tuple(re.compile(p) for p in (
    r"\bsarl\b|ذات (?:ال)?مسؤولي[ةه] (?:ال)?محدود",
    r"suarl|الشخص الواحد",
    r"\bsa\b|خفي[ةه] الاسم|شركة (?:ال)?مساهمة|actionnaire|\bactions\b|شركات الأسهم",
    r"\bsnc\b|مفاوض",
    r"مقارض|commandite",
    r"محاص|en participation",
))
SA = 2  # index in COMPANY_TYPES
# The code calls the members of a public limited company "مساهمون" and never
# "شركاء", and it has no "وكيل" and no "حصص".
_PARTNER_WORDS = re.compile(r"شريك|شركاء|شركائ|associ|وكيل|وكلاء|جيرون|g[ée]rant|حصص|حصتي|\bparts?\b|مصفي|liquidat")
_SHAREHOLDER_WORDS = re.compile(
    r"مساهم|أسهم|اسهم|سهم|actionn|\bactions?\b|رقاع|obligations|مجلس الإدارة|\bsa\b|خفي|مدير عام|pdg")


def company_types(text: str) -> np.ndarray:
    return np.array([bool(p.search(text.lower())) for p in COMPANY_TYPES], dtype=bool)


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


def _without_fillers(question: str) -> str:
    words = (w for w in _NON_WORD.split(fold(question)) if w)
    return " ".join(w for w in words if w not in _FILLERS)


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


def _with_pairs(words: list[str]) -> list[str]:
    return words + [f"{a} {b}" for a, b in zip(words, words[1:])]


class _Bm25:
    def __init__(self, docs: list[list[str]], k1: float, b: float):
        n = len(docs)
        lengths = np.array([len(d) for d in docs], dtype=np.float32)
        avg = float(lengths.mean()) if n else 1.0
        norm = k1 * (1 - b + b * lengths / max(avg, 1.0))
        postings: dict[str, list[tuple[int, int]]] = {}
        for i, doc in enumerate(docs):
            for term, count in Counter(doc).items():
                postings.setdefault(term, []).append((i, count))
        self.size = n
        # term -> (articles, what the term adds to each of them)
        self.weights: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        for term, found in postings.items():
            at = np.array([i for i, _ in found], dtype=np.int32)
            tf = np.array([c for _, c in found], dtype=np.float32)
            idf = math.log(1 + (n - len(found) + 0.5) / (len(found) + 0.5))
            self.weights[term] = (at, idf * tf * (k1 + 1) / (tf + norm[at]))

    def scores(self, terms: set[str]) -> np.ndarray:
        out = np.zeros(self.size, dtype=np.float32)
        for term in terms:
            hit = self.weights.get(term)
            if hit is not None:
                out[hit[0]] += hit[1]
        return _share_of_best(out)


def _share_of_best(scores: np.ndarray) -> np.ndarray:
    best = scores.max() if len(scores) else 0.0
    return scores / best if best > 0 else scores


class KeywordIndex:
    """BM25 over each article's text plus its chapter and section titles.

    With ``ngram`` > 0 the score is ``1 - words`` parts character n-grams and
    ``words`` parts whole words and word pairs; with ``ngram`` 0, words only.
    """

    def __init__(self, articles: list[dict], ngram: int = 0, titles: bool = True,
                 k1: float = 1.5, b: float = 1.0, glossary: bool = True, words: float = 0.3):
        self.ngram, self.glossary = ngram, glossary
        self.share = words if ngram else 1.0
        texts = []
        for a in articles:
            parts = [a.get("text") or ""]
            if titles:
                parts += [a.get("chapter") or "", a.get("section") or ""]
            texts.append(" ".join(parts))
        self._words = _Bm25([_with_pairs(tokens(t)) for t in texts], k1, b) if self.share else None
        self._grams = _Bm25([tokens(t, ngram) for t in texts], k1, b) if ngram else None
        self._annex = np.array([(a.get("article") or "").startswith(ANNEX_LABEL) for a in articles], dtype=bool)
        self._types = np.array(
            [company_types(f"{a.get('chapter') or ''} {a.get('section') or ''}") for a in articles], dtype=bool
        ).reshape(len(articles), len(COMPANY_TYPES))

    def _off_topic(self, question: str) -> np.ndarray:
        """The articles whose titles show that they are about something else."""
        question = question.lower()
        off = np.zeros(len(self._annex), dtype=bool)
        # Each annex entry is the conditions of one licence: it seldom answers a
        # question that is not about a licence or an activity.
        if not _LICENCE_WORDS.search(question):
            off |= self._annex
        asked = company_types(question)
        if asked.any():
            off |= self._types.any(axis=1) & ~self._types[:, asked].any(axis=1)
        elif _PARTNER_WORDS.search(question) and not _SHAREHOLDER_WORDS.search(question):
            off |= self._types[:, SA] & (self._types.sum(axis=1) == 1)
        return off

    def scores(self, query: str) -> np.ndarray:
        """Keyword score of every article, divided by the best one (0 to 1)."""
        text = _without_fillers(expand(query) if self.glossary else query)
        out = np.zeros(len(self._annex), dtype=np.float32)
        if self._words is not None:
            out += self.share * self._words.scores(set(_with_pairs(tokens(text))))
        if self._grams is not None:
            out += (1 - self.share) * self._grams.scores(set(tokens(text, self.ngram)))
        if not out.any():
            return out
        out[self._off_topic(query)] -= OFF_TOPIC
        return _share_of_best(np.maximum(out, 0.0))
