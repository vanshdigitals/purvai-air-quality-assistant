"""Data export, import, local backup/restore, and clear-data endpoints (FR-14, FR-15)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Session

from app.api.errors import ApiStatusError
from app.api.household import parse_demo_household_header, resolve_existing_household
from app.db.backup import (
    create_local_backup,
    list_local_backups,
    verify_and_restore_backup,
)
from app.db.data_transfer import (
    apply_import_bundle,
    build_export_payload,
    parse_import_bundle,
)

router = APIRouter()


class RestoreIn(BaseModel):
    """Body for POST /api/v1/db/restore."""

    model_config = ConfigDict(extra="forbid")

    filename: str = Field(min_length=1, max_length=120)


class ClearDataIn(BaseModel):
    """Body for DELETE /api/v1/data."""

    model_config = ConfigDict(extra="forbid")

    confirm: str


def _require_local_mode(request: Request) -> Path:
    settings = request.app.state.settings
    if settings.purvai_mode != "local":
        raise ApiStatusError(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="SERVICE_UNAVAILABLE",
            message="Database backup and restore are only available in local mode.",
        )
    return Path(settings.resolved_database_path)


@router.get("/data/export")
async def export_data(request: Request) -> JSONResponse:
    """Export household, locations, settings, and activities as schema v1 JSON."""
    engine = request.app.state.engine
    with Session(engine) as session:
        household, _, _ = resolve_existing_household(request, session)
        payload = build_export_payload(session, household)
    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": 'attachment; filename="purvai-export.json"'},
    )


@router.post("/data/import")
async def import_data(request: Request, dry_run: bool = False) -> dict[str, Any]:
    """Validate and optionally import a schema v1 JSON bundle in one transaction."""
    raw = await request.body()
    bundle, counts = parse_import_bundle(raw)
    if dry_run:
        return {"dry_run": True, "counts": counts}

    settings = request.app.state.settings
    engine = request.app.state.engine
    demo_id = parse_demo_household_header(request) if settings.purvai_mode == "demo" else None
    with Session(engine) as session:
        apply_import_bundle(session, bundle, mode=settings.purvai_mode, demo_id=demo_id)
    return {"dry_run": False, "imported": counts}


@router.post("/db/backup")
async def create_backup(request: Request) -> dict[str, Any]:
    """Create a timestamped SQLite online backup (local mode only, keeps last 7)."""
    db_path = _require_local_mode(request)
    return create_local_backup(db_path)


@router.get("/db/backups")
async def list_backups(request: Request) -> list[dict[str, Any]]:
    """List available local SQLite backups newest first (local mode only)."""
    db_path = _require_local_mode(request)
    return list_local_backups(db_path)


@router.post("/db/restore")
async def restore_backup(request: Request, body: RestoreIn) -> dict[str, str]:
    """Verify and atomically restore a local SQLite backup (local mode only)."""
    db_path = _require_local_mode(request)
    return verify_and_restore_backup(db_path, request.app.state.engine, body.filename)


@router.delete("/data")
async def clear_all_data(request: Request, body: ClearDataIn) -> dict[str, bool]:
    """Delete the current household and all cascaded records after explicit confirmation."""
    if body.confirm != "DELETE":
        raise ApiStatusError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="BAD_REQUEST",
            message='Confirmation body must be {"confirm": "DELETE"}.',
        )

    engine = request.app.state.engine
    with Session(engine) as session:
        household, _, _ = resolve_existing_household(request, session)
        session.delete(household)
        session.commit()

    return {"deleted": True}
