"""Ask Purvai chat and conversation history endpoints."""

import time
from typing import Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import delete
from sqlmodel import Session, col, select

from app.ai.context import build_ai_context
from app.ai.gateway import GatewayResult, generate_chat_reply
from app.ai.schemas.v1.models import ChatReply, DataCitedLiteral, Recommendation
from app.api.chat_service import (
    MAX_CHAT_MESSAGE_LEN,
    MS_PER_SECOND,
    compute_grounding_note,
    fetch_chat_air_and_forecast,
    log_chat_timings,
    persist_chat_messages,
)
from app.api.household import resolve_existing_household
from app.api.rate_limit import limiter
from app.aqi.pipeline import AirQualityResponse, get_air_forecast, get_air_quality, utc_now
from app.db.models import Conversation, Message, SettingsRecord
from app.rules.catalogue import Category

router = APIRouter()

CONVERSATION_HISTORY_LIMIT = 50


class ChatRequest(BaseModel):
    """Validated body for POST /api/v1/chat."""

    model_config = ConfigDict(extra="forbid")

    message: str

    @field_validator("message")
    @classmethod
    def _validate_message(cls, raw: str) -> str:
        trimmed = raw.strip()
        if not trimmed or len(trimmed) > MAX_CHAT_MESSAGE_LEN:
            raise ValueError("message must be between 1 and 500 characters after trimming.")
        return trimmed


class ChatResponse(BaseModel):
    """Full POST /api/v1/chat response payload matching docs/API.md and docs/AI_SCHEMAS.md."""

    model_config = ConfigDict(frozen=True)

    schema_version: Literal["1.0"]
    verdict_level: Category
    answer: str
    data_cited: list[DataCitedLiteral]
    recommendations: list[Recommendation]
    needs_doctor_note: bool
    out_of_scope: bool
    generated_by: Literal["gemini", "groq", "template"]
    note: str | None = None
    grounding_note: str | None = None
    aqi: int
    category: str
    source_label: Literal["Measured", "Modelled", "Estimated"]
    observed_at: str
    age_minutes: int
    stale: bool
    grap_stage: str | None = None


class ConversationMessageOut(BaseModel):
    """Stored message row returned by GET /api/v1/conversations."""

    model_config = ConfigDict(frozen=True)

    id: int
    role: Literal["user", "assistant"]
    text: str
    generated_by: Literal["user", "gemini", "groq", "template"]
    created_at: str


class ConversationsResponse(BaseModel):
    """Response model for GET /api/v1/conversations."""

    model_config = ConfigDict(frozen=True)

    messages: list[ConversationMessageOut]


@router.post("/chat", response_model=ChatResponse)
@limiter.limit("20/minute")
async def post_chat(request: Request, body: ChatRequest) -> ChatResponse:
    """Answer an air-safety question using server context, guardrails, and fallback chain."""
    settings, engine = request.app.state.settings, request.app.state.engine
    total_start = time.perf_counter()

    with Session(engine) as session:
        household, member_kinds, primary_loc = resolve_existing_household(request, session)
        air, forecast, air_fetch_ms = await fetch_chat_air_and_forecast(
            session,
            settings=settings,
            primary_loc=primary_loc,
            household_header=request.headers.get("X-Purvai-Household"),
            cpcb_breaker=getattr(request.app.state, "cpcb_breaker", None),
            get_air_fn=get_air_quality,
            get_forecast_fn=get_air_forecast,
        )
        now = utc_now()
        ctx_start = time.perf_counter()
        context = build_ai_context(
            air=air,
            forecast=forecast,
            member_kinds=member_kinds,
            city=primary_loc.city,
            now_utc=now,
        )
        ctx_ms = int((time.perf_counter() - ctx_start) * MS_PER_SECOND)
        s_row = session.get(SettingsRecord, household.id)
        gateway_res = await generate_chat_reply(
            settings=settings,
            context=context,
            user_message=body.message,
            ai_enabled=bool(s_row.ai_enabled) if s_row is not None else True,
        )
        assert isinstance(gateway_res.data, ChatReply)
        reply = gateway_res.data
        log_chat_timings(
            air_fetch_ms=air_fetch_ms,
            context_build_ms=ctx_ms,
            gateway_res=gateway_res,
            total_start=total_start,
        )
        if bool(s_row.save_chat) if s_row is not None else False:
            persist_chat_messages(
                session,
                household_id=household.id,
                now=now,
                user_text=body.message,
                assistant_text=reply.answer,
                generated_by=gateway_res.generated_by,
            )

    return _build_chat_response(reply, air, gateway_res)


def _build_chat_response(
    reply: ChatReply, air: AirQualityResponse, gateway_res: GatewayResult
) -> ChatResponse:
    return ChatResponse(
        schema_version=reply.schema_version,
        verdict_level=reply.verdict_level,
        answer=reply.answer,
        data_cited=reply.data_cited,
        recommendations=reply.recommendations,
        needs_doctor_note=reply.needs_doctor_note,
        out_of_scope=reply.out_of_scope,
        generated_by=gateway_res.generated_by,
        note=gateway_res.note,
        grounding_note=compute_grounding_note(air, reply.answer),
        aqi=air.aqi,
        category=air.category,
        source_label=air.source_label,
        observed_at=air.observed_at,
        age_minutes=air.age_minutes,
        stale=air.stale,
        grap_stage=air.grap.stage if air.grap is not None else None,
    )


@router.get("/conversations", response_model=ConversationsResponse)
async def get_conversations(request: Request) -> ConversationsResponse:
    """Return the last 50 saved chat messages for the household, oldest first."""
    engine = request.app.state.engine
    with Session(engine) as session:
        household, _, _ = resolve_existing_household(request, session)
        rows = session.exec(
            select(Message)
            .join(Conversation, col(Message.conversation_id) == col(Conversation.id))
            .where(col(Conversation.household_id) == household.id)
            .order_by(col(Message.id).desc())
            .limit(CONVERSATION_HISTORY_LIMIT)
        ).all()
        return ConversationsResponse(
            messages=[
                ConversationMessageOut(
                    id=row.id or 0,
                    role="user" if row.role == "user" else "assistant",
                    text=row.text,
                    generated_by=(
                        "user"
                        if row.generated_by == "user"
                        else "gemini"
                        if row.generated_by == "gemini"
                        else "groq"
                        if row.generated_by == "groq"
                        else "template"
                    ),
                    created_at=row.created_at,
                )
                for row in reversed(rows)
            ]
        )


@router.delete("/conversations", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversations(request: Request) -> Response:
    """Delete all saved conversations and messages for the household."""
    engine = request.app.state.engine
    with Session(engine) as session:
        household, _, _ = resolve_existing_household(request, session)
        session.exec(delete(Conversation).where(col(Conversation.household_id) == household.id))
        session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
