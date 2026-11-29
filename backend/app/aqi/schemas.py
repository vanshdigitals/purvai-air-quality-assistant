"""Shared AQI response schemas, constants, UTC helpers, and CPCB circuit breaker."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.aqi.calculator import OverallAqiResult
from app.rules.catalogue import Category
from app.rules.engine import Verdict
from app.rules.grap import GrapInfo

CACHE_TTL = timedelta(minutes=30)
FRESHNESS_LIMIT = timedelta(hours=2)
RETENTION_LIMIT = timedelta(days=8)
CPCB_MAX_DISTANCE_KM = 10.0
CPCB_BREAKER_COOLDOWN = timedelta(minutes=15)
COORD_DECIMALS = 2
DIST_DECIMALS = 1
DEFAULT_FORECAST_HOURS = 12
SECONDS_PER_MINUTE = 60


class CpcbCircuitBreaker:
    """In-memory circuit breaker skipping failing CPCB refreshes for 15 minutes."""

    def __init__(self, cooldown: timedelta = CPCB_BREAKER_COOLDOWN) -> None:
        self.cooldown = cooldown
        self._opened_at: datetime | None = None
        self.last_success_at: datetime | None = None

    def state(self, now: datetime | None = None) -> Literal["closed", "open", "half_open"]:
        """Return current breaker state: closed, open (<15 min), or half_open (>=15 min)."""
        if self._opened_at is None:
            return "closed"
        current = now or utc_now()
        if (current - self._opened_at) < self.cooldown:
            return "open"
        return "half_open"

    def should_skip(self, now: datetime | None = None) -> bool:
        """Return True while breaker is open and CPCB requests must be skipped."""
        return self.state(now) == "open"

    def record_success(self, now: datetime | None = None) -> None:
        """Close the circuit breaker after a successful CPCB refresh."""
        self._opened_at = None
        self.last_success_at = now or utc_now()

    def record_failure(self, now: datetime | None = None) -> None:
        """Open (or re-open) the circuit breaker for cooldown duration."""
        self._opened_at = now or utc_now()


def utc_now() -> datetime:
    """Return current UTC datetime without microseconds."""
    return datetime.now(UTC).replace(microsecond=0)


def to_utc_iso(dt: datetime) -> str:
    """Format an aware datetime as ISO 8601 UTC string."""
    return dt.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_utc_iso(raw: str) -> datetime:
    """Parse stored ISO 8601 UTC string into aware datetime."""
    dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


class SourceMeta(BaseModel):
    """Source attribution metadata for /api/v1/air."""

    model_config = ConfigDict(frozen=True)

    provider: str
    station: str | None
    distance_km: float | None


class PollutantReadingOut(BaseModel):
    """Individual pollutant output block."""

    model_config = ConfigDict(frozen=True)

    value: float
    unit: str
    sub_index: int


class AirQualityResponse(BaseModel):
    """Full GET /api/v1/air response payload matching docs/API.md."""

    model_config = ConfigDict(frozen=True)

    aqi: int
    aqi_is_floor: bool
    category: str
    scale: Literal["CPCB_NAQI"] = "CPCB_NAQI"
    source_label: Literal["Measured", "Modelled", "Estimated"]
    source: SourceMeta
    observed_at: str
    age_minutes: int
    stale: bool
    indicative: bool = True
    served_from_cache: bool
    dominant_pollutant: str
    pollutants: dict[str, PollutantReadingOut]
    verdict: Verdict
    grap: GrapInfo | None
    attribution: list[str]


class ForecastHourOut(BaseModel):
    """Single hourly point in /api/v1/air/forecast."""

    model_config = ConfigDict(frozen=True)

    time: str
    aqi: int
    aqi_is_floor: bool
    category: Category
    dominant_pollutant: str


class ForecastLowestOut(BaseModel):
    """Cleanest forecast hour summary."""

    model_config = ConfigDict(frozen=True)

    time: str
    aqi: int
    category: Category


class AirForecastResponse(BaseModel):
    """Full GET /api/v1/air/forecast response payload."""

    model_config = ConfigDict(frozen=True)

    scale: Literal["CPCB_NAQI"] = "CPCB_NAQI"
    source_label: Literal["Modelled"] = "Modelled"
    indicative: bool = True
    attribution: list[str]
    generated_at: str
    hours: list[ForecastHourOut]
    lowest: ForecastLowestOut


@dataclass(frozen=True)
class CandidateObservation:
    """Resolved AQI observation candidate ready for verdict computation."""

    source_id: Literal["cpcb", "open_meteo"]
    source_label: Literal["Measured", "Modelled", "Estimated"]
    station_name: str | None
    city: str | None
    distance_km: float | None
    observed_at: datetime
    aqi_result: OverallAqiResult
    served_from_cache: bool
