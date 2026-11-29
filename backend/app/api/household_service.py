"""Household service helpers for demo header validation and SQLite persistence."""

import uuid
from datetime import datetime, timedelta
from typing import Literal

from fastapi import Request, status
from sqlalchemy import delete
from sqlmodel import Session, col, select

from app.api.errors import ApiStatusError
from app.api.household_schemas import (
    COORD_STORE_DECIMALS,
    DEMO_TTL_HOURS,
    UUID_V4,
    HouseholdPutRequest,
    HouseholdResponse,
    LocationIn,
    MemberIn,
    SettingsIn,
)
from app.aqi.pipeline import to_utc_iso, utc_now
from app.db.models import Household, Location, Member, SettingsRecord


def purge_expired_demo_households(session: Session, now: datetime | None = None) -> int:
    """Delete expired demo households (cascading to child rows)."""
    now_iso = to_utc_iso(now or utc_now())
    result = session.exec(
        delete(Household).where(
            col(Household.mode) == "demo",
            col(Household.expires_at).is_not(None),
            col(Household.expires_at) < now_iso,
        )
    )
    session.commit()
    return int(result.rowcount or 0)


def parse_demo_household_header(request: Request) -> str:
    """Require and validate UUIDv4 X-Purvai-Household header in demo mode."""
    raw = request.headers.get("X-Purvai-Household")
    if not raw or not raw.strip():
        raise ApiStatusError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="HOUSEHOLD_HEADER_REQUIRED",
            message="X-Purvai-Household UUIDv4 header is required in demo mode.",
        )
    candidate = raw.strip()
    try:
        parsed = uuid.UUID(candidate, version=UUID_V4)
    except ValueError as exc:
        raise ApiStatusError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="HOUSEHOLD_HEADER_REQUIRED",
            message="X-Purvai-Household must be a valid UUIDv4.",
        ) from exc
    if parsed.version != UUID_V4 or str(parsed) != candidate.lower():
        raise ApiStatusError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="HOUSEHOLD_HEADER_REQUIRED",
            message="X-Purvai-Household must be a canonical UUIDv4.",
        )
    return str(parsed)


def find_household(
    session: Session,
    *,
    mode: Literal["local", "demo"],
    demo_id: str | None,
    now_iso: str,
) -> Household | None:
    """Look up active local or unexpired demo household row."""
    if mode == "local":
        return session.exec(select(Household).where(Household.mode == "local")).first()
    if demo_id is None:
        return None
    hh = session.exec(
        select(Household).where(Household.id == demo_id, Household.mode == "demo")
    ).first()
    if hh is not None and hh.expires_at is not None and hh.expires_at < now_iso:
        return None
    return hh


def build_household_response(session: Session, household: Household) -> HouseholdResponse:
    """Assemble full HouseholdResponse or raise 404 if uninitialized."""
    members_rows = session.exec(select(Member).where(Member.household_id == household.id)).all()
    primary_loc = session.exec(
        select(Location).where(
            Location.household_id == household.id,
            Location.is_primary.is_(True),  # type: ignore[attr-defined]
        )
    ).first()
    settings_row = session.get(SettingsRecord, household.id)

    if primary_loc is None or settings_row is None:
        raise ApiStatusError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="HOUSEHOLD_NOT_FOUND",
            message="Household profile has not been initialized.",
        )

    return HouseholdResponse(
        id=household.id,
        mode="local" if household.mode == "local" else "demo",
        updated_at=household.updated_at,
        members=[MemberIn(kind=m.kind, count=m.count) for m in members_rows],
        location=LocationIn(
            label=primary_loc.label,
            lat=primary_loc.lat,
            lon=primary_loc.lon,
            city=primary_loc.city,
            admin1=primary_loc.admin1,
            admin2=primary_loc.admin2,
        ),
        settings=SettingsIn(
            theme=settings_row.theme,
            commute_mode=settings_row.commute_mode,
            ai_enabled=settings_row.ai_enabled,
            save_chat=settings_row.save_chat,
            reduce_motion=settings_row.reduce_motion,
        ),
    )


def resolve_existing_household(
    request: Request, session: Session
) -> tuple[Household, list[str], Location]:
    """Resolve initialized household, members, and primary location or raise 409."""
    settings = request.app.state.settings
    now_iso = to_utc_iso(utc_now())
    demo_id = parse_demo_household_header(request) if settings.purvai_mode == "demo" else None
    household = find_household(session, mode=settings.purvai_mode, demo_id=demo_id, now_iso=now_iso)
    if household is None:
        raise ApiStatusError(
            status_code=status.HTTP_409_CONFLICT,
            code="HOUSEHOLD_REQUIRED",
            message="Complete onboarding to create a household before building a plan.",
        )

    primary_loc = session.exec(
        select(Location).where(
            Location.household_id == household.id,
            Location.is_primary.is_(True),  # type: ignore[attr-defined]
        )
    ).first()
    if primary_loc is None:
        raise ApiStatusError(
            status_code=status.HTTP_409_CONFLICT,
            code="HOUSEHOLD_REQUIRED",
            message="A primary location is required before building a plan.",
        )

    members = session.exec(select(Member).where(Member.household_id == household.id)).all()
    kinds: list[str] = []
    for member in members:
        if member.count > 0:
            kinds.extend([member.kind] * member.count)
    return household, kinds or ["adult"], primary_loc


def upsert_household_graph(
    session: Session,
    *,
    mode: Literal["local", "demo"],
    demo_id: str | None,
    body: HouseholdPutRequest,
) -> HouseholdResponse:
    """Create or replace household, members, primary location, and settings transactionally."""
    now = utc_now()
    now_iso = to_utc_iso(now)
    expires_iso = to_utc_iso(now + timedelta(hours=DEMO_TTL_HOURS)) if mode == "demo" else None
    household = find_household(session, mode=mode, demo_id=demo_id, now_iso=now_iso)
    if household is None:
        household = Household(
            id=demo_id if demo_id is not None else str(uuid.uuid4()),
            mode=mode,
            created_at=now_iso,
            updated_at=now_iso,
            expires_at=expires_iso,
        )
        session.add(household)
        session.flush()
    else:
        household.updated_at = now_iso
        household.expires_at = expires_iso

    _replace_members_and_location(session, household.id, body)
    _upsert_settings(session, household.id, body.settings)
    session.commit()
    session.refresh(household)
    return build_household_response(session, household)


def _replace_members_and_location(
    session: Session, household_id: str, body: HouseholdPutRequest
) -> None:
    session.exec(delete(Member).where(Member.household_id == household_id))  # type: ignore[arg-type]
    for member_in in body.members:
        session.add(Member(household_id=household_id, kind=member_in.kind, count=member_in.count))

    existing_locations = session.exec(
        select(Location).where(
            Location.household_id == household_id,
            Location.is_primary.is_(True),  # type: ignore[attr-defined]
        )
    ).all()
    for old_loc in existing_locations:
        old_loc.is_primary = False
    session.flush()

    loc = body.location
    session.add(
        Location(
            household_id=household_id,
            label=loc.label.strip(),
            lat=round(loc.lat, COORD_STORE_DECIMALS),
            lon=round(loc.lon, COORD_STORE_DECIMALS),
            city=loc.city.strip() if loc.city else None,
            admin1=loc.admin1.strip() if loc.admin1 else None,
            admin2=loc.admin2.strip() if loc.admin2 else None,
            is_primary=True,
        )
    )


def _upsert_settings(session: Session, household_id: str, settings: SettingsIn) -> None:
    existing = session.get(SettingsRecord, household_id)
    if existing is None:
        session.add(
            SettingsRecord(
                household_id=household_id,
                theme=settings.theme,
                commute_mode=settings.commute_mode,
                ai_enabled=settings.ai_enabled,
                save_chat=settings.save_chat,
                reduce_motion=settings.reduce_motion,
            )
        )
        return
    existing.theme = settings.theme
    existing.commute_mode = settings.commute_mode
    existing.ai_enabled = settings.ai_enabled
    existing.save_chat = settings.save_chat
    existing.reduce_motion = settings.reduce_motion
