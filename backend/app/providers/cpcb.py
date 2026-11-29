"""CPCB data.gov.in client and parser (resource 3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69)."""

import asyncio
import hashlib
import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from app.aqi.breakpoints import PollutantId
from app.aqi.normalise import map_cpcb_pollutant, normalise_cpcb_value
from app.config import REPO_ROOT
from app.providers.base import CpcbStationReading, ProviderError

CPCB_RESOURCE_URL = "https://api.data.gov.in/resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"
IST_ZONE = ZoneInfo("Asia/Kolkata")
PAGE_LIMIT = 1000
PER_PAGE_TIMEOUT_S = 10.0
DEFAULT_CPCB_TIMEOUT_S = 20.0
COORD_KEY_DECIMALS = 6
STATION_ID_HEX_LEN = 12
FAKE_FRESHNESS_AGE_MIN = 30
FIXTURES_DIR = REPO_ROOT / "backend" / "tests" / "fixtures"


def _first_present(record: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in record and record[key] is not None:
            return record[key]
    return None


def _parse_float(raw: Any) -> float | None:
    if raw is None:
        return None
    if isinstance(raw, int | float):
        return float(raw)
    text = str(raw).strip()
    if not text or text.upper() in {"NA", "N/A", "NULL", "NONE", "-"}:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def parse_cpcb_timestamp(raw: Any) -> datetime | None:
    """Parse CPCB local Indian timestamp into a timezone-aware UTC datetime."""
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text or text.upper() in {"NA", "N/A"}:
        return None

    for fmt in ("%d-%m-%Y %H:%M:%S", "%d-%m-%Y %H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            naive = datetime.strptime(text, fmt)
            return naive.replace(tzinfo=IST_ZONE).astimezone(UTC)
        except ValueError:
            continue

    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=IST_ZONE).astimezone(UTC)
        return parsed.astimezone(UTC)
    except ValueError:
        return None


def _station_id_for(station_name: str, city: str, lat: float, lon: float) -> str:
    raw = f"{station_name.strip().lower()}|{city.strip().lower()}|{lat:.4f}|{lon:.4f}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:STATION_ID_HEX_LEN]


def _extract_record_fields(
    rec: dict[str, Any],
) -> tuple[str, str, str, float, float, datetime, PollutantId, float] | None:
    station_raw = _first_present(rec, "station", "station_name")
    lat = _parse_float(_first_present(rec, "latitude", "lat"))
    lon = _parse_float(_first_present(rec, "longitude", "lon", "lng"))
    observed_at = parse_cpcb_timestamp(_first_present(rec, "last_update", "updated_at"))
    pollutant = map_cpcb_pollutant(str(_first_present(rec, "pollutant_id", "pollutant") or ""))
    avg_val = _parse_float(_first_present(rec, "pollutant_avg", "avg_value", "avg"))
    if (
        not isinstance(station_raw, str)
        or not station_raw.strip()
        or lat is None
        or lon is None
        or observed_at is None
        or pollutant is None
        or avg_val is None
    ):
        return None

    unit_raw = _first_present(rec, "pollutant_unit", "unit")
    normalised = normalise_cpcb_value(
        pollutant, avg_val, str(unit_raw) if isinstance(unit_raw, str) else None
    )
    if normalised is None:
        return None

    city_raw = _first_present(rec, "city")
    state_raw = _first_present(rec, "state")
    return (
        station_raw.strip(),
        str(city_raw).strip() if isinstance(city_raw, str) else "",
        str(state_raw).strip() if isinstance(state_raw, str) else "",
        lat,
        lon,
        observed_at,
        pollutant,
        normalised,
    )


def parse_cpcb_records(records: list[dict[str, Any]]) -> list[CpcbStationReading]:
    """Group flat CPCB pollutant records by monitoring station."""
    grouped: dict[tuple[str, str, float, float], dict[str, Any]] = {}
    for rec in records:
        parsed = _extract_record_fields(rec)
        if parsed is None:
            continue
        station_name, city, state, lat, lon, observed_at, pollutant, val = parsed
        key = (station_name, city, round(lat, COORD_KEY_DECIMALS), round(lon, COORD_KEY_DECIMALS))
        entry = grouped.setdefault(
            key,
            {
                "station_name": station_name,
                "city": city,
                "state": state,
                "lat": lat,
                "lon": lon,
                "observed_at": observed_at,
                "pollutants": {},
            },
        )
        if observed_at > entry["observed_at"]:
            entry["observed_at"] = observed_at
        pollutants_map: dict[PollutantId, float] = entry["pollutants"]
        pollutants_map[pollutant] = val

    return [
        CpcbStationReading(
            station_id=_station_id_for(e["station_name"], e["city"], e["lat"], e["lon"]),
            station_name=e["station_name"],
            city=e["city"],
            state=e["state"],
            lat=e["lat"],
            lon=e["lon"],
            observed_at=e["observed_at"],
            pollutants=dict(e["pollutants"]),
        )
        for e in grouped.values()
    ]


def load_fake_cpcb_stations(
    *, now: datetime | None = None, fixtures_dir: Path | None = None
) -> list[CpcbStationReading]:
    """Load synthetic CPCB fixtures with timestamps shifted to now - 30 min."""
    base_dir = fixtures_dir or FIXTURES_DIR
    records: list[dict[str, Any]] = []
    for name in (
        "cpcb_noida_synthetic.json",
        "cpcb_delhi_synthetic.json",
        "cpcb_prayagraj_synthetic.json",
    ):
        payload = json.loads((base_dir / name).read_text(encoding="utf-8"))
        if isinstance(payload.get("records"), list):
            records.extend(rec for rec in payload["records"] if isinstance(rec, dict))

    fresh_time = (now or datetime.now(UTC)).replace(second=0, microsecond=0) - timedelta(
        minutes=FAKE_FRESHNESS_AGE_MIN
    )
    return [
        CpcbStationReading(
            station_id=r.station_id,
            station_name=r.station_name,
            city=r.city,
            state=r.state,
            lat=r.lat,
            lon=r.lon,
            observed_at=fresh_time,
            pollutants=r.pollutants,
        )
        for r in parse_cpcb_records(records)
    ]


async def _fetch_cpcb_page(
    http_client: httpx.AsyncClient,
    *,
    api_key: str,
    limit: int,
    offset: int,
    timeout_s: float,
) -> tuple[list[dict[str, Any]], int | None]:
    try:
        response = await http_client.get(
            CPCB_RESOURCE_URL,
            params={"api-key": api_key, "format": "json", "limit": limit, "offset": offset},
            timeout=min(PER_PAGE_TIMEOUT_S, timeout_s),
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise ProviderError("CPCB provider request failed") from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
        raise ProviderError("CPCB provider returned unexpected payload")
    batch = [rec for rec in payload["records"] if isinstance(rec, dict)]
    total = payload.get("total")
    return batch, total if isinstance(total, int) else None


async def fetch_cpcb_stations(
    api_key: str,
    *,
    client: httpx.AsyncClient | None = None,
    limit: int = PAGE_LIMIT,
    timeout_s: float = DEFAULT_CPCB_TIMEOUT_S,
    fake_providers: bool = False,
    now: datetime | None = None,
) -> list[CpcbStationReading]:
    """Fetch and paginate all CPCB station records within an overall timeout budget."""
    if fake_providers:
        return load_fake_cpcb_stations(now=now)

    all_records: list[dict[str, Any]] = []
    owns_client = client is None
    http_client = client or httpx.AsyncClient(timeout=timeout_s)

    async def _fetch_all_pages() -> None:
        offset = 0
        deadline = time.monotonic() + timeout_s
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ProviderError("CPCB provider timed out")
            batch, total = await _fetch_cpcb_page(
                http_client, api_key=api_key, limit=limit, offset=offset, timeout_s=remaining
            )
            all_records.extend(batch)
            offset += len(batch)
            if not batch or len(batch) < limit or (total is not None and offset >= total):
                break

    try:
        try:
            await asyncio.wait_for(_fetch_all_pages(), timeout=timeout_s)
        except TimeoutError as exc:
            raise ProviderError("CPCB provider timed out") from exc
    finally:
        if owns_client:
            await http_client.aclose()

    return parse_cpcb_records(all_records)
