"""SQLite cache lookup, persistence, purge, and household context helpers for AQI."""

from datetime import datetime
from typing import Literal, cast

from sqlalchemy import delete, func
from sqlmodel import Session, select

from app.aqi.breakpoints import POLLUTANT_TIE_ORDER, PollutantId
from app.aqi.calculator import compute_overall_aqi
from app.aqi.schemas import (
    CACHE_TTL,
    COORD_DECIMALS,
    CPCB_MAX_DISTANCE_KM,
    DIST_DECIMALS,
    FRESHNESS_LIMIT,
    RETENTION_LIMIT,
    CandidateObservation,
    parse_utc_iso,
    to_utc_iso,
    utc_now,
)
from app.db.models import AqiObservation, Household, Location, Member
from app.providers.base import haversine_km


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


def extract_pollutants_and_meta(
    stored: dict[str, object],
) -> tuple[dict[PollutantId, float], str | None, str | None, float | None, float | None]:
    """Unpack stored observation JSON into canonical pollutant dict and station metadata."""
    raw_values = stored.get("values") if isinstance(stored.get("values"), dict) else stored
    values: dict[PollutantId, float] = {}
    if isinstance(raw_values, dict):
        for p_key in POLLUTANT_TIE_ORDER:
            val = raw_values.get(p_key)
            if isinstance(val, int | float):
                values[p_key] = float(val)

    station_name = (
        str(stored["station_name"]) if isinstance(stored.get("station_name"), str) else None
    )
    city = str(stored["city"]) if isinstance(stored.get("city"), str) else None
    raw_lat = stored.get("lat")
    raw_lon = stored.get("lon")
    lat = float(raw_lat) if isinstance(raw_lat, int | float) else None
    lon = float(raw_lon) if isinstance(raw_lon, int | float) else None
    return values, station_name, city, lat, lon


def upsert_observation(
    session: Session,
    *,
    source_id: Literal["cpcb", "open_meteo"],
    station_id: str | None,
    lat_r: float,
    lon_r: float,
    observed_at_iso: str,
    kind: Literal["current", "forecast"],
    source_label: Literal["Measured", "Modelled", "Estimated"],
    pollutants_payload: dict[str, object],
    aqi: int | None,
    fetched_at_iso: str,
) -> AqiObservation:
    """Insert or update a cached AQI observation row keyed by source, cell, time, and kind."""
    existing = session.exec(
        select(AqiObservation).where(
            AqiObservation.source_id == source_id,
            AqiObservation.lat_r == lat_r,
            AqiObservation.lon_r == lon_r,
            AqiObservation.observed_at == observed_at_iso,
            AqiObservation.kind == kind,
        )
    ).first()

    if existing is None:
        obs = AqiObservation(
            source_id=source_id,
            station_id=station_id,
            lat_r=lat_r,
            lon_r=lon_r,
            observed_at=observed_at_iso,
            kind=kind,
            source_label=source_label,
            pollutants=pollutants_payload,
            aqi=aqi,
            fetched_at=fetched_at_iso,
        )
        session.add(obs)
        return obs

    existing.station_id = station_id
    existing.source_label = source_label
    existing.pollutants = pollutants_payload
    existing.aqi = aqi
    existing.fetched_at = fetched_at_iso
    return existing


def get_nearest_cached_cpcb_km(
    session: Session,
    lat: float,
    lon: float,
    now: datetime | None = None,
) -> float | None:
    """Return nearest CPCB station distance in km if the CPCB cache is warm (< 30 min)."""
    current = now or utc_now()
    latest_fetched_raw = session.exec(
        select(func.max(AqiObservation.fetched_at)).where(
            AqiObservation.source_id == "cpcb",
            AqiObservation.kind == "current",
        )
    ).one()
    if not isinstance(latest_fetched_raw, str):
        return None
    if (current - parse_utc_iso(latest_fetched_raw)) > CACHE_TTL:
        return None

    rows = list(
        session.exec(
            select(AqiObservation).where(
                AqiObservation.source_id == "cpcb",
                AqiObservation.kind == "current",
            )
        ).all()
    )
    if not rows:
        return None

    distances = [
        haversine_km(
            lat,
            lon,
            meta[3] if meta[3] is not None else row.lat_r,
            meta[4] if meta[4] is not None else row.lon_r,
        )
        for row in rows
        for meta in [extract_pollutants_and_meta(row.pollutants)]
    ]
    return round(min(distances), DIST_DECIMALS)


def _row_to_cpcb_candidate(
    row: AqiObservation,
    *,
    req_lat: float,
    req_lon: float,
    now: datetime,
    require_fresh: bool,
    served_from_cache: bool,
) -> tuple[float, CandidateObservation] | None:
    values, station_name, city, s_lat, s_lon = extract_pollutants_and_meta(row.pollutants)
    station_lat = s_lat if s_lat is not None else row.lat_r
    station_lon = s_lon if s_lon is not None else row.lon_r
    dist = haversine_km(req_lat, req_lon, station_lat, station_lon)
    if dist > CPCB_MAX_DISTANCE_KM:
        return None

    obs_dt = parse_utc_iso(row.observed_at)
    if require_fresh and (now - obs_dt) > FRESHNESS_LIMIT:
        return None

    aqi_res = compute_overall_aqi(values)
    if aqi_res is None:
        return None

    source_label: Literal["Measured", "Estimated"] = (
        "Measured" if aqi_res.meets_three_pollutant_rule else "Estimated"
    )
    candidate = CandidateObservation(
        source_id="cpcb",
        source_label=source_label,
        station_name=station_name or row.station_id,
        city=city,
        distance_km=round(dist, DIST_DECIMALS),
        observed_at=obs_dt,
        aqi_result=aqi_res,
        served_from_cache=served_from_cache,
    )
    return dist, candidate


def select_best_cpcb_from_rows(
    rows: list[AqiObservation],
    *,
    req_lat: float,
    req_lon: float,
    now: datetime,
    require_fresh: bool,
    served_from_cache: bool,
) -> CandidateObservation | None:
    """Pick closest valid CPCB observation row within 10 km."""
    best: tuple[float, CandidateObservation] | None = None
    for row in rows:
        item = _row_to_cpcb_candidate(
            row,
            req_lat=req_lat,
            req_lon=req_lon,
            now=now,
            require_fresh=require_fresh,
            served_from_cache=served_from_cache,
        )
        if item is not None and (best is None or item[0] < best[0]):
            best = item
    return best[1] if best is not None else None


def find_fresh_cpcb_cached(
    session: Session,
    *,
    req_lat: float,
    req_lon: float,
    now: datetime,
) -> CandidateObservation | None:
    """Return a warm (<30 min fetched) and fresh (<2 h observed) CPCB candidate if cached."""
    latest_fetched_raw = session.exec(
        select(func.max(AqiObservation.fetched_at)).where(
            AqiObservation.source_id == "cpcb",
            AqiObservation.kind == "current",
        )
    ).one()
    if not isinstance(latest_fetched_raw, str):
        return None
    if (now - parse_utc_iso(latest_fetched_raw)) > CACHE_TTL:
        return None

    cached_rows = list(
        session.exec(
            select(AqiObservation).where(
                AqiObservation.source_id == "cpcb",
                AqiObservation.kind == "current",
            )
        ).all()
    )
    return select_best_cpcb_from_rows(
        cached_rows,
        req_lat=req_lat,
        req_lon=req_lon,
        now=now,
        require_fresh=True,
        served_from_cache=False,
    )


def find_fresh_open_meteo_cached(
    session: Session,
    *,
    req_lat: float,
    req_lon: float,
    now: datetime,
) -> CandidateObservation | None:
    """Return a warm (<30 min fetched) Open-Meteo current observation if cached for the cell."""
    lat_r = round(req_lat, COORD_DECIMALS)
    lon_r = round(req_lon, COORD_DECIMALS)
    cached = session.exec(
        select(AqiObservation)
        .where(
            AqiObservation.source_id == "open_meteo",
            AqiObservation.kind == "current",
            AqiObservation.lat_r == lat_r,
            AqiObservation.lon_r == lon_r,
        )
        .order_by(AqiObservation.fetched_at.desc())  # type: ignore[attr-defined]
    ).first()
    if cached is None or (now - parse_utc_iso(cached.fetched_at)) > CACHE_TTL:
        return None

    values, _, _, _, _ = extract_pollutants_and_meta(cached.pollutants)
    aqi_res = compute_overall_aqi(values)
    if aqi_res is None:
        return None
    label: Literal["Modelled", "Estimated"] = (
        "Modelled" if aqi_res.meets_three_pollutant_rule else "Estimated"
    )
    return CandidateObservation(
        source_id="open_meteo",
        source_label=label,
        station_name=None,
        city=None,
        distance_km=None,
        observed_at=parse_utc_iso(cached.observed_at),
        aqi_result=aqi_res,
        served_from_cache=False,
    )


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


def try_fallback_cache(
    session: Session,
    *,
    req_lat: float,
    req_lon: float,
    now: datetime,
) -> CandidateObservation | None:
    """Fall back to latest stored observation in SQLite when live providers fail."""
    lat_r = round(req_lat, COORD_DECIMALS)
    lon_r = round(req_lon, COORD_DECIMALS)
    rows = list(
        session.exec(
            select(AqiObservation)
            .where(
                AqiObservation.kind == "current",
                AqiObservation.lat_r == lat_r,
                AqiObservation.lon_r == lon_r,
                AqiObservation.aqi.is_not(None),  # type: ignore[union-attr]
            )
            .order_by(
                AqiObservation.observed_at.desc(),  # type: ignore[attr-defined]
                AqiObservation.fetched_at.desc(),  # type: ignore[attr-defined]
            )
        ).all()
    )
    for row in rows:
        cand = _cell_row_to_candidate(row, req_lat, req_lon)
        if cand is not None:
            return cand

    cpcb_rows = list(
        session.exec(
            select(AqiObservation)
            .where(
                AqiObservation.source_id == "cpcb",
                AqiObservation.kind == "current",
                AqiObservation.aqi.is_not(None),  # type: ignore[union-attr]
            )
            .order_by(
                AqiObservation.observed_at.desc(),  # type: ignore[attr-defined]
                AqiObservation.fetched_at.desc(),  # type: ignore[attr-defined]
            )
        ).all()
    )
    return select_best_cpcb_from_rows(
        cpcb_rows,
        req_lat=req_lat,
        req_lon=req_lon,
        now=now,
        require_fresh=False,
        served_from_cache=True,
    )
