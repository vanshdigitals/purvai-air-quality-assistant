"""AQI pipeline facade coordinating current observation, fallback, verdict, and forecast."""

from datetime import datetime
from pathlib import Path

import httpx
from sqlmodel import Session

from app.aqi.cache import (
    find_fresh_cpcb_cached,
    find_fresh_open_meteo_cached,
    get_nearest_cached_cpcb_km,
)
from app.aqi.fallback import try_fallback_cache
from app.aqi.forecast import get_air_forecast, get_hourly_forecast_points
from app.aqi.household_ctx import (
    purge_old_observations,
    resolve_household_context,
    resolve_household_members,
)
from app.aqi.schemas import (
    CACHE_TTL,
    CPCB_BREAKER_COOLDOWN,
    CPCB_MAX_DISTANCE_KM,
    FRESHNESS_LIMIT,
    RETENTION_LIMIT,
    SECONDS_PER_MINUTE,
    AirForecastResponse,
    AirQualityResponse,
    CandidateObservation,
    CpcbCircuitBreaker,
    ForecastHourOut,
    ForecastLowestOut,
    PollutantReadingOut,
    SourceMeta,
    parse_utc_iso,
    to_utc_iso,
    utc_now,
)
from app.aqi.sources import refresh_cpcb_in_background, try_cpcb, try_open_meteo
from app.config import Settings
from app.providers.base import ProviderError
from app.rules.engine import compute_verdict
from app.rules.grap import GrapInfo, resolve_grap

__all__ = [
    "CACHE_TTL",
    "CPCB_BREAKER_COOLDOWN",
    "CPCB_MAX_DISTANCE_KM",
    "FRESHNESS_LIMIT",
    "RETENTION_LIMIT",
    "AirForecastResponse",
    "AirQualityResponse",
    "CpcbCircuitBreaker",
    "ForecastHourOut",
    "ForecastLowestOut",
    "PollutantReadingOut",
    "SourceMeta",
    "get_air_forecast",
    "get_air_quality",
    "get_hourly_forecast_points",
    "get_nearest_cached_cpcb_km",
    "parse_utc_iso",
    "purge_old_observations",
    "refresh_cpcb_in_background",
    "resolve_household_context",
    "resolve_household_members",
    "to_utc_iso",
    "utc_now",
]


def _resolve_preferred_cached(
    session: Session, *, lat: float, lon: float, now: datetime
) -> CandidateObservation | None:
    candidate = find_fresh_cpcb_cached(session, req_lat=lat, req_lon=lon, now=now)
    if candidate is not None:
        return candidate
    return find_fresh_open_meteo_cached(session, req_lat=lat, req_lon=lon, now=now)


async def _resolve_candidate(
    session: Session,
    *,
    settings: Settings,
    lat: float,
    lon: float,
    now: datetime,
    http_client: httpx.AsyncClient | None,
    cpcb_breaker: CpcbCircuitBreaker | None,
    prefer_cache: bool,
) -> CandidateObservation:
    if prefer_cache:
        cached = _resolve_preferred_cached(session, lat=lat, lon=lon, now=now)
        if cached is not None:
            return cached

    candidate = await try_cpcb(
        session,
        settings=settings,
        req_lat=lat,
        req_lon=lon,
        now=now,
        http_client=http_client,
        cpcb_breaker=cpcb_breaker,
    )
    if candidate is not None:
        return candidate

    candidate = await try_open_meteo(
        session,
        settings=settings,
        req_lat=lat,
        req_lon=lon,
        now=now,
        http_client=http_client,
    )
    if candidate is not None:
        return candidate

    candidate = try_fallback_cache(session, req_lat=lat, req_lon=lon, now=now)
    if candidate is None:
        raise ProviderError("No air quality provider or cached observation available")
    return candidate


def _resolve_source_and_grap(
    candidate: CandidateObservation,
    primary_location: object,
    grap_path: Path | None,
) -> tuple[SourceMeta, list[str], GrapInfo | None]:
    location_cities: tuple[str | None, ...] = (
        (
            getattr(primary_location, "city", None),
            getattr(primary_location, "admin2", None),
            getattr(primary_location, "admin1", None),
        )
        if primary_location is not None
        else ()
    )
    is_cpcb = candidate.source_id == "cpcb"
    source = SourceMeta(
        provider="CPCB" if is_cpcb else "Open-Meteo (CAMS)",
        station=candidate.station_name if is_cpcb else None,
        distance_km=candidate.distance_km if is_cpcb else None,
    )
    attribution = ["CPCB", "data.gov.in"] if is_cpcb else ["Open-Meteo", "CAMS"]
    grap = resolve_grap(
        candidate.city if is_cpcb else None,
        config_path=grap_path,
        location_cities=location_cities,
    )
    return source, attribution, grap


def _build_air_quality_response(
    session: Session,
    *,
    candidate: CandidateObservation,
    settings: Settings,
    household_header: str | None,
    grap_path: Path | None,
    now: datetime,
) -> AirQualityResponse:
    age_seconds = max(0.0, (now - candidate.observed_at).total_seconds())
    _, member_kinds, primary_location = resolve_household_context(
        session, mode=settings.purvai_mode, household_header=household_header
    )
    source, attribution, grap = _resolve_source_and_grap(candidate, primary_location, grap_path)
    return AirQualityResponse(
        aqi=candidate.aqi_result.aqi,
        aqi_is_floor=candidate.aqi_result.aqi_is_floor,
        category=candidate.aqi_result.category,
        scale="CPCB_NAQI",
        source_label=candidate.source_label,
        source=source,
        observed_at=to_utc_iso(candidate.observed_at),
        age_minutes=int(age_seconds // SECONDS_PER_MINUTE),
        stale=age_seconds > FRESHNESS_LIMIT.total_seconds(),
        indicative=True,
        served_from_cache=candidate.served_from_cache,
        dominant_pollutant=candidate.aqi_result.dominant_pollutant,
        pollutants={
            pid: PollutantReadingOut(value=sub.value, unit=sub.unit, sub_index=sub.sub_index)
            for pid, sub in candidate.aqi_result.sub_indices.items()
        },
        verdict=compute_verdict(candidate.aqi_result.category, member_kinds),
        grap=grap,
        attribution=attribution,
    )


async def get_air_quality(
    session: Session,
    *,
    settings: Settings,
    lat: float,
    lon: float,
    household_header: str | None = None,
    http_client: httpx.AsyncClient | None = None,
    grap_path: Path | None = None,
    cpcb_breaker: CpcbCircuitBreaker | None = None,
    prefer_cache: bool = False,
) -> AirQualityResponse:
    """Execute AQI pipeline: cache (when preferred) / CPCB -> Open-Meteo -> SQLite -> verdict."""
    now = utc_now()
    candidate = await _resolve_candidate(
        session,
        settings=settings,
        lat=lat,
        lon=lon,
        now=now,
        http_client=http_client,
        cpcb_breaker=cpcb_breaker,
        prefer_cache=prefer_cache,
    )
    return _build_air_quality_response(
        session,
        candidate=candidate,
        settings=settings,
        household_header=household_header,
        grap_path=grap_path,
        now=now,
    )
