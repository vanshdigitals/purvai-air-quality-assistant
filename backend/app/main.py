"""Purvai FastAPI application factory."""

import json
import logging
from collections.abc import AsyncIterator, Callable, Generator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from datetime import timedelta
from pathlib import Path

from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from slowapi.middleware import SlowAPIMiddleware
from slowapi.wrappers import LimitGroup
from sqlalchemy import Engine
from sqlmodel import Session
from starlette.responses import Response as StarletteResponse
from starlette.types import Scope

from app.api.errors import register_exception_handlers
from app.api.household import purge_expired_demo_households
from app.api.middleware import RequestContextMiddleware, configure_json_logger
from app.api.rate_limit import get_rate_limit_key, limiter
from app.api.router import api_v1_router
from app.aqi.pipeline import CpcbCircuitBreaker, purge_old_observations, utc_now
from app.config import REPO_ROOT, Settings, get_settings
from app.db.engine import (
    apply_local_db_permissions,
    create_sqlite_engine,
    run_quick_check,
    session_generator,
)
from app.db.seed import seed_data_sources

BACKEND_ROOT = Path(__file__).resolve().parents[1]
ASSETS_CACHE_CONTROL = "public, max-age=31536000, immutable"
DEMO_PURGE_INTERVAL = timedelta(hours=1)


def run_migrations(db_path: Path) -> None:
    """Run Alembic upgrade head programmatically against the configured SQLite DB."""
    alembic_cfg = AlembicConfig(str(BACKEND_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path.as_posix()}")
    command.upgrade(alembic_cfg, "head")


def _configure_limiter(rate_limit_per_minute: int) -> None:
    limiter.reset()
    limiter._default_limits = [
        LimitGroup(
            f"{rate_limit_per_minute}/minute",
            get_rate_limit_key,
            None,
            False,
            None,
            None,
            None,
            1,
            False,
        )
    ]


def _build_lifespan(
    resolved_settings: Settings, db_path: Path, engine: Engine, logger: logging.Logger
) -> Callable[[FastAPI], AbstractAsyncContextManager[None]]:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            run_migrations(db_path)
            if resolved_settings.purvai_mode == "local":
                apply_local_db_permissions(db_path)
            with Session(engine) as session:
                seed_data_sources(session)
                purge_now = utc_now()
                purge_old_observations(session, purge_now)
                purge_expired_demo_households(session, purge_now)
                app.state.last_purge_at = purge_now
                app.state.last_demo_purge_at = purge_now
            db_ok = run_quick_check(engine)
            if not db_ok:
                logger.error(json.dumps({"event": "db_quick_check_failed"}))
            app.state.db_healthy = db_ok
        except Exception as exc:
            logger.error(json.dumps({"event": "db_startup_error", "error": type(exc).__name__}))
            app.state.db_healthy = False
        yield
        engine.dispose()

    return lifespan


def _add_app_middlewares(
    app: FastAPI, resolved_settings: Settings, engine: Engine, logger: logging.Logger
) -> None:
    if resolved_settings.purvai_mode == "local":
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[resolved_settings.cors_dev_origin],
            allow_credentials=False,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["*"],
        )
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(
        RequestContextMiddleware,
        mode=resolved_settings.purvai_mode,
        logger=logger,
    )

    @app.middleware("http")
    async def _hourly_demo_purge(request: Request, call_next: object) -> object:
        now = utc_now()
        last = getattr(app.state, "last_demo_purge_at", None)
        if last is None or (now - last) >= DEMO_PURGE_INTERVAL:
            with Session(engine) as session:
                purge_expired_demo_households(session, now)
            app.state.last_demo_purge_at = now
        return await call_next(request)  # type: ignore[operator]


class _ImmutableStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> StarletteResponse:
        resp = await super().get_response(path, scope)
        if resp.status_code == status.HTTP_200_OK:
            resp.headers["Cache-Control"] = ASSETS_CACHE_CONTROL
        return resp


def _mount_spa_routes(app: FastAPI) -> None:
    dist_dir = REPO_ROOT / "frontend" / "dist"
    assets_dir = dist_dir / "assets"
    if assets_dir.is_dir():
        app.mount(
            "/assets", _ImmutableStaticFiles(directory=str(assets_dir)), name="frontend-assets"
        )

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str) -> FileResponse:
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=f"Endpoint /{full_path} not found."
            )
        if not dist_dir.is_dir():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Frontend bundle not built."
            )
        candidate = (dist_dir / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(dist_dir.resolve()):
            return FileResponse(candidate)
        index_file = dist_dir / "index.html"
        if not index_file.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Frontend index.html not found."
            )
        return FileResponse(index_file, headers={"Cache-Control": "no-cache"})


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the FastAPI application instance."""
    resolved = settings or get_settings()
    if resolved.purvai_fake_providers and resolved.purvai_mode == "demo":
        raise RuntimeError("PURVAI_FAKE_PROVIDERS cannot be enabled when PURVAI_MODE=demo")

    logger = configure_json_logger(resolved.log_level)
    db_path = resolved.resolved_database_path
    engine = create_sqlite_engine(db_path)
    _configure_limiter(resolved.rate_limit_per_minute)

    app = FastAPI(
        title="Purvai API",
        version="0.1.0",
        lifespan=_build_lifespan(resolved, db_path, engine, logger),
    )
    app.state.settings = resolved
    app.state.engine = engine
    app.state.limiter = limiter
    app.state.db_healthy = False
    app.state.last_purge_at = None
    app.state.last_demo_purge_at = None
    app.state.geocode_cache = {}
    app.state.plan_ai_cache = {}
    app.state.cpcb_breaker = CpcbCircuitBreaker()

    register_exception_handlers(app)
    _add_app_middlewares(app, resolved, engine, logger)
    app.include_router(api_v1_router)
    _mount_spa_routes(app)
    return app


def get_db_session(request: Request) -> Generator[Session, None, None]:
    """FastAPI dependency yielding a SQLModel session."""
    yield from session_generator(request.app.state.engine)


app = create_app()
