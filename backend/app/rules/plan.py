"""Daily Protection Plan generation, AI wording integration, and persistence."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Literal, cast
from zoneinfo import ZoneInfo

from sqlmodel import Session

from app.ai.schemas.v1.models import ActionIdLiteral
from app.aqi.calculator import category_for_aqi
from app.aqi.pipeline import (
    AirQualityResponse,
    CpcbCircuitBreaker,
    ForecastHourOut,
    get_air_quality,
    get_hourly_forecast_points,
    parse_utc_iso,
    utc_now,
)
from app.config import Settings
from app.db.models import DailyPlan, Household, Location, SettingsRecord
from app.rules.engine import compute_verdict
from app.rules.plan_ai import generate_plan_ai_metadata, merge_period_items
from app.rules.plan_store import (
    PLAN_REUSE_TTL,
    DailyPlanResponse,
    PlanItemOut,
    PlanPeriodOut,
    build_reused_plan_response,
    can_reuse_existing_plan,
    load_existing_plan,
    persist_daily_plan,
)

__all__ = [
    "PLAN_REUSE_TTL",
    "DailyPlanResponse",
    "PlanItemOut",
    "PlanPeriodOut",
    "build_daily_plan",
]

IST_ZONE = ZoneInfo("Asia/Kolkata")
HOURS_PER_DAY = 24

PLAN_PERIODS: tuple[tuple[Literal["morning", "afternoon", "evening", "night"], int, int], ...] = (
    ("morning", 6, 12),
    ("afternoon", 12, 17),
    ("evening", 17, 21),
    ("night", 21, 30),
)


@dataclass(frozen=True)
class _PlanRequest:
    session: Session
    settings: Settings
    household: Household
    member_kinds: list[str]
    location: Location
    day: Literal["today", "tomorrow"]
    plan_date_str: str
    now_utc: datetime
    rebuild: bool
    household_header: str | None
    plan_ai_cache: dict[tuple[str, str, str], dict[str, Any]] | None
    cpcb_breaker: CpcbCircuitBreaker | None


def _compute_periods_rule_data(
    *,
    day: Literal["today", "tomorrow"],
    now_ist: datetime,
    day_midnight_ist: datetime,
    forecast_hours: list[ForecastHourOut],
    current_aqi: int | None,
    member_kinds: list[str],
) -> tuple[list[dict[str, Any]], int]:
    ist_points = [(parse_utc_iso(pt.time).astimezone(IST_ZONE), pt) for pt in forecast_hours]
    periods_rule_data: list[dict[str, Any]] = []
    worst_plan_aqi = 0

    for period_name, start_offset_h, end_offset_h in PLAN_PERIODS:
        p_start = day_midnight_ist + timedelta(hours=start_offset_h)
        p_end = day_midnight_ist + timedelta(hours=end_offset_h)
        window_aqis = [pt.aqi for dt_ist, pt in ist_points if p_start <= dt_ist < p_end]
        if day == "today" and p_start <= now_ist < p_end and current_aqi is not None:
            window_aqis.append(current_aqi)

        fallback_aqi = current_aqi if current_aqi is not None else forecast_hours[0].aqi
        period_aqi = max(window_aqis) if window_aqis else fallback_aqi
        worst_plan_aqi = max(worst_plan_aqi, period_aqi)
        level = category_for_aqi(period_aqi)
        verdict = compute_verdict(level, member_kinds)
        periods_rule_data.append(
            {
                "period": period_name,
                "start": f"{start_offset_h % HOURS_PER_DAY:02d}:00",
                "end": f"{end_offset_h % HOURS_PER_DAY:02d}:00",
                "level": level,
                "aqi": period_aqi,
                "past": day == "today" and now_ist >= p_end,
                "rule_items": [
                    PlanItemOut(action_id=a.action_id, text=a.text, tag="rule")
                    for a in verdict.actions
                ],
                "action_ids": [cast(ActionIdLiteral, a.action_id) for a in verdict.actions],
            }
        )
    return periods_rule_data, worst_plan_aqi


def _ai_should_run(req: _PlanRequest) -> bool:
    settings_row = req.session.get(SettingsRecord, req.household.id)
    ai_enabled = bool(settings_row.ai_enabled) if settings_row is not None else True
    s = req.settings
    return ai_enabled and bool(s.purvai_fake_providers or s.gemini_api_key or s.groq_api_key)


@dataclass(frozen=True)
class _PlanInputs:
    forecast_hours: list[ForecastHourOut]
    obs_id: int | None
    air_obj: AirQualityResponse | None
    source_label: Literal["Measured", "Modelled", "Estimated"]
    periods_rule_data: list[dict[str, Any]]
    worst_aqi: int


async def _load_plan_inputs(
    req: _PlanRequest, day_midnight: datetime, now_ist: datetime
) -> _PlanInputs:
    lat, lon = req.location.lat, req.location.lon
    forecast_hours, obs_id = await get_hourly_forecast_points(
        req.session, settings=req.settings, lat=lat, lon=lon, now=req.now_utc
    )
    air_obj = (
        await get_air_quality(
            req.session,
            settings=req.settings,
            lat=lat,
            lon=lon,
            household_header=req.household_header,
            cpcb_breaker=req.cpcb_breaker,
            prefer_cache=True,
        )
        if req.day == "today"
        else None
    )
    periods_rule_data, worst_aqi = _compute_periods_rule_data(
        day=req.day,
        now_ist=now_ist,
        day_midnight_ist=day_midnight,
        forecast_hours=forecast_hours,
        current_aqi=air_obj.aqi if air_obj else None,
        member_kinds=req.member_kinds,
    )
    return _PlanInputs(
        forecast_hours=forecast_hours,
        obs_id=obs_id,
        air_obj=air_obj,
        source_label=air_obj.source_label if air_obj is not None else "Modelled",
        periods_rule_data=periods_rule_data,
        worst_aqi=worst_aqi,
    )


async def _generate_and_save_plan(
    req: _PlanRequest, inputs: _PlanInputs, existing_plan: DailyPlan | None, ai_will_run: bool
) -> DailyPlanResponse:
    overall_level = category_for_aqi(inputs.worst_aqi)
    generated_by: Literal["rules", "gemini", "groq", "template"] = "rules"
    summary, note = None, None
    ai_wording: dict[str, dict[str, tuple[str, str]]] = {}
    if ai_will_run:
        generated_by, summary, note, ai_wording = await generate_plan_ai_metadata(
            req.session,
            settings=req.settings,
            location=req.location,
            member_kinds=req.member_kinds,
            household_header=req.household_header,
            cpcb_breaker=req.cpcb_breaker,
            air_obj=inputs.air_obj,
            forecast_hours=inputs.forecast_hours,
            periods_rule_data=inputs.periods_rule_data,
            worst_plan_aqi=inputs.worst_aqi,
            overall_level=overall_level,
            now_utc=req.now_utc,
        )
    periods_out, whys_cache = merge_period_items(inputs.periods_rule_data, generated_by, ai_wording)
    generated_at_iso = persist_daily_plan(
        req.session,
        existing_plan=existing_plan,
        household_id=req.household.id,
        plan_date_str=req.plan_date_str,
        overall_level=overall_level,
        obs_id=inputs.obs_id,
        generated_by=generated_by,
        now_utc=req.now_utc,
        periods_out=periods_out,
    )
    if req.plan_ai_cache is not None:
        req.plan_ai_cache[(req.household.id, req.plan_date_str, generated_at_iso)] = {
            "summary": summary,
            "note": note,
            "whys": whys_cache,
        }
    return DailyPlanResponse(
        plan_date=req.plan_date_str,
        day=req.day,
        generated_by=generated_by,
        generated_at=generated_at_iso,
        source_label=inputs.source_label,
        summary=summary,
        note=note,
        periods=periods_out,
    )


async def build_daily_plan(
    session: Session,
    *,
    settings: Settings,
    household: Household,
    member_kinds: list[str],
    location: Location,
    day: Literal["today", "tomorrow"],
    rebuild: bool = False,
    household_header: str | None = None,
    plan_ai_cache: dict[tuple[str, str, str], dict[str, Any]] | None = None,
    cpcb_breaker: CpcbCircuitBreaker | None = None,
) -> DailyPlanResponse:
    """Compute, optionally AI-word under guard, and persist the 4-period Daily Protection Plan."""
    now_utc = utc_now()
    now_ist = now_utc.astimezone(IST_ZONE)
    target_date = now_ist.date() if day == "today" else (now_ist.date() + timedelta(days=1))
    day_midnight = datetime(target_date.year, target_date.month, target_date.day, tzinfo=IST_ZONE)
    req = _PlanRequest(
        session,
        settings,
        household,
        member_kinds,
        location,
        day,
        target_date.isoformat(),
        now_utc,
        rebuild,
        household_header,
        plan_ai_cache,
        cpcb_breaker,
    )
    return await _execute_plan_build(req, day_midnight, now_ist)


async def _execute_plan_build(
    req: _PlanRequest, day_midnight: datetime, now_ist: datetime
) -> DailyPlanResponse:
    inputs = await _load_plan_inputs(req, day_midnight, now_ist)
    ai_will_run = _ai_should_run(req)
    existing, stored_items = load_existing_plan(
        req.session, household_id=req.household.id, plan_date_str=req.plan_date_str
    )
    reusable = (
        existing is not None
        and existing.verdict_level == category_for_aqi(inputs.worst_aqi)
        and can_reuse_existing_plan(
            existing_plan=existing,
            stored_items=stored_items,
            periods_rule_data=inputs.periods_rule_data,
            now_utc=req.now_utc,
            rebuild=req.rebuild,
            ai_will_run=ai_will_run,
        )
    )
    if reusable and existing is not None:
        return build_reused_plan_response(
            existing_plan=existing,
            stored_items=stored_items,
            periods_rule_data=inputs.periods_rule_data,
            household_id=req.household.id,
            plan_date_str=req.plan_date_str,
            day=req.day,
            source_label=inputs.source_label,
            plan_ai_cache=req.plan_ai_cache,
        )
    return await _generate_and_save_plan(req, inputs, existing, ai_will_run)
