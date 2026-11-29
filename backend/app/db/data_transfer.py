"""JSON schema v1 export and transactional import helpers for household data."""

from __future__ import annotations

import json
from typing import Any

from fastapi import status
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import delete
from sqlmodel import Session, select

from app.api.errors import ApiStatusError
from app.api.household import MemberIn, SettingsIn, _find_household
from app.aqi.pipeline import to_utc_iso, utc_now
from app.db.models import (
    ActivityLog,
    Household,
    Location,
    Member,
    SettingsRecord,
    utc_now_iso,
)
from app.impact.factors import get_factor

MAX_IMPORT_BYTES = 5 * 1024 * 1024
SCHEMA_VERSION = 1
MAX_ACTIVITY_DISTANCE_KM = 500.0
MAX_ACTIVITY_HOURS = 24.0


class ImportActivityIn(BaseModel):
    """Single activity item in JSON import payload."""

    model_config = ConfigDict(extra="ignore")

    kind: str = Field(min_length=1, max_length=40)
    mode: str | None = None
    replaced_mode: str | None = None
    distance_km: float | None = Field(default=None, ge=0.0, le=MAX_ACTIVITY_DISTANCE_KM)
    hours: float | None = Field(default=None, ge=0.0, le=MAX_ACTIVITY_HOURS)
    co2_saved_g: float | None = Field(default=None)
    occurred_at: str | None = None


class ImportLocationIn(BaseModel):
    """Location item in JSON import payload."""

    model_config = ConfigDict(extra="ignore")

    label: str = Field(min_length=1, max_length=60)
    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)
    city: str | None = Field(default=None, max_length=120)
    is_primary: bool = False


class ImportHouseholdIn(BaseModel):
    """Household section in JSON import payload."""

    model_config = ConfigDict(extra="ignore")

    members: list[MemberIn] = Field(min_length=1)
    locations: list[ImportLocationIn] = Field(min_length=1)
    settings: SettingsIn


class DataExportPayload(BaseModel):
    """Schema v1 export/import envelope."""

    model_config = ConfigDict(extra="ignore")

    schema_version: int = Field(alias="schema")
    exported_at: str | None = None
    household: ImportHouseholdIn
    activities: list[ImportActivityIn] = Field(default_factory=list)


def build_export_payload(session: Session, household: Household) -> dict[str, Any]:
    """Assemble schema v1 JSON export dictionary for the given household."""
    members = session.exec(select(Member).where(Member.household_id == household.id)).all()
    locations = session.exec(select(Location).where(Location.household_id == household.id)).all()
    settings_row = session.exec(
        select(SettingsRecord).where(SettingsRecord.household_id == household.id)
    ).first()
    activities = session.exec(
        select(ActivityLog).where(ActivityLog.household_id == household.id)
    ).all()

    return {
        "schema": SCHEMA_VERSION,
        "exported_at": utc_now_iso(),
        "household": {
            "members": [{"kind": m.kind, "count": m.count} for m in members],
            "locations": [
                {
                    "label": loc.label,
                    "lat": loc.lat,
                    "lon": loc.lon,
                    "city": loc.city,
                    "is_primary": loc.is_primary,
                }
                for loc in locations
            ],
            "settings": _serialize_settings(settings_row),
        },
        "activities": [_serialize_activity(act) for act in activities],
    }


def _serialize_settings(settings_row: SettingsRecord | None) -> dict[str, Any]:
    return {
        "theme": settings_row.theme if settings_row else "system",
        "commute_mode": settings_row.commute_mode if settings_row else "metro",
        "ai_enabled": settings_row.ai_enabled if settings_row else True,
        "save_chat": settings_row.save_chat if settings_row else False,
        "reduce_motion": settings_row.reduce_motion if settings_row else False,
    }


def _serialize_activity(act: ActivityLog) -> dict[str, Any]:
    return {
        "kind": act.kind,
        "mode": act.mode,
        "replaced_mode": act.replaced_mode,
        "distance_km": act.distance_km,
        "hours": act.hours,
        "co2_saved_g": act.co2_saved_g,
        "occurred_at": act.occurred_at,
    }


def parse_import_bundle(raw: bytes) -> tuple[DataExportPayload, dict[str, int]]:
    """Decode, schema-check, and validate raw import bytes into a bundle and counts."""
    if len(raw) > MAX_IMPORT_BYTES:
        raise ApiStatusError(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            code="PAYLOAD_TOO_LARGE",
            message="Import payload exceeds 5 MB limit.",
        )
    try:
        parsed_raw = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ApiStatusError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="VALIDATION_ERROR",
            message=f"Invalid JSON payload: {exc}",
        ) from exc

    if not isinstance(parsed_raw, dict) or parsed_raw.get("schema") != SCHEMA_VERSION:
        raise ApiStatusError(
            status_code=status.HTTP_409_CONFLICT,
            code="SCHEMA_MISMATCH",
            message="Unsupported or missing schema version; expected schema=1.",
        )

    try:
        bundle = DataExportPayload.model_validate(parsed_raw)
    except ValidationError as exc:
        raise ApiStatusError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="VALIDATION_ERROR",
            message=str(exc.errors()[0].get("msg", "Invalid import payload")),
        ) from exc

    counts = {
        "members": len(bundle.household.members),
        "locations": len(bundle.household.locations),
        "activities": len(bundle.activities),
    }
    return bundle, counts


def apply_import_bundle(
    session: Session,
    bundle: DataExportPayload,
    *,
    mode: str,
    demo_id: str | None,
) -> None:
    """Replace existing household records with the validated import bundle."""
    now_iso = to_utc_iso(utc_now())
    household = _prepare_target_household(session, mode=mode, demo_id=demo_id, now_iso=now_iso)

    for member in bundle.household.members:
        session.add(Member(household_id=household.id, kind=member.kind, count=member.count))

    has_primary = any(loc.is_primary for loc in bundle.household.locations)
    for idx, loc in enumerate(bundle.household.locations):
        session.add(
            Location(
                household_id=household.id,
                label=loc.label,
                lat=loc.lat,
                lon=loc.lon,
                city=loc.city,
                is_primary=loc.is_primary if has_primary else (idx == 0),
            )
        )

    settings = bundle.household.settings
    session.add(
        SettingsRecord(
            household_id=household.id,
            theme=settings.theme,
            commute_mode=settings.commute_mode,
            ai_enabled=settings.ai_enabled,
            save_chat=settings.save_chat,
            reduce_motion=settings.reduce_motion,
        )
    )
    _insert_imported_activities(session, household.id, bundle.activities, now_iso)
    session.commit()


def _prepare_target_household(
    session: Session, *, mode: str, demo_id: str | None, now_iso: str
) -> Household:
    household = _find_household(
        session,
        mode="demo" if mode == "demo" else "local",
        demo_id=demo_id,
        now_iso=now_iso,
    )
    if household is None:
        household = Household(mode=mode, created_at=now_iso, updated_at=now_iso)
        session.add(household)
        session.flush()
        return household

    household.updated_at = now_iso
    session.exec(delete(Member).where(Member.household_id == household.id))  # type: ignore[arg-type]
    session.exec(delete(Location).where(Location.household_id == household.id))  # type: ignore[arg-type]
    session.exec(
        delete(SettingsRecord).where(SettingsRecord.household_id == household.id)  # type: ignore[arg-type]
    )
    session.exec(delete(ActivityLog).where(ActivityLog.household_id == household.id))  # type: ignore[arg-type]
    return household


def _insert_imported_activities(
    session: Session, household_id: str, activities: list[ImportActivityIn], now_iso: str
) -> None:
    for act in activities:
        factor = get_factor(session, act.mode) if act.mode else None
        session.add(
            ActivityLog(
                household_id=household_id,
                kind=act.kind,
                mode=act.mode,
                replaced_mode=act.replaced_mode,
                distance_km=act.distance_km,
                hours=act.hours,
                factor_id=factor.id if factor else None,
                co2_saved_g=act.co2_saved_g,
                occurred_at=act.occurred_at or now_iso,
            )
        )
