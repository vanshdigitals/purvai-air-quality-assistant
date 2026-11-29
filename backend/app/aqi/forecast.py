"""Hourly AQI forecast pipeline backed by Open-Meteo CAMS and 30-min SQLite cache."""

from datetime import datetime

import httpx
from sqlmodel import Session, select

from app.aqi.cache import upsert_observation
from app.aqi.calculator import category_for_aqi, compute_overall_aqi
from app.aqi.schemas import (
    CACHE_TTL,
    COORD_DECIMALS,
    DEFAULT_FORECAST_HOURS,
    AirForecastResponse,
    ForecastHourOut,
    ForecastLowestOut,
    parse_utc_iso,
    to_utc_iso,
    utc_now,
)
from app.config import Settings
from app.db.models import AqiObservation
from app.providers.base import ProviderError
from app.providers.open_meteo import OpenMeteoHourlyPoint, fetch_open_meteo_forecast


def _load_cached_forecast_hours(
    session: Session, lat_r: float, lon_r: float, current: datetime
) -> tuple[list[ForecastHourOut], int | None]:
    cached = session.exec(
        select(AqiObservation)
        .where(
            AqiObservation.source_id == "open_meteo",
            AqiObservation.kind == "forecast",
            AqiObservation.lat_r == lat_r,
            AqiObservation.lon_r == lon_r,
        )
        .order_by(AqiObservation.fetched_at.desc())  # type: ignore[attr-defined]
    ).first()
    if cached is None or (current - parse_utc_iso(cached.fetched_at)) > CACHE_TTL:
        return [], None

    raw_hours = cached.pollutants.get("hours")
    if not isinstance(raw_hours, list):
        return [], None
    hours = [
        ForecastHourOut.model_validate(entry)
        for entry in raw_hours
        if isinstance(entry, dict) and isinstance(entry.get("time"), str)
    ]
    return hours, cached.id


async def _fetch_and_store_forecast_hours(
    session: Session,
    *,
    settings: Settings,
    lat: float,
    lon: float,
    current: datetime,
    http_client: httpx.AsyncClient | None,
) -> tuple[list[ForecastHourOut], int | None]:
    raw_points: list[OpenMeteoHourlyPoint] = await fetch_open_meteo_forecast(
        lat,
        lon,
        fake_providers=settings.purvai_fake_providers,
        now=current,
        client=http_client,
    )
    computed_hours: list[ForecastHourOut] = []
    for pt in raw_points:
        aqi_res = compute_overall_aqi(pt.pollutants)
        if aqi_res is not None:
            computed_hours.append(
                ForecastHourOut(
                    time=to_utc_iso(pt.time),
                    aqi=aqi_res.aqi,
                    aqi_is_floor=aqi_res.aqi_is_floor,
                    category=aqi_res.category,
                    dominant_pollutant=aqi_res.dominant_pollutant,
                )
            )
    if not computed_hours:
        raise ProviderError("Open-Meteo forecast yielded no valid AQI hours")

    stored = upsert_observation(
        session,
        source_id="open_meteo",
        station_id=None,
        lat_r=round(lat, COORD_DECIMALS),
        lon_r=round(lon, COORD_DECIMALS),
        observed_at_iso=computed_hours[0].time,
        kind="forecast",
        source_label="Modelled",
        pollutants_payload={"hours": [h.model_dump() for h in computed_hours]},
        aqi=computed_hours[0].aqi,
        fetched_at_iso=to_utc_iso(current),
    )
    session.commit()
    session.refresh(stored)
    return computed_hours, stored.id


async def get_hourly_forecast_points(
    session: Session,
    *,
    settings: Settings,
    lat: float,
    lon: float,
    now: datetime | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> tuple[list[ForecastHourOut], int | None]:
    """Load or fetch 48-hour forecast points with 30-min SQLite caching."""
    current = now or utc_now()
    cached_hours, obs_id = _load_cached_forecast_hours(
        session, round(lat, COORD_DECIMALS), round(lon, COORD_DECIMALS), current
    )
    if cached_hours:
        return cached_hours, obs_id
    return await _fetch_and_store_forecast_hours(
        session,
        settings=settings,
        lat=lat,
        lon=lon,
        current=current,
        http_client=http_client,
    )


async def get_air_forecast(
    session: Session,
    *,
    settings: Settings,
    lat: float,
    lon: float,
    hours: int = DEFAULT_FORECAST_HOURS,
    http_client: httpx.AsyncClient | None = None,
) -> AirForecastResponse:
    """Return modelled hourly CPCB AQI forecast and lowest hour summary."""
    now = utc_now()
    all_hours, _ = await get_hourly_forecast_points(
        session,
        settings=settings,
        lat=lat,
        lon=lon,
        now=now,
        http_client=http_client,
    )
    current_hour = now.replace(minute=0, second=0, microsecond=0)
    upcoming = [h for h in all_hours if parse_utc_iso(h.time) >= current_hour][:hours]
    if not upcoming:
        upcoming = all_hours[:hours]
    if not upcoming:
        raise ProviderError("No forecast hours available")

    lowest_pt = min(upcoming, key=lambda h: h.aqi)
    return AirForecastResponse(
        scale="CPCB_NAQI",
        source_label="Modelled",
        indicative=True,
        attribution=["Open-Meteo", "CAMS"],
        generated_at=to_utc_iso(now),
        hours=upcoming,
        lowest=ForecastLowestOut(
            time=lowest_pt.time,
            aqi=lowest_pt.aqi,
            category=category_for_aqi(lowest_pt.aqi),
        ),
    )
