"""Live AQI source fetchers for CPCB stations and Open-Meteo current air quality."""

import json
import logging
from datetime import datetime
from typing import Literal

import httpx
from sqlmodel import Session

from app.aqi.breakpoints import PollutantId
from app.aqi.cache import (
    find_fresh_cpcb_cached,
    find_fresh_open_meteo_cached,
    upsert_observation,
)
from app.aqi.calculator import compute_overall_aqi
from app.aqi.schemas import (
    COORD_DECIMALS,
    CPCB_MAX_DISTANCE_KM,
    DIST_DECIMALS,
    FRESHNESS_LIMIT,
    CandidateObservation,
    CpcbCircuitBreaker,
    to_utc_iso,
    utc_now,
)
from app.config import Settings
from app.providers.base import CpcbStationReading, ProviderError, haversine_km
from app.providers.cpcb import fetch_cpcb_stations
from app.providers.open_meteo import fetch_open_meteo_current

logger = logging.getLogger("purvai")

_missing_cpcb_key_warned = False


def select_best_cpcb_from_readings(
    readings: list[CpcbStationReading],
    *,
    req_lat: float,
    req_lon: float,
    now: datetime,
) -> CandidateObservation | None:
    """Select the nearest fresh CPCB station reading within 10 km."""
    best: tuple[float, CandidateObservation] | None = None
    for reading in readings:
        dist = haversine_km(req_lat, req_lon, reading.lat, reading.lon)
        if dist > CPCB_MAX_DISTANCE_KM or (now - reading.observed_at) > FRESHNESS_LIMIT:
            continue
        aqi_res = compute_overall_aqi(reading.pollutants)
        if aqi_res is None:
            continue

        source_label: Literal["Measured", "Estimated"] = (
            "Measured" if aqi_res.meets_three_pollutant_rule else "Estimated"
        )
        candidate = CandidateObservation(
            source_id="cpcb",
            source_label=source_label,
            station_name=reading.station_name,
            city=reading.city,
            distance_km=round(dist, DIST_DECIMALS),
            observed_at=reading.observed_at,
            aqi_result=aqi_res,
            served_from_cache=False,
        )
        if best is None or dist < best[0]:
            best = (dist, candidate)

    return best[1] if best is not None else None


def _persist_cpcb_readings(
    session: Session, readings: list[CpcbStationReading], fetched_at: datetime
) -> None:
    fetched_iso = to_utc_iso(fetched_at)
    for reading in readings:
        aqi_res = compute_overall_aqi(reading.pollutants)
        label: Literal["Measured", "Estimated"] = (
            "Measured" if aqi_res and aqi_res.meets_three_pollutant_rule else "Estimated"
        )
        payload: dict[str, object] = {
            "values": dict(reading.pollutants),
            "station_name": reading.station_name,
            "city": reading.city,
            "lat": reading.lat,
            "lon": reading.lon,
        }
        upsert_observation(
            session,
            source_id="cpcb",
            station_id=reading.station_id,
            lat_r=round(reading.lat, COORD_DECIMALS),
            lon_r=round(reading.lon, COORD_DECIMALS),
            observed_at_iso=to_utc_iso(reading.observed_at),
            kind="current",
            source_label=label,
            pollutants_payload=payload,
            aqi=aqi_res.aqi if aqi_res else None,
            fetched_at_iso=fetched_iso,
        )
    session.commit()


def get_cpcb_status(
    settings: Settings, cpcb_breaker: CpcbCircuitBreaker | None
) -> tuple[bool, bool, str | None]:
    """Return CPCB status flags (configured, breaker_open, last_success_at) without secrets."""
    configured = bool(settings.data_gov_in_api_key is not None or settings.purvai_fake_providers)
    breaker_open = cpcb_breaker is not None and cpcb_breaker.state() == "open"
    last_success = (
        to_utc_iso(cpcb_breaker.last_success_at)
        if cpcb_breaker is not None and cpcb_breaker.last_success_at is not None
        else None
    )
    return configured, breaker_open, last_success


def _resolve_cpcb_key(settings: Settings, *, warn_once: bool) -> str | None:
    global _missing_cpcb_key_warned
    if settings.data_gov_in_api_key is None and not settings.purvai_fake_providers:
        if warn_once and not _missing_cpcb_key_warned:
            logger.warning(json.dumps({"event": "cpcb_api_key_missing"}))
            _missing_cpcb_key_warned = True
        return None
    return (
        settings.data_gov_in_api_key.get_secret_value()
        if settings.data_gov_in_api_key is not None
        else ""
    )


async def _fetch_cpcb_with_breaker(
    settings: Settings,
    *,
    now: datetime,
    http_client: httpx.AsyncClient | None,
    cpcb_breaker: CpcbCircuitBreaker | None,
    warn_missing_key: bool,
    failure_event: str,
) -> list[CpcbStationReading] | None:
    if cpcb_breaker is not None and cpcb_breaker.should_skip(now):
        logger.debug(json.dumps({"event": "cpcb_breaker_skip"}))
        return None
    api_key = _resolve_cpcb_key(settings, warn_once=warn_missing_key)
    if api_key is None:
        return None

    try:
        readings = await fetch_cpcb_stations(
            api_key,
            client=http_client,
            timeout_s=settings.cpcb_timeout_s,
            fake_providers=settings.purvai_fake_providers,
            now=now,
        )
    except ProviderError as exc:
        if cpcb_breaker is not None:
            cpcb_breaker.record_failure(now)
        logger.warning(json.dumps({"event": failure_event, "reason": str(exc)}))
        return None

    if cpcb_breaker is not None:
        cpcb_breaker.record_success(now)
    return readings


async def try_cpcb(
    session: Session,
    *,
    settings: Settings,
    req_lat: float,
    req_lon: float,
    now: datetime,
    http_client: httpx.AsyncClient | None,
    cpcb_breaker: CpcbCircuitBreaker | None = None,
) -> CandidateObservation | None:
    """Return warm cached CPCB reading or fetch live CPCB stations within 10 km."""
    cached = find_fresh_cpcb_cached(session, req_lat=req_lat, req_lon=req_lon, now=now)
    if cached is not None:
        return cached

    readings = await _fetch_cpcb_with_breaker(
        settings,
        now=now,
        http_client=http_client,
        cpcb_breaker=cpcb_breaker,
        warn_missing_key=True,
        failure_event="cpcb_fetch_failed",
    )
    if readings is None:
        return None

    _persist_cpcb_readings(session, readings, now)
    return select_best_cpcb_from_readings(readings, req_lat=req_lat, req_lon=req_lon, now=now)


async def refresh_cpcb_in_background(
    session: Session,
    *,
    settings: Settings,
    cpcb_breaker: CpcbCircuitBreaker | None = None,
    http_client: httpx.AsyncClient | None = None,
    now: datetime | None = None,
) -> int:
    """Refresh CPCB station cache outside user request paths (never blocks callers)."""
    current = now or utc_now()
    readings = await _fetch_cpcb_with_breaker(
        settings,
        now=current,
        http_client=http_client,
        cpcb_breaker=cpcb_breaker,
        warn_missing_key=False,
        failure_event="cpcb_background_refresh_failed",
    )
    if readings is None:
        return 0
    _persist_cpcb_readings(session, readings, current)
    return len(readings)


def _persist_open_meteo_reading(
    session: Session,
    *,
    req_lat: float,
    req_lon: float,
    observed_at: datetime,
    pollutants: dict[PollutantId, float],
    now: datetime,
) -> CandidateObservation | None:
    aqi_res = compute_overall_aqi(pollutants)
    if aqi_res is None:
        return None
    source_label: Literal["Modelled", "Estimated"] = (
        "Modelled" if aqi_res.meets_three_pollutant_rule else "Estimated"
    )
    upsert_observation(
        session,
        source_id="open_meteo",
        station_id=None,
        lat_r=round(req_lat, COORD_DECIMALS),
        lon_r=round(req_lon, COORD_DECIMALS),
        observed_at_iso=to_utc_iso(observed_at),
        kind="current",
        source_label=source_label,
        pollutants_payload={"values": dict(pollutants)},
        aqi=aqi_res.aqi,
        fetched_at_iso=to_utc_iso(now),
    )
    session.commit()
    return CandidateObservation(
        source_id="open_meteo",
        source_label=source_label,
        station_name=None,
        city=None,
        distance_km=None,
        observed_at=observed_at,
        aqi_result=aqi_res,
        served_from_cache=False,
    )


async def try_open_meteo(
    session: Session,
    *,
    settings: Settings,
    req_lat: float,
    req_lon: float,
    now: datetime,
    http_client: httpx.AsyncClient | None,
) -> CandidateObservation | None:
    """Return warm cached or live Open-Meteo current observation for the requested cell."""
    cached = find_fresh_open_meteo_cached(session, req_lat=req_lat, req_lon=req_lon, now=now)
    if cached is not None:
        return cached
    try:
        reading = await fetch_open_meteo_current(
            req_lat,
            req_lon,
            fake_providers=settings.purvai_fake_providers,
            now=now,
            client=http_client,
        )
    except ProviderError as exc:
        logger.warning(json.dumps({"event": "open_meteo_fetch_failed", "reason": str(exc)}))
        return None
    return _persist_open_meteo_reading(
        session,
        req_lat=req_lat,
        req_lon=req_lon,
        observed_at=reading.observed_at,
        pollutants=dict(reading.pollutants),
        now=now,
    )
