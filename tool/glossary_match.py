"""Finds where a glossary term appears in the article texts.

Shared by tool/build_glossary.py and tool/check_glossary.py. The folding is the
same as app/lib/core/arabic_text.dart, so the app and the tools agree.
"""
import re

_DIACRITICS = re.compile("[\u064B-\u0652\u0670\u0640]")
_LETTER = "\u0621-\u064A"
# One or two attached words before a term: و ف ب ل ك, and وال بال لل ...
_PREFIX = "(?:[وفبلك]{1,2})?"
# Attached endings: plural and pronoun suffixes.
_SUFFIX = "(?:ات|ين|ون|ان|تين|تان|يه|يها|يهم|هما|هم|ها|ه|ا|ي)?"


def fold(text: str) -> str:
    text = _DIACRITICS.sub("", text)
    text = re.sub("[أإآٱ]", "ا", text)
    return (
        text.replace("ى", "ي")
        .replace("ة", "ه")
        .replace("ؤ", "و")
        .replace("ئ", "ي")
        .lower()
    )


def form_pattern(form: str) -> re.Pattern:
    """A regex that finds [form] as a whole word, with attached letters."""
    words = fold(form).split()
    first = re.escape(words[0])
    if words[0].startswith("ال"):
        # "ل" + "ال..." is written "لل...".
        first = f"(?:{first}|{re.escape('ل' + words[0][2:])})"
    rest = [re.escape(w) for w in words[1:]]
    body = r"\s+".join([first, *rest])
    return re.compile(f"(?<![{_LETTER}]){_PREFIX}{body}{_SUFFIX}(?![{_LETTER}])")


def articles_for(forms, articles):
    """Ids of the articles whose text contains one of [forms]."""
    pats = [form_pattern(f) for f in forms]
    found = []
    for a in articles:
        t = fold(a["text"])
        if any(p.search(t) for p in pats):
            found.append(a["id"])
    return found
