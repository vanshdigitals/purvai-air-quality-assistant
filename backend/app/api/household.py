"""Household persistence and demo header scoping endpoints."""

from fastapi import APIRouter, Request, status
from sqlmodel import Session

from app.api.errors import ApiStatusError
from app.api.household_schemas import (
    INDIA_LAT_MAX,
    INDIA_LAT_MIN,
    INDIA_LON_MAX,
    INDIA_LON_MIN,
    CommuteModeIn,
    HouseholdPutRequest,
    HouseholdResponse,
    LocationIn,
    MemberIn,
    SettingsIn,
)
from app.api.household_service import (
    build_household_response,
    find_household,
    parse_demo_household_header,
    purge_expired_demo_households,
    resolve_existing_household,
    upsert_household_graph,
)
from app.aqi.pipeline import to_utc_iso, utc_now

__all__ = [
    "INDIA_LAT_MAX",
    "INDIA_LAT_MIN",
    "INDIA_LON_MAX",
    "INDIA_LON_MIN",
    "CommuteModeIn",
    "HouseholdPutRequest",
    "HouseholdResponse",
    "LocationIn",
    "MemberIn",
    "SettingsIn",
    "_find_household",
    "get_household",
    "parse_demo_household_header",
    "purge_expired_demo_households",
    "put_household",
    "resolve_existing_household",
    "router",
]

router = APIRouter()
_find_household = find_household


@router.get("/household", response_model=HouseholdResponse)
async def get_household(request: Request) -> HouseholdResponse:
    """Return the active household profile, or 404 before onboarding."""
    settings = request.app.state.settings
    engine = request.app.state.engine
    demo_id = parse_demo_household_header(request) if settings.purvai_mode == "demo" else None
    now_iso = to_utc_iso(utc_now())

    with Session(engine) as session:
        household = find_household(
            session, mode=settings.purvai_mode, demo_id=demo_id, now_iso=now_iso
        )
        if household is None:
            raise ApiStatusError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="HOUSEHOLD_NOT_FOUND",
                message="No household profile found.",
            )
        return build_household_response(session, household)


@router.put("/household", response_model=HouseholdResponse)
async def put_household(request: Request, body: HouseholdPutRequest) -> HouseholdResponse:
    """Create or replace household members, settings, and primary location."""
    if not (
        INDIA_LAT_MIN <= body.location.lat <= INDIA_LAT_MAX
        and INDIA_LON_MIN <= body.location.lon <= INDIA_LON_MAX
    ):
        raise ApiStatusError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="UNSUPPORTED_REGION",
            message="Purvai currently supports locations in India.",
        )

    settings = request.app.state.settings
    engine = request.app.state.engine
    demo_id = parse_demo_household_header(request) if settings.purvai_mode == "demo" else None

    with Session(engine) as session:
        return upsert_household_graph(
            session, mode=settings.purvai_mode, demo_id=demo_id, body=body
        )
