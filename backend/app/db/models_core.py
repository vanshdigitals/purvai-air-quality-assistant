"""Core SQLModel tables for households, members, locations, and settings."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import CheckConstraint, Column, ForeignKey, Index, UniqueConstraint, text
from sqlmodel import Field, SQLModel


def utc_now_iso() -> str:
    """Return current UTC timestamp formatted as ISO 8601 text."""
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def new_uuid4() -> str:
    """Return a new UUIDv4 string."""
    return str(uuid.uuid4())


class Household(SQLModel, table=True):
    """Household workspace record."""

    __tablename__ = "household"
    __table_args__ = (
        CheckConstraint("mode IN ('local', 'demo')", name="ck_household_mode"),
        Index("ix_household_expires_at", "expires_at"),
    )

    id: str = Field(default_factory=new_uuid4, primary_key=True)
    mode: str = Field(nullable=False)
    created_at: str = Field(default_factory=utc_now_iso, nullable=False)
    updated_at: str = Field(default_factory=utc_now_iso, nullable=False)
    expires_at: str | None = Field(default=None, nullable=True)


class Member(SQLModel, table=True):
    """Household member group counts."""

    __tablename__ = "member"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('child_u12', 'adult_65p', 'heart_lung', 'outdoor_worker', 'adult')",
            name="ck_member_kind",
        ),
        CheckConstraint("count >= 0", name="ck_member_count"),
        UniqueConstraint("household_id", "kind", name="uq_member_household_kind"),
    )

    id: int | None = Field(default=None, primary_key=True)
    household_id: str = Field(
        sa_column=Column(ForeignKey("household.id", ondelete="CASCADE"), nullable=False)
    )
    kind: str = Field(nullable=False)
    count: int = Field(nullable=False)


class Location(SQLModel, table=True):
    """Saved household locations."""

    __tablename__ = "location"
    __table_args__ = (
        CheckConstraint("lat >= -90.0 AND lat <= 90.0", name="ck_location_lat"),
        CheckConstraint("lon >= -180.0 AND lon <= 180.0", name="ck_location_lon"),
        CheckConstraint("is_primary IN (0, 1)", name="ck_location_is_primary"),
        Index(
            "uq_location_primary_per_household",
            "household_id",
            unique=True,
            sqlite_where=text("is_primary = 1"),
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    household_id: str = Field(
        sa_column=Column(ForeignKey("household.id", ondelete="CASCADE"), nullable=False)
    )
    label: str = Field(max_length=60, nullable=False)
    lat: float = Field(nullable=False)
    lon: float = Field(nullable=False)
    city: str | None = Field(default=None, max_length=120, nullable=True)
    admin1: str | None = Field(default=None, max_length=120, nullable=True)
    admin2: str | None = Field(default=None, max_length=120, nullable=True)
    is_primary: bool = Field(default=False, nullable=False)


class SettingsRecord(SQLModel, table=True):
    """Household UI and privacy preferences."""

    __tablename__ = "settings"
    __table_args__ = (
        CheckConstraint("theme IN ('light', 'dark', 'system')", name="ck_settings_theme"),
        CheckConstraint(
            "commute_mode IN ('car_petrol', 'scooter', 'motorcycle', 'auto_cng', 'auto_diesel', "
            "'bus_diesel', 'bus_diesel_ac', 'bus_cng', 'metro', 'walk', 'cycle', "
            "'bus', 'car', 'auto', 'none')",
            name="ck_settings_commute_mode",
        ),
        CheckConstraint("ai_enabled IN (0, 1)", name="ck_settings_ai_enabled"),
        CheckConstraint("save_chat IN (0, 1)", name="ck_settings_save_chat"),
        CheckConstraint("reduce_motion IN (0, 1)", name="ck_settings_reduce_motion"),
    )

    household_id: str = Field(
        sa_column=Column(ForeignKey("household.id", ondelete="CASCADE"), primary_key=True)
    )
    theme: str = Field(default="system", nullable=False)
    commute_mode: str = Field(default="metro", nullable=False)
    ai_enabled: bool = Field(default=True, nullable=False)
    save_chat: bool = Field(default=False, nullable=False)
    reduce_motion: bool = Field(default=False, nullable=False)
