"""Derived-only AI context builder (v1.1) — zero PII, zero exact coordinates, zero past chat."""

from datetime import datetime
from typing import cast
from zoneinfo import ZoneInfo

from app.ai.schemas.v1.models import (
    ActionIdLiteral,
    AIContext,
    AIContextForecastPoint,
    AIContextHousehold,
    AIContextPlanPeriod,
    AIContextPollutant,
    AIContextVerdict,
    ForecastTrendLiteral,
)
from app.aqi.pipeline import AirForecastResponse, AirQualityResponse, parse_utc_iso, utc_now
from app.rules.catalogue import CATEGORY_ORDER, Category

IST_ZONE = ZoneInfo("Asia/Kolkata")


def _format_ist_hhmm(iso_utc: str) -> str:
    dt = parse_utc_iso(iso_utc).astimezone(IST_ZONE)
    return f"{dt.hour:02d}:{dt.minute:02d}"


def compute_forecast_trend(
    current_category: Category,
    forecast_categories: list[Category],
) -> ForecastTrendLiteral:
    """Compare current category with worst category across next 6 forecast hours."""
    window = forecast_categories[:6]
    if not window:
        return "steady"
    current_idx = CATEGORY_ORDER.index(current_category)
    worst_idx = max(CATEGORY_ORDER.index(cat) for cat in window)
    if worst_idx > current_idx:
        return "worsening"
    if worst_idx < current_idx:
        return "improving"
    return "steady"


FORECAST_CONTEXT_HOURS = 12
TREND_HOURS = 6
MINUTES_PER_HOUR = 60


def _extract_forecast_points(forecast: AirForecastResponse | None) -> list[AIContextForecastPoint]:
    if forecast is None:
        return []
    return [
        AIContextForecastPoint(time_ist=_format_ist_hhmm(h.time), aqi=h.aqi, category=h.category)
        for h in forecast.hours[:FORECAST_CONTEXT_HOURS]
    ]


def build_ai_context(
    *,
    air: AirQualityResponse,
    forecast: AirForecastResponse | None,
    member_kinds: list[str],
    city: str | None,
    now_utc: datetime | None = None,
    plan_periods: list[AIContextPlanPeriod] | None = None,
) -> AIContext:
    """Construct Context v1.1 strictly from server air/forecast/rules/household flags."""
    current = now_utc or utc_now()
    now_ist = current.astimezone(IST_ZONE)
    kinds = set(member_kinds)
    current_cat = cast(Category, air.category)
    forecast_points = _extract_forecast_points(forecast)
    return AIContext(
        schema_version="1.1",
        aqi=air.aqi,
        category=current_cat,
        source_label=air.source_label,
        dominant_pollutant=air.dominant_pollutant,
        forecast_trend=compute_forecast_trend(
            current_cat, [pt.category for pt in forecast_points[:TREND_HOURS]]
        ),
        grap_stage=air.grap.stage if air.grap is not None else None,
        household=AIContextHousehold(
            has_child="child_u12" in kinds,
            has_older_adult="adult_65p" in kinds,
            has_heart_lung="heart_lung" in kinds,
            outdoor_worker="outdoor_worker" in kinds,
        ),
        verdict=AIContextVerdict(
            level=air.verdict.household_level,
            action_ids=[cast(ActionIdLiteral, aid) for aid in air.verdict.action_ids],
        ),
        local_time=f"{now_ist.hour:02d}:{now_ist.minute:02d}",
        city=city,
        stale=air.stale,
        age_minutes=air.age_minutes,
        age_hours=max(0, air.age_minutes // MINUTES_PER_HOUR),
        observed_time_ist=_format_ist_hhmm(air.observed_at),
        pollutants={
            pid: AIContextPollutant(value=r.value, sub_index=r.sub_index)
            for pid, r in air.pollutants.items()
        },
        forecast=forecast_points,
        plan_periods=plan_periods,
    )
