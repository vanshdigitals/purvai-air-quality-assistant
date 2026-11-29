"""Pydantic schemas and India bounds constants for the household API."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.rules.catalogue import MemberKind

INDIA_LAT_MIN = 6.0
INDIA_LAT_MAX = 38.0
INDIA_LON_MIN = 68.0
INDIA_LON_MAX = 98.0
COORD_STORE_DECIMALS = 4
DEMO_TTL_HOURS = 24
UUID_V4 = 4
MAX_MEMBER_COUNT = 20

CommuteModeIn = Literal[
    "metro",
    "bus",
    "car",
    "cycle",
    "walk",
    "scooter",
    "auto",
    "none",
    "car_petrol",
    "motorcycle",
    "auto_cng",
    "auto_diesel",
    "bus_diesel",
    "bus_diesel_ac",
    "bus_cng",
]


class MemberIn(BaseModel):
    """Single household member kind count."""

    model_config = ConfigDict(extra="forbid")

    kind: MemberKind
    count: int = Field(ge=0, le=MAX_MEMBER_COUNT)


class LocationIn(BaseModel):
    """Primary household location input."""

    model_config = ConfigDict(extra="forbid")

    label: str = Field(min_length=1, max_length=60)
    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)
    city: str | None = Field(default=None, max_length=120)
    admin1: str | None = Field(default=None, max_length=120)
    admin2: str | None = Field(default=None, max_length=120)


class SettingsIn(BaseModel):
    """Household preferences input."""

    model_config = ConfigDict(extra="forbid")

    theme: Literal["light", "dark", "system"] = "system"
    commute_mode: CommuteModeIn = "metro"
    ai_enabled: bool = True
    save_chat: bool = False
    reduce_motion: bool = False


class HouseholdPutRequest(BaseModel):
    """Body schema for PUT /api/v1/household."""

    model_config = ConfigDict(extra="forbid")

    members: list[MemberIn] = Field(min_length=1, max_length=10)
    location: LocationIn
    settings: SettingsIn

    @model_validator(mode="after")
    def _validate_members(self) -> "HouseholdPutRequest":
        kinds = [m.kind for m in self.members]
        if len(kinds) != len(set(kinds)):
            raise ValueError("Duplicate member kinds are not allowed.")
        if sum(m.count for m in self.members) < 1:
            raise ValueError("At least one household member must have count >= 1.")
        return self


class HouseholdResponse(BaseModel):
    """Response model for GET and PUT /api/v1/household."""

    model_config = ConfigDict(frozen=True)

    id: str
    mode: Literal["local", "demo"]
    updated_at: str
    members: list[MemberIn]
    location: LocationIn
    settings: SettingsIn
