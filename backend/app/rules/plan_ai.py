"""AI wording overlay helpers for the Daily Protection Plan."""

from datetime import datetime
from typing import Any, Literal

from sqlmodel import Session

from app.ai.context import build_ai_context
from app.ai.gateway import generate_plan_wording
from app.ai.schemas.v1.models import AIContext, AIContextPlanPeriod, DailyPlanWording
from app.aqi.calculator import category_for_aqi
from app.aqi.pipeline import (
    AirForecastResponse,
    AirQualityResponse,
    CpcbCircuitBreaker,
    ForecastHourOut,
    ForecastLowestOut,
    get_air_quality,
    to_utc_iso,
)
from app.config import Settings
from app.db.models import Location
from app.rules.catalogue import Category
from app.rules.engine import compute_verdict
from app.rules.plan_store import PlanItemOut, PlanPeriodOut

FORECAST_CONTEXT_HOURS = 12
AI_TITLE_MAX_LEN = 60
AI_WHY_MAX_LEN = 200


def _build_forecast_snapshot(
    forecast_hours: list[ForecastHourOut], now_utc: datetime
) -> AirForecastResponse:
    upcoming = forecast_hours[:FORECAST_CONTEXT_HOURS]
    lowest_pt = min(upcoming, key=lambda h: h.aqi)
    return AirForecastResponse(
        scale="CPCB_NAQI",
        source_label="Modelled",
        indicative=True,
        attribution=["Open-Meteo", "CAMS"],
        generated_at=to_utc_iso(now_utc),
        hours=upcoming,
        lowest=ForecastLowestOut(
            time=lowest_pt.time,
            aqi=lowest_pt.aqi,
            category=category_for_aqi(lowest_pt.aqi),
        ),
    )


def _extract_wording_map(wording: DailyPlanWording) -> dict[str, dict[str, tuple[str, str]]]:
    result: dict[str, dict[str, tuple[str, str]]] = {}
    for wp in wording.periods:
        result[str(wp.period)] = {
            str(rec.action_id): (rec.title[:AI_TITLE_MAX_LEN], rec.why[:AI_WHY_MAX_LEN])
            for rec in wp.items
        }
    return result


def _build_plan_context(
    *,
    resolved_air: AirQualityResponse,
    forecast_hours: list[ForecastHourOut],
    periods_rule_data: list[dict[str, Any]],
    member_kinds: list[str],
    city: str | None,
    worst_plan_aqi: int,
    overall_level: Category,
    now_utc: datetime,
) -> AIContext:
    plan_air = resolved_air.model_copy(
        update={
            "aqi": worst_plan_aqi,
            "category": overall_level,
            "verdict": compute_verdict(overall_level, member_kinds),
        }
    )
    return build_ai_context(
        air=plan_air,
        forecast=_build_forecast_snapshot(forecast_hours, now_utc),
        member_kinds=member_kinds,
        city=city,
        now_utc=now_utc,
        plan_periods=[
            AIContextPlanPeriod(
                period=p["period"], level=p["level"], aqi=p["aqi"], action_ids=p["action_ids"]
            )
            for p in periods_rule_data
        ],
    )


async def generate_plan_ai_metadata(
    session: Session,
    *,
    settings: Settings,
    location: Location,
    member_kinds: list[str],
    household_header: str | None,
    cpcb_breaker: CpcbCircuitBreaker | None,
    air_obj: AirQualityResponse | None,
    forecast_hours: list[ForecastHourOut],
    periods_rule_data: list[dict[str, Any]],
    worst_plan_aqi: int,
    overall_level: Category,
    now_utc: datetime,
) -> tuple[
    Literal["rules", "gemini", "groq", "template"],
    str | None,
    str | None,
    dict[str, dict[str, tuple[str, str]]],
]:
    """Generate guarded AI summary and per-action wording for upcoming plan periods."""
    resolved_air = air_obj or await get_air_quality(
        session,
        settings=settings,
        lat=location.lat,
        lon=location.lon,
        household_header=household_header,
        cpcb_breaker=cpcb_breaker,
        prefer_cache=True,
    )
    context = _build_plan_context(
        resolved_air=resolved_air,
        forecast_hours=forecast_hours,
        periods_rule_data=periods_rule_data,
        member_kinds=member_kinds,
        city=location.city,
        worst_plan_aqi=worst_plan_aqi,
        overall_level=overall_level,
        now_utc=now_utc,
    )
    gw = await generate_plan_wording(settings=settings, context=context, ai_enabled=True)
    if gw.generated_by in ("gemini", "groq"):
        assert isinstance(gw.data, DailyPlanWording)
        return gw.generated_by, gw.data.summary, None, _extract_wording_map(gw.data)
    return "template", None, gw.note, {}


def _overlay_period_items(
    p_name: str,
    rule_items: list[PlanItemOut],
    period_map: dict[str, tuple[str, str]],
    whys_cache: dict[tuple[str, str], str],
) -> list[PlanItemOut]:
    items: list[PlanItemOut] = []
    for rule_item in rule_items:
        title_why = period_map.get(rule_item.action_id)
        if title_why is None:
            items.append(rule_item)
            continue
        whys_cache[(p_name, rule_item.action_id)] = title_why[1]
        items.append(
            PlanItemOut(
                action_id=rule_item.action_id,
                text=title_why[0],
                why=title_why[1],
                tag="ai_wording",
            )
        )
    return items


def merge_period_items(
    periods_rule_data: list[dict[str, Any]],
    generated_by: Literal["rules", "gemini", "groq", "template"],
    ai_wording_by_period: dict[str, dict[str, tuple[str, str]]],
) -> tuple[list[PlanPeriodOut], dict[tuple[str, str], str]]:
    """Combine deterministic period items with AI wording when available."""
    periods_out: list[PlanPeriodOut] = []
    whys_cache: dict[tuple[str, str], str] = {}
    use_ai = generated_by in ("gemini", "groq")

    for p_data in periods_rule_data:
        p_name = p_data["period"]
        if p_data["past"]:
            items: list[PlanItemOut] = []
        elif use_ai and p_name in ai_wording_by_period:
            items = _overlay_period_items(
                p_name, p_data["rule_items"], ai_wording_by_period[p_name], whys_cache
            )
        else:
            items = p_data["rule_items"]

        periods_out.append(
            PlanPeriodOut(
                period=p_name,
                start=p_data["start"],
                end=p_data["end"],
                level=p_data["level"],
                aqi=p_data["aqi"],
                past=p_data["past"],
                items=items,
            )
        )
    return periods_out, whys_cache
