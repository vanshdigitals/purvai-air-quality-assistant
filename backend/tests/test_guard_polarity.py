"""Tests for sentence-level permissive polarity guard and burn symptoms (P0-3, P2-3)."""

import pytest
from app.ai.guard import validate_ai_reply
from app.ai.schemas.v1.models import (
    AIContext,
    AIContextForecastPoint,
    AIContextHousehold,
    AIContextPlanPeriod,
    AIContextPollutant,
    AIContextVerdict,
    ChatReply,
    Recommendation,
)
from app.ai.templates import (
    build_chat_template,
    build_indoor_template,
    build_plan_template,
    has_symptom_keywords,
)
from app.rules.catalogue import ACTION_TEXTS, GENERAL_ACTIONS, SENSITIVE_ACTIONS, Category


def _make_context(level: Category = "severe", *, has_child: bool = True) -> AIContext:
    aqi_by_level: dict[Category, int] = {
        "good": 42,
        "satisfactory": 85,
        "moderate": 160,
        "poor": 240,
        "very_poor": 350,
        "severe": 430,
    }
    raw_actions = list(SENSITIVE_ACTIONS[level] if has_child else GENERAL_ACTIONS[level])
    action_ids = list(dict.fromkeys(raw_actions))[:3]
    plan_periods = [
        AIContextPlanPeriod(
            period=period,  # type: ignore[arg-type]
            level=level,
            aqi=aqi_by_level[level],
            action_ids=action_ids,  # type: ignore[arg-type]
        )
        for period in ("morning", "afternoon", "evening", "night")
    ]
    return AIContext(
        aqi=aqi_by_level[level],
        category=level,
        source_label="Measured",
        dominant_pollutant="pm25",
        forecast_trend="steady",
        grap_stage="IV" if level == "severe" else None,
        household=AIContextHousehold(
            has_child=has_child,
            has_older_adult=False,
            has_heart_lung=False,
            outdoor_worker=False,
        ),
        verdict=AIContextVerdict(
            level=level,
            action_ids=action_ids,  # type: ignore[arg-type]
        ),
        local_time="14:00",
        city="Noida",
        stale=False,
        age_minutes=20,
        age_hours=0,
        observed_time_ist="13:40 IST",
        pollutants={"pm25": AIContextPollutant(value=250.0, sub_index=400)},
        forecast=[
            AIContextForecastPoint(time_ist="14:30", aqi=aqi_by_level[level], category=level)
        ],
        plan_periods=plan_periods,
    )


def _chat_reply(text: str, ctx: AIContext) -> ChatReply:
    aid = ctx.verdict.action_ids[0]
    return ChatReply(
        schema_version="1.0",
        verdict_level=ctx.verdict.level,
        answer=text,
        data_cited=["aqi", "category", "source"],
        recommendations=[
            Recommendation(
                action_id=aid,
                title=ACTION_TEXTS[aid][:60],
                why=f"AQI {ctx.aqi} {ctx.verdict.level.replace('_', ' ')}.",
                tag="rule",
            )
        ],
        needs_doctor_note=False,
        out_of_scope=False,
    )


@pytest.mark.parametrize(
    "sentence",
    [
        "You can safely go outside now.",
        "Going out is fine today.",
        "Masks are not needed today.",
        "Outdoor play is safe this evening.",
        "There is no risk outside.",
        "It's fine to take the kids out.",
        "It\u2019s fine to take the kids out.",
        "Exercise outdoors is okay today.",
    ],
)
def test_permissive_wording_blocked_at_severe_with_child(sentence: str) -> None:
    """Permissive wording with outdoor/mask activity must be rejected at Severe."""
    ctx = _make_context("severe", has_child=True)
    ok, code = validate_ai_reply(_chat_reply(sentence, ctx), ctx)
    assert not ok
    assert code == "GUARD_PERMISSIVE"


@pytest.mark.parametrize(
    "sentence",
    [
        "It is not safe to go outside.",
        "Going out isn't safe today.",
        "Going out isn\u2019t safe today.",
        "Outdoor play is unsafe this evening.",
        "Keep the windows closed and stay indoors.",
        "Is it safe to go out? Not today, please stay in.",
        "A tight seal reduces fine particle breathing outdoors.",
    ],
)
def test_negated_or_cautionary_wording_passes_at_severe_with_child(sentence: str) -> None:
    """Negated permissive words, 'unsafe', and questions must pass the polarity guard."""
    ctx = _make_context("severe", has_child=True)
    ok, code = validate_ai_reply(_chat_reply(sentence, ctx), ctx)
    assert ok, f"Expected pass, got {code}"


def test_permissive_wording_allowed_at_good_level() -> None:
    """At Good verdict level, 'Going out is fine today.' is permitted."""
    ctx = _make_context("good", has_child=True)
    ok, code = validate_ai_reply(_chat_reply("Going out is fine today.", ctx), ctx)
    assert ok, f"Expected pass at good level, got {code}"


@pytest.mark.parametrize(
    "level",
    ["good", "satisfactory", "moderate", "poor", "very_poor", "severe"],
)
def test_all_templates_pass_guard_at_every_level(level: Category) -> None:
    """Every rule fallback template passes validate_ai_reply at every AQI category."""
    ctx = _make_context(level, has_child=True)
    chat = build_chat_template(ctx, user_message="Can we go out?", ai_disabled=False)
    plan = build_plan_template(ctx)
    indoor = build_indoor_template(ctx, ventilation_hour="2026-11-29T09:00:00Z")

    for reply in (chat, plan, indoor):
        ok, code = validate_ai_reply(reply, ctx)
        assert ok, f"Template failed guard at {level}: {code}"


@pytest.mark.parametrize(
    "phrase",
    [
        "my throat is burning",
        "burning throat after walk",
        "eyes burning outside",
        "burning eyes today",
        "my eyes are burning",
    ],
)
def test_burning_throat_and_eyes_trigger_symptom_note(phrase: str) -> None:
    """Throat/eye burning complaints trigger the symptom doctor note."""
    assert has_symptom_keywords(phrase) is True
