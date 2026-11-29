"""SQLModel definitions matching docs/DATABASE.md."""

from app.db.models_core import Household, Location, Member, SettingsRecord, new_uuid4, utc_now_iso
from app.db.models_ops import (
    ActivityLog,
    AqiObservation,
    Conversation,
    DailyPlan,
    DataSource,
    EmissionFactor,
    Message,
    PlanItem,
    Report,
)

__all__ = [
    "ActivityLog",
    "AqiObservation",
    "Conversation",
    "DailyPlan",
    "DataSource",
    "EmissionFactor",
    "Household",
    "Location",
    "Member",
    "Message",
    "PlanItem",
    "Report",
    "SettingsRecord",
    "new_uuid4",
    "utc_now_iso",
]
