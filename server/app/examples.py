"""Judging a question by the example questions closest to it.

Word lists miss most everyday questions ("the parcel arrived broken"), so the
questions they do not recognise are compared, by meaning, with the questions of
data/search-examples.json. The file holds everyday questions the laws answer, sorted
by subject, and off-topic ones. Two decisions come from it (see Retriever):

  covered  the question may be searched: it is closer to the examples the laws answer
           than to the off-topic ones, and to some article
  lift     how much of the OFF_SUBJECT penalty to take off the Commercial Code and the
           licences: all of it when the question is closer to their examples than to
           those of the first laws

The limits depend on the embedding model. They were chosen on data/eval/dev-*.json and
the "train" questions of data/eval/questions.json (docs/retrieval-evaluation.md).
"""
import json
import logging
from pathlib import Path
from typing import NamedTuple

import numpy as np

from .config import EMBEDDING_MODEL, ROOT
from .embedder import HashEmbedder

log = logging.getLogger("legal_chatbot.examples")

EXAMPLES_PATH = ROOT / "data" / "search-examples.json"
CLOSEST = 5  # examples compared on each side
ARTICLE_SHARE = 0.3  # weight of the closest article
# A question let in by less than this is a doubtful one: 5 of the 7 off-topic development
# questions that pass are, and a quarter of the right ones (see ChatSearch in main.py).
DOUBT = 0.06
ADDED = ("commercial", "licences")  # the subjects OFF_SUBJECT is about


class Limits(NamedTuple):
    covered: float  # least score of a question the laws may answer
    lift_from: float  # full lift from this lead over the examples of the first laws
    lift_over: float  # and none when the lead is smaller by this much


LIMITS = {
    EMBEDDING_MODEL: Limits(covered=0.16, lift_from=0.05, lift_over=0.20),
    HashEmbedder.name: Limits(covered=0.12, lift_from=0.10, lift_over=0.10),
}


class Judgement(NamedTuple):
    covered: np.ndarray  # per question
    lift: np.ndarray  # questions x ADDED, 0 to 1
    doubtful: np.ndarray  # per question: covered, but only just


def _closeness(similarities: np.ndarray) -> np.ndarray:
    """Mean similarity of the closest examples (last axis)."""
    return np.sort(similarities, axis=-1)[..., -CLOSEST:].mean(axis=-1)


class Examples:
    def __init__(self, path: Path = EXAMPLES_PATH):
        if not path.is_file():
            log.warning("%s is missing: only questions with a known legal word are searched", path.name)
        groups = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        self.texts = [t for name in groups for t in groups[name]]
        group = np.array([name for name in groups for _ in groups[name]], dtype=str)
        self._off = group == "off"
        # The legal wording of "firstLegal" helps to tell the laws apart, but says
        # little about how people ask, so it does not count for `covered`.
        self._everyday = ~self._off & (group != "firstLegal")
        self._first = np.char.startswith(group, "first")
        self._added = [group == name for name in ADDED]

    def judge(self, questions: np.ndarray, examples: np.ndarray, closest_article: np.ndarray, limits: Limits) -> Judgement:
        """`questions` and `examples` are unit vectors of the same model."""
        similar = questions @ examples.T
        score = (_closeness(similar[:, self._everyday]) - _closeness(similar[:, self._off])
                 + ARTICLE_SHARE * closest_article)
        first = _closeness(similar[:, self._first])
        lead = np.stack([_closeness(similar[:, rows]) - first for rows in self._added], axis=1)
        lift = 1 - np.clip((limits.lift_from - lead) / limits.lift_over, 0, 1)
        covered = score >= limits.covered
        return Judgement(covered, lift, covered & (score < limits.covered + DOUBT))
