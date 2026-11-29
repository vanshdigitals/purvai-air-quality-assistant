"""Local SQLite online backup, listing, verification, and atomic restore helpers."""

from __future__ import annotations

import os
import re
import shutil
import sqlite3
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import status
from sqlalchemy import Engine

from app.api.errors import ApiStatusError
from app.db.engine import run_quick_check
from app.db.models import utc_now_iso

MAX_BACKUPS_RETAINED = 7
EXPECTED_ALEMBIC_VERSION = "0003_emission_factor_seed"
_BACKUP_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+\.db$")


def ensure_backups_dir(db_path: Path) -> Path:
    """Create and return the sibling backups directory for the SQLite database."""
    bdir = db_path.parent / "backups"
    bdir.mkdir(parents=True, exist_ok=True)
    return bdir


def sqlite_online_backup(src_path: Path, dst_path: Path) -> None:
    """Copy SQLite database safely using the online backup API."""
    src = sqlite3.connect(str(src_path))
    dst = sqlite3.connect(str(dst_path))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def create_local_backup(db_path: Path) -> dict[str, Any]:
    """Create a timestamped SQLite backup and prune beyond MAX_BACKUPS_RETAINED."""
    bdir = ensure_backups_dir(db_path)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    target = bdir / f"purvai-{stamp}.db"
    counter = 1
    while target.exists():
        target = bdir / f"purvai-{stamp}-{counter}.db"
        counter += 1

    sqlite_online_backup(db_path, target)

    backups = sorted(bdir.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in backups[MAX_BACKUPS_RETAINED:]:
        old.unlink(missing_ok=True)

    return {
        "filename": target.name,
        "byte_size": target.stat().st_size,
        "created_at": utc_now_iso(),
    }


def list_local_backups(db_path: Path) -> list[dict[str, Any]]:
    """Return local backup metadata sorted newest first."""
    bdir = ensure_backups_dir(db_path)
    backups = sorted(bdir.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [
        {
            "filename": p.name,
            "byte_size": p.stat().st_size,
            "created_at": datetime.fromtimestamp(p.stat().st_mtime, tz=UTC)
            .replace(microsecond=0)
            .isoformat()
            .replace("+00:00", "Z"),
        }
        for p in backups
    ]


def _resolve_backup_path(bdir: Path, filename: str) -> Path:
    if not _BACKUP_NAME_RE.match(filename) or "/" in filename or "\\" in filename:
        raise ApiStatusError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="BAD_REQUEST",
            message="Invalid backup filename.",
        )

    candidate = (bdir / filename).resolve()
    if not candidate.is_relative_to(bdir.resolve()):
        raise ApiStatusError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="BAD_REQUEST",
            message="Invalid backup path.",
        )
    if not candidate.is_file():
        raise ApiStatusError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Backup '{filename}' not found.",
        )
    return candidate


def _verify_sqlite_backup(copy_path: Path) -> None:
    conn = sqlite3.connect(str(copy_path))
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()
        if not integrity or integrity[0] != "ok":
            raise ApiStatusError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="VALIDATION_ERROR",
                message="Backup failed SQLite integrity_check.",
            )
        alembic_row = conn.execute("SELECT version_num FROM alembic_version LIMIT 1").fetchone()
        if not alembic_row or alembic_row[0] != EXPECTED_ALEMBIC_VERSION:
            raise ApiStatusError(
                status_code=status.HTTP_409_CONFLICT,
                code="SCHEMA_MISMATCH",
                message="Backup alembic_version does not match current schema.",
            )
    except sqlite3.DatabaseError as exc:
        raise ApiStatusError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="VALIDATION_ERROR",
            message=f"Invalid SQLite backup: {exc}",
        ) from exc
    finally:
        conn.close()


def verify_and_restore_backup(db_path: Path, engine: Engine, filename: str) -> dict[str, str]:
    """Verify backup integrity/schema and atomically swap it into place."""
    bdir = ensure_backups_dir(db_path)
    candidate = _resolve_backup_path(bdir, filename)

    with tempfile.TemporaryDirectory() as td:
        tmp_copy = Path(td) / "verify.db"
        shutil.copy2(candidate, tmp_copy)
        _verify_sqlite_backup(tmp_copy)

        safety = bdir / f"purvai-pre-restore-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}.db"
        sqlite_online_backup(db_path, safety)

        engine.dispose()
        for suffix in ("-wal", "-shm"):
            Path(f"{db_path}{suffix}").unlink(missing_ok=True)
        os.replace(tmp_copy, db_path)

        if not run_quick_check(engine):
            raise ApiStatusError(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                code="INTERNAL_ERROR",
                message="Restored database failed quick_check.",
            )

    return {"restored": filename, "status": "ok"}
