"""Persistence, reuse check, and in-memory AI metadata cache helpers for Daily Protection Plan."""

from datetime import datetime, timedelta
from typing import Any, Literal, cast

from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete
from sqlmodel import Session, select

from app.aqi.pipeline import parse_utc_iso, to_utc_iso
from app.db.models import DailyPlan, PlanItem
from app.rules.catalogue import Category

PLAN_REUSE_TTL = timedelta(minutes=30)


class PlanItemOut(BaseModel):
    """Single item in a plan period (deterministic rule or guarded AI wording)."""

    model_config = ConfigDict(frozen=True)

    action_id: str
    text: str
    why: str | None = None
    tag: Literal["rule", "ai_wording"] = "rule"


class PlanPeriodOut(BaseModel):
    """One of four daily plan periods."""

    model_config = ConfigDict(frozen=True)

    period: Literal["morning", "afternoon", "evening", "night"]
    start: str
    end: str
    level: Category
    aqi: int
    past: bool
    items: list[PlanItemOut]


class DailyPlanResponse(BaseModel):
    """Response model for POST /api/v1/plan."""

    model_config = ConfigDict(frozen=True)

    plan_date: str
    day: Literal["today", "tomorrow"]
    generated_by: Literal["rules", "gemini", "groq", "template"] = "rules"
    generated_at: str
    source_label: Literal["Measured", "Modelled", "Estimated"]
    summary: str | None = None
    note: str | None = None
    periods: list[PlanPeriodOut]


def can_reuse_existing_plan(
    *,
    existing_plan: DailyPlan | None,
    stored_items: list[PlanItem],
    periods_rule_data: list[dict[str, Any]],
    now_utc: datetime,
    rebuild: bool,
    ai_will_run: bool,
) -> bool:
    """Return True if a stored plan < 30 min old still matches period action IDs and AI mode."""
    if rebuild or existing_plan is None:
        return False
    if (now_utc - parse_utc_iso(existing_plan.created_at)) >= PLAN_REUSE_TTL:
        return False
    if ai_will_run and existing_plan.generated_by == "rules":
        return False
    if not ai_will_run and existing_plan.generated_by in ("gemini", "groq"):
        return False

    stored_by_period: dict[str, list[str]] = {}
    for row in stored_items:
        stored_by_period.setdefault(row.period, []).append(row.action_id)

    for p_data in periods_rule_data:
        stored_ids = stored_by_period.get(p_data["period"], [])
        if p_data["past"]:
            if stored_ids:
                return False
        elif stored_ids != [item.action_id for item in p_data["rule_items"]]:
            return False
    return True


def _group_stored_items(stored_items: list[PlanItem]) -> dict[str, list[PlanItem]]:
    grouped: dict[str, list[PlanItem]] = {}
    for row in stored_items:
        grouped.setdefault(row.period, []).append(row)
    return grouped


def _to_reused_period(
    p_data: dict[str, Any],
    items_by_period: dict[str, list[PlanItem]],
    whys_by_key: dict[tuple[str, str], str],
) -> PlanPeriodOut:
    p_name = p_data["period"]
    items = (
        []
        if p_data["past"]
        else [
            PlanItemOut(
                action_id=row.action_id,
                text=row.text,
                why=whys_by_key.get((p_name, row.action_id)),
                tag="ai_wording" if row.tag == "ai_wording" else "rule",
            )
            for row in items_by_period.get(p_name, [])
        ]
    )
    return PlanPeriodOut(
        period=p_name,
        start=p_data["start"],
        end=p_data["end"],
        level=p_data["level"],
        aqi=p_data["aqi"],
        past=p_data["past"],
        items=items,
    )


def build_reused_plan_response(
    *,
    existing_plan: DailyPlan,
    stored_items: list[PlanItem],
    periods_rule_data: list[dict[str, Any]],
    household_id: str,
    plan_date_str: str,
    day: Literal["today", "tomorrow"],
    source_label: Literal["Measured", "Modelled", "Estimated"],
    plan_ai_cache: dict[tuple[str, str, str], dict[str, Any]] | None,
) -> DailyPlanResponse:
    """Construct DailyPlanResponse from an eligible cached plan and stored items."""
    cached_meta = (
        plan_ai_cache.get((household_id, plan_date_str, existing_plan.created_at), {})
        if plan_ai_cache is not None
        else {}
    )
    whys_by_key: dict[tuple[str, str], str] = cached_meta.get("whys", {})
    items_by_period = _group_stored_items(stored_items)
    reused_periods = [
        _to_reused_period(p_data, items_by_period, whys_by_key) for p_data in periods_rule_data
    ]
    gen_by = cast(Literal["rules", "gemini", "groq", "template"], existing_plan.generated_by)
    return DailyPlanResponse(
        plan_date=plan_date_str,
        day=day,
        generated_by=gen_by,
        generated_at=existing_plan.created_at,
        source_label=source_label,
        summary=cached_meta.get("summary"),
        note=cached_meta.get("note"),
        periods=reused_periods,
    )


def load_existing_plan(
    session: Session, *, household_id: str, plan_date_str: str
) -> tuple[DailyPlan | None, list[PlanItem]]:
    """Load stored DailyPlan and its PlanItem rows for household and date."""
    existing_plan = session.exec(
        select(DailyPlan).where(
            DailyPlan.household_id == household_id,
            DailyPlan.plan_date == plan_date_str,
        )
    ).first()
    stored_items: list[PlanItem] = []
    if existing_plan is not None and existing_plan.id is not None:
        stored_items = list(
            session.exec(select(PlanItem).where(PlanItem.plan_id == existing_plan.id)).all()
        )
    return existing_plan, stored_items


def persist_daily_plan(
    session: Session,
    *,
    existing_plan: DailyPlan | None,
    household_id: str,
    plan_date_str: str,
    overall_level: Category,
    obs_id: int | None,
    generated_by: Literal["rules", "gemini", "groq", "template"],
    now_utc: datetime,
    periods_out: list[PlanPeriodOut],
) -> str:
    """Upsert DailyPlan and replace PlanItem rows, returning generated_at UTC ISO."""
    generated_at_iso = to_utc_iso(now_utc)
    if existing_plan is None:
        plan_row = DailyPlan(
            household_id=household_id,
            plan_date=plan_date_str,
            verdict_level=overall_level,
            aqi_observation_id=obs_id,
            generated_by=generated_by,
            created_at=generated_at_iso,
        )
        session.add(plan_row)
    else:
        existing_plan.verdict_level = overall_level
        existing_plan.aqi_observation_id = obs_id
        existing_plan.generated_by = generated_by
        existing_plan.created_at = generated_at_iso
        session.exec(delete(PlanItem).where(PlanItem.plan_id == existing_plan.id))  # type: ignore[arg-type]
        plan_row = existing_plan

    session.flush()
    assert plan_row.id is not None
    for period_out in periods_out:
        for item in period_out.items:
            session.add(
                PlanItem(
                    plan_id=plan_row.id,
                    period=period_out.period,
                    action_id=item.action_id,
                    text=item.text,
                    tag=item.tag,
                )
            )
    session.commit()
    return generated_at_iso
