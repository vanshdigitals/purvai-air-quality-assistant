"""Stale SQLite fallback lookup when live CPCB and Open-Meteo providers fail."""

from datetime import datetime
from typing import Literal, cast

from sqlmodel import Session, select

from app.aqi.cache import extract_pollutants_and_meta, select_best_cpcb_from_rows
from app.aqi.calculator import compute_overall_aqi
from app.aqi.schemas import (
    COORD_DECIMALS,
    CPCB_MAX_DISTANCE_KM,
    DIST_DECIMALS,
    CandidateObservation,
    parse_utc_iso,
)
from app.db.models import AqiObservation
from app.providers.base import haversine_km


def _cell_row_to_candidate(
    row: AqiObservation, req_lat: float, req_lon: float
) -> CandidateObservation | None:
    values, station_name, city, s_lat, s_lon = extract_pollutants_and_meta(row.pollutants)
    aqi_res = compute_overall_aqi(values)
    if aqi_res is None:
        return None
    dist: float | None = None
    if row.source_id == "cpcb":
        st_lat = s_lat if s_lat is not None else row.lat_r
        st_lon = s_lon if s_lon is not None else row.lon_r
        dist = round(haversine_km(req_lat, req_lon, st_lat, st_lon), DIST_DECIMALS)
        if dist > CPCB_MAX_DISTANCE_KM:
            return None
    return CandidateObservation(
        source_id=cast(Literal["cpcb", "open_meteo"], row.source_id),
        source_label=cast(Literal["Measured", "Modelled", "Estimated"], row.source_label),
        station_name=station_name if row.source_id == "cpcb" else None,
        city=city if row.source_id == "cpcb" else None,
        distance_km=dist,
        observed_at=parse_utc_iso(row.observed_at),
        aqi_result=aqi_res,
        served_from_cache=True,
    )


def _query_ordered_current_rows(
    session: Session,
    *,
    lat_r: float | None = None,
    lon_r: float | None = None,
    cpcb_only: bool = False,
) -> list[AqiObservation]:
    stmt = select(AqiObservation).where(
        AqiObservation.kind == "current",
        AqiObservation.aqi.is_not(None),  # type: ignore[union-attr]
    )
    if lat_r is not None and lon_r is not None:
        stmt = stmt.where(AqiObservation.lat_r == lat_r, AqiObservation.lon_r == lon_r)
    if cpcb_only:
        stmt = stmt.where(AqiObservation.source_id == "cpcb")
    stmt = stmt.order_by(
        AqiObservation.observed_at.desc(),  # type: ignore[attr-defined]
        AqiObservation.fetched_at.desc(),  # type: ignore[attr-defined]
    )
    return list(session.exec(stmt).all())


def try_fallback_cache(
    session: Session,
    *,
    req_lat: float,
    req_lon: float,
    now: datetime,
) -> CandidateObservation | None:
    """Fall back to latest stored observation in SQLite when live providers fail."""
    rows = _query_ordered_current_rows(
        session, lat_r=round(req_lat, COORD_DECIMALS), lon_r=round(req_lon, COORD_DECIMALS)
    )
    for row in rows:
        cand = _cell_row_to_candidate(row, req_lat, req_lon)
        if cand is not None:
            return cand

    cpcb_rows = _query_ordered_current_rows(session, cpcb_only=True)
    return select_best_cpcb_from_rows(
        cpcb_rows,
        req_lat=req_lat,
        req_lon=req_lon,
        now=now,
        require_fresh=False,
        served_from_cache=True,
    )
