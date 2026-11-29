"""Household context loading and AQI retention purge helpers."""

from datetime import datetime
from typing import Literal

from sqlalchemy import delete
from sqlmodel import Session, select

from app.aqi.schemas import RETENTION_LIMIT, to_utc_iso, utc_now
from app.db.models import AqiObservation, Household, Location, Member


def purge_old_observations(session: Session, now: datetime | None = None) -> int:
    """Delete cached aqi_observation rows older than 8 days."""
    current = now or utc_now()
    cutoff_iso = to_utc_iso(current - RETENTION_LIMIT)
    result = session.exec(
        delete(AqiObservation).where(AqiObservation.fetched_at < cutoff_iso)  # type: ignore[arg-type]
    )
    session.commit()
    return int(result.rowcount or 0)


def resolve_household_context(
    session: Session,
    *,
    mode: Literal["local", "demo"],
    household_header: str | None,
) -> tuple[Household | None, list[str], Location | None]:
    """Load household, member kinds, and primary location for local or demo mode."""
    household: Household | None = None
    if mode == "local":
        household = session.exec(select(Household).where(Household.mode == "local")).first()
    elif household_header and household_header.strip():
        household = session.exec(
            select(Household).where(
                Household.id == household_header.strip(),
                Household.mode == "demo",
            )
        ).first()

    if household is None:
        return None, ["adult"], None

    members = session.exec(select(Member).where(Member.household_id == household.id)).all()
    kinds: list[str] = []
    for member in members:
        if member.count > 0:
            kinds.extend([member.kind] * member.count)

    primary_location = session.exec(
        select(Location).where(
            Location.household_id == household.id,
            Location.is_primary.is_(True),  # type: ignore[attr-defined]
        )
    ).first()

    return household, kinds or ["adult"], primary_location


def resolve_household_members(
    session: Session,
    *,
    mode: Literal["local", "demo"],
    household_header: str | None,
) -> list[str]:
    """Load household member kinds for local or demo mode, defaulting to one adult."""
    _, kinds, _ = resolve_household_context(session, mode=mode, household_header=household_header)
    return kinds
