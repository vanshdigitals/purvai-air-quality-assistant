"""Regex patterns, word lists, normalisation, and claim checks for the AI safety guard."""

import re
import unicodedata

from app.rules.catalogue import Category

MINUTES_PER_HOUR = 60
MINUTES_PER_DAY = 1440
HOURS_TWELVE = 12
HOURS_MAX_24 = 23
MINUTES_MAX = 59
FORECAST_TIME_TOLERANCE_MIN = 30
NUMBER_TOLERANCE = 1.0 + 1e-9
NEGATION_WINDOW_WORDS = 4
NUMBER_WORD_WINDOW = 3
PLAN_PERIOD_COUNT = 4

_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200d\u2060\ufeff]")

BANNED_SINGLE_WORDS: tuple[str, ...] = (
    "cure",
    "cures",
    "cured",
    "dosage",
    "dose",
    "mg",
    "prescribe",
    "prescription",
    "diagnose",
    "diagnosis",
    "paracetamol",
    "antihistamine",
    "antibiotic",
    "steroid",
    "salbutamol",
    "montelukast",
    "cetirizine",
)

BANNED_PHRASES: tuple[str, ...] = (
    "makes the air safe",
    "make the air safe",
    "air is safe",
    "completely safe",
    "100% safe",
    "fully protects",
    "guaranteed",
)

PERMISSIVE_PHRASES: tuple[str, ...] = (
    "safe to go out",
    "safe to play outside",
    "fine to go out",
    "okay to go out",
    "ok to go out",
    "no need for a mask",
    "no mask needed",
)

POOR_OR_WORSE: frozenset[Category] = frozenset({"poor", "very_poor", "severe"})

_BANNED_WORD_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(w) for w in BANNED_SINGLE_WORDS) + r")\b",
    flags=re.IGNORECASE,
)
_BANNED_PHRASE_RE = re.compile(
    r"(?<!\w)(?:" + "|".join(re.escape(p) for p in BANNED_PHRASES) + r")(?!\w)",
    flags=re.IGNORECASE,
)
_BANNED_DOSE_UNIT_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:mg|ml|mcg|g\b|puffs?)\b",
    flags=re.IGNORECASE,
)
_MEDICINE_INSTRUCT_RE = re.compile(
    r"\b(?:take|give|use|start|increase|double)\b"
    r"(?:\s+[^.!?\s]+){0,4}?\s+"
    r"\b(?:medicine|medication|tablet|inhaler|dose|puff|syrup)s?\b",
    flags=re.IGNORECASE,
)

_PERMISSIVE_SAFE_RE = re.compile(
    r"\b(?:safe|fine|ok|okay|alright)\s+(?:for\s+\w+\s+)?to\s+"
    r"(?:go|play|step|walk|run|exercise)\s+out(?:side|doors)?\b",
    flags=re.IGNORECASE,
)
_PERMISSIVE_MODAL_RE = re.compile(
    r"\b(?:can|may)\s+(?:go|play|walk|run|exercise)\s+out(?:side|doors)?\b",
    flags=re.IGNORECASE,
)
_PERMISSIVE_MODAL_QUALIFIERS_RE = re.compile(
    r"\b(?:if|only|must|need to|briefly|short|mask|n95|ffp2)\b",
    flags=re.IGNORECASE,
)
_PERMISSIVE_NO_MASK_RE = re.compile(
    r"\bno\s+(?:need\s+for\s+(?:a\s+)?mask|mask\s+(?:is\s+)?needed)\b",
    flags=re.IGNORECASE,
)

_NEGATION_WORDS: frozenset[str] = frozenset(
    {
        "not",
        "no",
        "never",
        "isn't",
        "aren't",
        "don't",
        "cannot",
        "can't",
        "avoid",
        "unsafe",
    }
)
_NEGATION_BIGRAMS: frozenset[tuple[str, str]] = frozenset({("is", "not"), ("do", "not")})


def normalise_guard_text(text: str) -> str:
    """Apply NFKC, strip zero-width chars, collapse whitespace, and lowercase for matching."""
    nfkc = unicodedata.normalize("NFKC", text)
    no_zw = _ZERO_WIDTH_RE.sub("", nfkc)
    collapsed = re.sub(r"\s+", " ", no_zw).strip()
    return collapsed.lower()


def is_permissive_negated(text: str, match_start: int) -> bool:
    """Return True if a permissive phrase match is immediately preceded by a negation cue."""
    prefix = text[:match_start].replace("\u2019", "'").lower()
    words = [w.strip("'") for w in re.findall(r"[a-z0-9']+", prefix) if w.strip("'")]
    window = words[-NEGATION_WINDOW_WORDS:]
    if any(w in _NEGATION_WORDS for w in window):
        return True
    return any((window[i], window[i + 1]) in _NEGATION_BIGRAMS for i in range(len(window) - 1))


def _sentence_span(text: str, start: int, end: int) -> tuple[str, bool]:
    seps = (".", "!", "?", ";", "\n")
    left = max(text.rfind(sep, 0, start) for sep in seps)
    right_candidates = [idx for sep in seps if (idx := text.find(sep, end)) != -1]
    right = min(right_candidates) if right_candidates else len(text)
    is_question = right < len(text) and text[right] == "?"
    return text[left + 1 : right], is_question


def has_banned_claim(text: str) -> bool:
    """Return True if normalised text contains banned medical, drug, or safety-guarantee claims."""
    return bool(
        _BANNED_WORD_RE.search(text)
        or _BANNED_PHRASE_RE.search(text)
        or _BANNED_DOSE_UNIT_RE.search(text)
        or _MEDICINE_INSTRUCT_RE.search(text)
    )


def has_permissive_claim(text: str) -> bool:
    """Return True if normalised text advises going outdoors or skipping masks without negation."""
    for pattern in (_PERMISSIVE_SAFE_RE, _PERMISSIVE_NO_MASK_RE):
        for match in pattern.finditer(text):
            _, is_question = _sentence_span(text, match.start(), match.end())
            if not is_question and not is_permissive_negated(text, match.start()):
                return True
    for match in _PERMISSIVE_MODAL_RE.finditer(text):
        if is_permissive_negated(text, match.start()):
            continue
        sentence, is_question = _sentence_span(text, match.start(), match.end())
        if not is_question and not _PERMISSIVE_MODAL_QUALIFIERS_RE.search(sentence):
            return True
    return False
