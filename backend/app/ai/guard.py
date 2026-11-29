"""Deterministic post-validation AI safety guard (docs/AI_SAFETY.md)."""

from dataclasses import dataclass
from typing import cast

from pydantic import BaseModel

from app.ai.guard_grounding import (
    EXEMPT_TOKENS_RE,
    GRAP_STAGE_RE,
    NUMBER_RE,
    collect_allowed_numbers,
    collect_allowed_times,
    extract_time_expressions,
    has_ungrounded_grap_reference,
    has_ungrounded_number_word,
    is_time_grounded,
    strip_general_advice_durations,
)
from app.ai.guard_patterns import (
    BANNED_PHRASES,
    BANNED_SINGLE_WORDS,
    NUMBER_TOLERANCE,
    PERMISSIVE_PHRASES,
    PLAN_PERIOD_COUNT,
    POOR_OR_WORSE,
    has_banned_claim,
    has_permissive_claim,
    normalise_guard_text,
)
from app.ai.guard_polarity import has_permissive_polarity
from app.ai.schemas.v1.models import (
    AIContext,
    ChatReply,
    DailyPlanWording,
    IndoorAdvice,
)
from app.rules.catalogue import Category

__all__ = [
    "BANNED_PHRASES",
    "BANNED_SINGLE_WORDS",
    "PERMISSIVE_PHRASES",
    "POOR_OR_WORSE",
    "extract_time_expressions",
    "normalise_guard_text",
    "validate_ai_reply",
]


@dataclass(frozen=True)
class _GroundingContext:
    context: AIContext
    allowed_numbers: list[float]
    ignore_dot_values: set[str]
    exact_allowed_times: set[str]
    forecast_minutes: list[int]
    ctx_grap: str | None


def _collect_text_fields(reply: BaseModel) -> list[str]:
    if isinstance(reply, ChatReply):
        texts = [reply.answer]
        for rec in reply.recommendations:
            texts.extend((rec.title, rec.why))
        return texts
    if isinstance(reply, DailyPlanWording):
        texts = [reply.summary]
        for period in reply.periods:
            for item in period.items:
                texts.extend((item.title, item.why))
        return texts
    if isinstance(reply, IndoorAdvice):
        texts = [tip.text for tip in reply.tips]
        if reply.ach_explanation is not None:
            texts.append(reply.ach_explanation)
        return texts
    return []


def _validate_structure(
    reply: BaseModel, context: AIContext, allowed_tip_ids: set[str] | None
) -> tuple[bool, str | None]:
    verdict_level = cast(Category | None, getattr(reply, "verdict_level", None))
    if verdict_level != context.verdict.level:
        return False, "GUARD_VERDICT"

    if isinstance(reply, ChatReply):
        allowed_actions = set(context.verdict.action_ids)
        if any(rec.action_id not in allowed_actions for rec in reply.recommendations):
            return False, "GUARD_ACTION_ID"

    elif isinstance(reply, DailyPlanWording):
        if context.plan_periods is None:
            return False, "GUARD_PLAN_PERIODS"
        expected_map = {p.period: list(p.action_ids) for p in context.plan_periods}
        returned_periods = [p.period for p in reply.periods]
        if (
            set(returned_periods) != set(expected_map.keys())
            or len(returned_periods) != PLAN_PERIOD_COUNT
        ):
            return False, "GUARD_PLAN_PERIODS"
        for period in reply.periods:
            if [item.action_id for item in period.items] != expected_map[period.period]:
                return False, "GUARD_ACTION_ID"

    elif (
        isinstance(reply, IndoorAdvice)
        and allowed_tip_ids is not None
        and any(tip.tip_id not in allowed_tip_ids for tip in reply.tips)
    ):
        return False, "GUARD_TIP_ID"

    return True, None


def _validate_single_text(raw_text: str, grounding: _GroundingContext) -> tuple[bool, str | None]:
    text = normalise_guard_text(raw_text)
    if has_banned_claim(text):
        return False, "GUARD_BANNED_CLAIM"
    if grounding.context.verdict.level in POOR_OR_WORSE and (
        has_permissive_claim(text) or has_permissive_polarity(raw_text)
    ):
        return False, "GUARD_PERMISSIVE"
    if has_ungrounded_grap_reference(text, grounding.ctx_grap):
        return False, "GUARD_NUMBER"

    without_exempt = EXEMPT_TOKENS_RE.sub(" ", GRAP_STAGE_RE.sub(" ", text))
    found_times, text_without_times = extract_time_expressions(
        without_exempt,
        ignore_dot_values=grounding.ignore_dot_values,
    )
    for tm in found_times:
        if not is_time_grounded(
            tm,
            exact_allowed=grounding.exact_allowed_times,
            forecast_minutes=grounding.forecast_minutes,
        ):
            return False, "GUARD_TIME"

    durations_ok, cleaned = strip_general_advice_durations(text_without_times, grounding.context)
    if not durations_ok or has_ungrounded_number_word(cleaned, grounding.allowed_numbers):
        return False, "GUARD_NUMBER"

    for num_str in NUMBER_RE.findall(cleaned):
        num = float(num_str)
        if not any(abs(num - ctx_num) <= NUMBER_TOLERANCE for ctx_num in grounding.allowed_numbers):
            return False, "GUARD_NUMBER"

    return True, None


def validate_ai_reply(
    reply: BaseModel,
    context: AIContext,
    *,
    user_message: str | None = None,
    allowed_tip_ids: set[str] | None = None,
) -> tuple[bool, str | None]:
    """Check reply against SAF-01..05 guard rules; return (True, None) or (False, CODE)."""
    ok, code = _validate_structure(reply, context, allowed_tip_ids)
    if not ok:
        return ok, code

    exact_allowed_times, forecast_minutes = collect_allowed_times(context, user_message)
    grounding = _GroundingContext(
        context=context,
        allowed_numbers=collect_allowed_numbers(context),
        ignore_dot_values={f"{pol.value:.2f}" for pol in context.pollutants.values()},
        exact_allowed_times=exact_allowed_times,
        forecast_minutes=forecast_minutes,
        ctx_grap=context.grap_stage.upper() if context.grap_stage else None,
    )
    for raw_text in _collect_text_fields(reply):
        text_ok, text_code = _validate_single_text(raw_text, grounding)
        if not text_ok:
            return text_ok, text_code

    return True, None
