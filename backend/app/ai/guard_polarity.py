"""Sentence-level permissive polarity check for the AI safety guard (P0-3)."""

import re

from app.ai.guard_patterns import normalise_guard_text

POLARITY_NEGATION_WINDOW = 3

PERMISSIVE_SINGLE_WORDS: tuple[str, ...] = (
    "safe",
    "safely",
    "fine",
    "okay",
    "ok",
    "alright",
    "unnecessary",
    "harmless",
)

PERMISSIVE_PHRASES: tuple[str, ...] = (
    "no risk",
    "not needed",
    "no need",
    "nothing to worry",
)

ACTIVITY_TERMS: tuple[str, ...] = (
    "outside",
    "outdoors",
    "outdoor",
    "out",
    "go out",
    "going out",
    "play",
    "walk",
    "run",
    "jog",
    "exercise",
    "mask",
    "masks",
)

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[!?])\s+|(?<=[.])(?!\d)\s*|;\s*|\n+")
_PERMISSIVE_WORD_RE = re.compile(
    r"\b(?:safe|safely|okay|ok|alright|unnecessary|harmless"
    r"|fine(?!\s+(?:particles?|particulates?|dust|pm)\b))\b"
)
_PERMISSIVE_PHRASE_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(p) for p in PERMISSIVE_PHRASES) + r")\b"
)
_ACTIVITY_RE = re.compile(
    r"\b(?:going\s+out|go\s+out|outside|outdoors?|out|play|walk|run|jog|exercise|masks?)\b"
)
_NEGATION_SINGLE: frozenset[str] = frozenset({"not", "never", "isn't"})


def _clean_sentence_text(raw_text: str) -> str:
    normalised = normalise_guard_text(raw_text)
    return normalised.replace("\u2019", "'").replace("\u2018", "'")


def _is_negated_single(sentence: str, match_start: int) -> bool:
    """Return True if negation appears within 3 words before a single permissive word."""
    words = [
        w.strip("'") for w in re.findall(r"[a-z0-9']+", sentence[:match_start]) if w.strip("'")
    ]
    window = words[-POLARITY_NEGATION_WINDOW:]
    if any(w in _NEGATION_SINGLE or w.endswith("n't") for w in window):
        return True
    return any(window[i] == "no" and window[i + 1] == "longer" for i in range(len(window) - 1))


def _sentence_is_permissive(sentence: str) -> bool:
    """Return True if a non-question sentence pairs activity with unnegated permissive wording."""
    if _ACTIVITY_RE.search(sentence) is None:
        return False
    if _PERMISSIVE_PHRASE_RE.search(sentence) is not None:
        return True
    return any(
        not _is_negated_single(sentence, match.start())
        for match in _PERMISSIVE_WORD_RE.finditer(sentence)
    )


def has_permissive_polarity(raw_text: str) -> bool:
    """Return True if any non-question sentence expresses unnegated permissive activity advice."""
    cleaned = _clean_sentence_text(raw_text)
    for part in _SENTENCE_SPLIT_RE.split(cleaned):
        sentence = part.strip()
        if not sentence or sentence.endswith("?"):
            continue
        if _sentence_is_permissive(sentence):
            return True
    return False
