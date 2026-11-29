"""Chat service helpers for air context fetching, grounding note, and message storage."""

import json
import logging
import time
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Literal

from fastapi import status
from sqlmodel import Session, col, select

from app.ai.gateway import GatewayResult
from app.api.errors import ApiStatusError
from app.aqi.pipeline import (
    AirForecastResponse,
    AirQualityResponse,
    CpcbCircuitBreaker,
    to_utc_iso,
)
from app.config import Settings
from app.db.models import Conversation, Location, Message
from app.providers.base import ProviderError

logger = logging.getLogger("purvai")

MAX_CHAT_MESSAGE_LEN = 500
MAX_STORED_ASSISTANT_LEN = 600
FORECAST_HOURS_WINDOW = 12
MS_PER_SECOND = 1000
MINUTES_PER_HOUR = 60


async def fetch_chat_air_and_forecast(
    session: Session,
    *,
    settings: Settings,
    primary_loc: Location,
    household_header: str | None,
    cpcb_breaker: CpcbCircuitBreaker | None,
    get_air_fn: Callable[..., Awaitable[AirQualityResponse]],
    get_forecast_fn: Callable[..., Awaitable[AirForecastResponse]],
) -> tuple[AirQualityResponse, AirForecastResponse | None, int]:
    """Fetch current air quality and forecast snapshot for Ask Purvai context."""
    air_start = time.perf_counter()
    try:
        air = await get_air_fn(
            session,
            settings=settings,
            lat=primary_loc.lat,
            lon=primary_loc.lon,
            household_header=household_header,
            cpcb_breaker=cpcb_breaker,
            prefer_cache=True,
        )
    except ProviderError as exc:
        raise ApiStatusError(
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="PROVIDER_UNAVAILABLE",
            message="Air quality data is temporarily unavailable. Please try again shortly.",
        ) from exc

    try:
        forecast: AirForecastResponse | None = await get_forecast_fn(
            session,
            settings=settings,
            lat=primary_loc.lat,
            lon=primary_loc.lon,
            hours=FORECAST_HOURS_WINDOW,
        )
    except ProviderError:
        forecast = None
    return air, forecast, int((time.perf_counter() - air_start) * MS_PER_SECOND)


def persist_chat_messages(
    session: Session,
    *,
    household_id: str,
    now: datetime,
    user_text: str,
    assistant_text: str,
    generated_by: Literal["gemini", "groq", "template"],
) -> None:
    """Append user and assistant messages when save_chat opt-in is enabled."""
    convo = session.exec(
        select(Conversation)
        .where(Conversation.household_id == household_id)
        .order_by(col(Conversation.id).asc())
    ).first()
    ts_iso = to_utc_iso(now)
    if convo is None:
        convo = Conversation(household_id=household_id, started_at=ts_iso)
        session.add(convo)
        session.flush()
    assert convo.id is not None
    session.add(
        Message(
            conversation_id=convo.id,
            role="user",
            text=user_text[:MAX_CHAT_MESSAGE_LEN],
            generated_by="user",
            created_at=ts_iso,
        )
    )
    session.add(
        Message(
            conversation_id=convo.id,
            role="assistant",
            text=assistant_text[:MAX_STORED_ASSISTANT_LEN],
            generated_by=generated_by,
            created_at=ts_iso,
        )
    )
    session.commit()


def compute_grounding_note(air: AirQualityResponse, answer: str) -> str | None:
    """Append server disclosure note when AI answer omits modelled or stale context."""
    answer_lower = answer.lower()
    parts: list[str] = []
    if air.source_label == "Modelled" and "modelled" not in answer_lower:
        parts.append("This is a modelled estimate.")
    if air.stale:
        age_hours = max(1, round(air.age_minutes / MINUTES_PER_HOUR))
        age_tokens = (
            f"{age_hours} hour",
            f"{age_hours} hr",
            f"{air.age_minutes} min",
            "hours old",
            "hour old",
            "minutes old",
        )
        if not any(tok in answer_lower for tok in age_tokens):
            unit = "hour" if age_hours == 1 else "hours"
            parts.append(f"Data is {age_hours} {unit} old.")
    return " ".join(parts) if parts else None


def log_chat_timings(
    *,
    air_fetch_ms: int,
    context_build_ms: int,
    gateway_res: GatewayResult,
    total_start: float,
) -> None:
    """Emit structured debug timing metrics without prompts or answers."""
    logger.debug(
        json.dumps(
            {
                "event": "chat_stage_timings",
                "air_fetch_ms": air_fetch_ms,
                "context_build_ms": context_build_ms,
                "primary_provider_ms": gateway_res.primary_provider_ms,
                "fallback_provider_ms": gateway_res.fallback_provider_ms,
                "guard_ms": gateway_res.guard_ms,
                "total_ms": int((time.perf_counter() - total_start) * MS_PER_SECOND),
            }
        )
    )
