"""Time, duration, GRAP stage, and numeric grounding checks for the AI safety guard."""

import re

from app.ai.guard_patterns import (
    FORECAST_TIME_TOLERANCE_MIN,
    HOURS_MAX_24,
    HOURS_TWELVE,
    MINUTES_MAX,
    MINUTES_PER_DAY,
    MINUTES_PER_HOUR,
    NEGATION_WINDOW_WORDS,
    NUMBER_TOLERANCE,
    NUMBER_WORD_WINDOW,
    normalise_guard_text,
)
from app.ai.schemas.v1.models import AIContext

GRAP_STAGE_RE = re.compile(
    r"\b(?:grap(?:\s+stage)?|stage)\s+(I{1,3}|IV|[1-4])\b",
    flags=re.IGNORECASE,
)
_ARABIC_TO_ROMAN = {"1": "I", "2": "II", "3": "III", "4": "IV"}
_GRAP_ROMAN_TO_NUM = {"I": 1.0, "II": 2.0, "III": 3.0, "IV": 4.0}

EXEMPT_TOKENS_RE = re.compile(
    r"\b(?:PM2\.5|PM10|NO2|SO2|O3|CO2|CO|N95|FFP2)\b",
    flags=re.IGNORECASE,
)

_MERIDIEM = r"(?:a\.?m\.?|p\.?m\.?)"
_TIME_12_RANGE_RE = re.compile(
    rf"\b(?:between\s+)?(1[0-2]|0?[1-9])(?:[:.]([0-5]\d))?\s*({_MERIDIEM})?"
    rf"\s*(?:-|–|—|to|and)\s*"
    rf"(1[0-2]|0?[1-9])(?:[:.]([0-5]\d))?\s*({_MERIDIEM})(?!\w)",
    flags=re.IGNORECASE,
)
_TIME_24_RANGE_RE = re.compile(
    rf"\b(?:between\s+)?([01]?\d|2[0-3])[:.]([0-5]\d)\s*(?:-|–|—|to|and)\s*"
    rf"([01]?\d|2[0-3])[:.]([0-5]\d)(?:\s*({_MERIDIEM})(?!\w))?"
    r"(?!\s*(?:mg|ug|µg|/\s*m|km|cm|kg|%))",
    flags=re.IGNORECASE,
)
_TIME_12_RE = re.compile(
    rf"\b(1[0-2]|0?[1-9])(?:[:.]([0-5]\d))?\s*({_MERIDIEM})(?!\w)",
    flags=re.IGNORECASE,
)
_TIME_24_COLON_RE = re.compile(
    rf"\b([01]?\d|2[0-3]):([0-5]\d)(?:\s*({_MERIDIEM})(?!\w))?",
    flags=re.IGNORECASE,
)
_TIME_24_DOT_RE = re.compile(
    r"(?<![.\d])([01]?\d|2[0-3])\.([0-5]\d)(?!(?:\.\d|\d))"
    r"(?!\s*(?:mg|ug|µg|/\s*m|km|m\b|cm|kg|g\b|%|aqi))",
    flags=re.IGNORECASE,
)

_DURATION_RE = re.compile(
    r"\b(\d+(?:\.\d+)?)\s*(minutes?|mins?|hours?|hrs?)\b(?:\s+(old|ago)\b)?",
    flags=re.IGNORECASE,
)
_AGE_PREFIX_WORDS: frozenset[str] = frozenset(
    {"age", "aged", "data", "reading", "observation", "report", "updated", "stale"}
)

NUMBER_RE = re.compile(r"(?<![\d.])\d+(?:\.\d+)?(?!\d)")

_LARGE_NUMBER_WORDS_RE = re.compile(r"\b(?:hundred|thousand)\b", flags=re.IGNORECASE)
_NUMBER_WORD_VALUES: dict[str, int] = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}
_AQ_METRIC_WORDS: frozenset[str] = frozenset(
    {"aqi", "pm", "pm2.5", "pm10", "level", "reading", "index", "ug", "µg", "micrograms"}
)


def _normalise_hhmm(hour: int, minute: int, meridiem: str | None) -> str | None:
    if meridiem:
        mer = meridiem.lower().replace(".", "")
        if not (1 <= hour <= HOURS_TWELVE):
            return None
        if mer == "am":
            hour = 0 if hour == HOURS_TWELVE else hour
        elif mer == "pm":
            hour = HOURS_TWELVE if hour == HOURS_TWELVE else hour + HOURS_TWELVE
    if not (0 <= hour <= HOURS_MAX_24 and 0 <= minute <= MINUTES_MAX):
        return None
    return f"{hour:02d}:{minute:02d}"


def _hhmm_to_minutes(hhmm: str) -> int:
    hh, mm = hhmm.split(":")
    return int(hh) * MINUTES_PER_HOUR + int(mm)


def _infer_start_meridiem(h1: int, h2: int, mer2: str) -> str:
    mer2_clean = mer2.lower().replace(".", "")
    is_am_wrap = (mer2_clean == "pm" and h1 > h2 and h1 != HOURS_TWELVE) or (
        mer2_clean == "am" and h1 == HOURS_TWELVE and h1 > h2
    )
    return "am" if is_am_wrap else mer2


def _strip_12_ranges(text: str, found: set[str]) -> str:
    def _replace(match: re.Match[str]) -> str:
        h1, m1 = int(match.group(1)), int(match.group(2) or 0)
        h2, m2 = int(match.group(4)), int(match.group(5) or 0)
        mer2 = match.group(6)
        mer1 = match.group(3) or _infer_start_meridiem(h1, h2, mer2)
        n1, n2 = _normalise_hhmm(h1, m1, mer1), _normalise_hhmm(h2, m2, mer2)
        if n1 is not None and n2 is not None:
            found.update((n1, n2))
            return " "
        return match.group(0)

    return _TIME_12_RANGE_RE.sub(_replace, text)


def _strip_24_ranges(text: str, found: set[str]) -> str:
    def _replace(match: re.Match[str]) -> str:
        h1, m1 = int(match.group(1)), int(match.group(2))
        h2, m2 = int(match.group(3)), int(match.group(4))
        mer = match.group(5)
        n1 = _normalise_hhmm(h1, m1, mer if mer and h1 <= HOURS_TWELVE else None)
        n2 = _normalise_hhmm(h2, m2, mer if mer and h2 <= HOURS_TWELVE else None)
        if n1 is not None and n2 is not None:
            found.update((n1, n2))
            return " "
        return match.group(0)

    return _TIME_24_RANGE_RE.sub(_replace, text)


def _strip_single_times(text: str, found: set[str], ignore_dot_values: set[str] | None) -> str:
    def _replace_12(match: re.Match[str]) -> str:
        norm = _normalise_hhmm(int(match.group(1)), int(match.group(2) or 0), match.group(3))
        if norm is not None:
            found.add(norm)
            return " "
        return match.group(0)

    def _replace_24(match: re.Match[str]) -> str:
        if ignore_dot_values and match.group(0) in ignore_dot_values:
            return match.group(0)
        mer = match.group(3) if match.lastindex and match.lastindex >= 3 else None
        norm = _normalise_hhmm(int(match.group(1)), int(match.group(2)), mer)
        if norm is not None:
            found.add(norm)
            return " "
        return match.group(0)

    step = _TIME_12_RE.sub(_replace_12, text)
    step = _TIME_24_COLON_RE.sub(_replace_24, step)
    return _TIME_24_DOT_RE.sub(_replace_24, step)


def extract_time_expressions(
    text: str,
    *,
    ignore_dot_values: set[str] | None = None,
) -> tuple[set[str], str]:
    """Return normalized HH:MM expressions found in text and text with times stripped."""
    found: set[str] = set()
    step = _strip_12_ranges(text, found)
    step = _strip_24_ranges(step, found)
    stripped = _strip_single_times(step, found, ignore_dot_values)
    return found, stripped


def strip_general_advice_durations(text: str, context: AIContext) -> tuple[bool, str]:
    """Check age durations against context.age_* and strip general advice durations."""
    age_mismatch = False

    def _replace_duration(match: re.Match[str]) -> str:
        nonlocal age_mismatch
        val = float(match.group(1))
        unit = match.group(2).lower()
        clause_prefix = re.split(r"[,;.!?]", text[: match.start()])[-1]
        prefix_words = re.findall(r"[a-z]+", clause_prefix.lower())[-NEGATION_WINDOW_WORDS:]
        if match.group(3) or any(w in _AGE_PREFIX_WORDS for w in prefix_words):
            expected = float(
                context.age_hours if unit.startswith(("h", "hr")) else context.age_minutes
            )
            if abs(val - expected) > NUMBER_TOLERANCE:
                age_mismatch = True
        return " "

    cleaned = _DURATION_RE.sub(_replace_duration, text)
    return (not age_mismatch), cleaned


def has_ungrounded_number_word(text: str, allowed_numbers: list[float]) -> bool:
    """Return True if text uses AQ-metric number words not matching any allowed number."""
    if _LARGE_NUMBER_WORDS_RE.search(text):
        return True
    tokens = re.findall(r"pm2\.5|pm10|[a-zµ]+", text.lower())
    for idx, tok in enumerate(tokens):
        val = _NUMBER_WORD_VALUES.get(tok)
        if val is None:
            continue
        window = tokens[max(0, idx - NUMBER_WORD_WINDOW) : idx + NUMBER_WORD_WINDOW + 1]
        if any(w in _AQ_METRIC_WORDS for w in window) and not any(
            abs(float(val) - ctx_num) <= NUMBER_TOLERANCE for ctx_num in allowed_numbers
        ):
            return True
    return False


def collect_allowed_numbers(context: AIContext) -> list[float]:
    """Gather all context-grounded numbers allowed inside AI output."""
    allowed: list[float] = [
        float(context.aqi),
        float(context.age_minutes),
        float(context.age_hours),
    ]
    for pol in context.pollutants.values():
        allowed.extend((float(pol.value), float(pol.sub_index)))
    allowed.extend(float(pt.aqi) for pt in context.forecast)
    if context.plan_periods:
        allowed.extend(float(p.aqi) for p in context.plan_periods)
    if context.grap_stage and context.grap_stage.upper() in _GRAP_ROMAN_TO_NUM:
        allowed.append(_GRAP_ROMAN_TO_NUM[context.grap_stage.upper()])
    return allowed


def collect_allowed_times(
    context: AIContext, user_message: str | None
) -> tuple[set[str], list[int]]:
    """Collect exact IST clock strings and forecast minute timestamps allowed in AI output."""
    exact_allowed = {context.local_time, context.observed_time_ist}
    forecast_minutes: list[int] = []
    for pt in context.forecast:
        exact_allowed.add(pt.time_ist)
        forecast_minutes.append(_hhmm_to_minutes(pt.time_ist))
    if user_message:
        user_times, _ = extract_time_expressions(normalise_guard_text(user_message))
        exact_allowed.update(user_times)
    return exact_allowed, forecast_minutes


def is_time_grounded(
    hhmm: str,
    *,
    exact_allowed: set[str],
    forecast_minutes: list[int],
) -> bool:
    """Return True if HH:MM matches an allowed clock time or falls within 30 min of forecast."""
    if hhmm in exact_allowed:
        return True
    t_min = _hhmm_to_minutes(hhmm)
    return any(
        min(abs(t_min - f_min), MINUTES_PER_DAY - abs(t_min - f_min)) <= FORECAST_TIME_TOLERANCE_MIN
        for f_min in forecast_minutes
    )


def has_ungrounded_grap_reference(text: str, ctx_grap: str | None) -> bool:
    """Return True if text mentions a GRAP stage that disagrees with ctx_grap."""
    for gmatch in GRAP_STAGE_RE.finditer(text):
        stage_raw = gmatch.group(1).upper()
        stage_roman = _ARABIC_TO_ROMAN.get(stage_raw, stage_raw)
        if ctx_grap is None or stage_roman != ctx_grap:
            return True
    return False
