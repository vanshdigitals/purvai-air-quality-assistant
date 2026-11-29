"""LLM providers (Gemini via google-genai, Groq via httpx, and FakeLLMProvider re-export)."""

import asyncio
import json
import time
from typing import Any, Protocol

import httpx
from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.ai.fake_provider import AI_FIXTURES_DIR, FakeLLMProvider
from app.ai.schemas.v1.models import (
    AIContext,
    ChatReply,
    DailyPlanWording,
    IndoorAdvice,
    StructuredReply,
    build_provider_json_schema,
)
from app.ai.schemas.v1.prompts import (
    build_chat_prompt,
    build_indoor_prompt,
    build_plan_prompt,
)
from app.config import Settings

__all__ = [
    "AI_FIXTURES_DIR",
    "GROQ_CHAT_COMPLETIONS_URL",
    "FakeLLMProvider",
    "GeminiProvider",
    "GroqProvider",
    "LLMProvider",
    "ProviderCallError",
    "select_providers",
]

GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_TIMEOUT_S = 15.0
MIN_HTTP_TIMEOUT_MS = 1000
MS_PER_SECOND = 1000
PROVIDER_TEMPERATURE = 0.2
HTTP_OK = 200


class ProviderCallError(Exception):
    """Raised when an AI provider call fails or produces invalid schema output."""

    def __init__(self, reason_code: str, *, latency_ms: int = 0) -> None:
        super().__init__(reason_code)
        self.reason_code = reason_code
        self.latency_ms = latency_ms


class LLMProvider(Protocol):
    """Unified interface for Purvai LLM providers."""

    name: str

    async def generate(
        self,
        system: str,
        context: AIContext,
        user: str | None,
        schema: type[BaseModel],
        timeout_s: float = DEFAULT_TIMEOUT_S,
    ) -> StructuredReply: ...


def _render_user_contents(
    context: AIContext,
    user: str | None,
    schema: type[BaseModel],
    allowed_tip_ids: list[str] | None = None,
) -> str:
    if schema is ChatReply:
        return build_chat_prompt(context, user or "")
    if schema is DailyPlanWording:
        return build_plan_prompt(context)
    if schema is IndoorAdvice:
        return build_indoor_prompt(context, allowed_tip_ids or [])
    return build_plan_prompt(context)


def _elapsed_ms(start: float) -> int:
    return int((time.perf_counter() - start) * MS_PER_SECOND)


class GeminiProvider:
    """Google Gemini provider via installed google-genai SDK."""

    name: str = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gemini-3.5-flash-lite",
        allowed_tip_ids: list[str] | None = None,
    ) -> None:
        self._api_key = api_key
        self.model = model
        self._allowed_tip_ids = allowed_tip_ids

    async def _invoke_sdk(
        self, system: str, prompt: str, schema: type[BaseModel], timeout_s: float, start: float
    ) -> object:
        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=PROVIDER_TEMPERATURE,
            response_mime_type="application/json",
            response_json_schema=build_provider_json_schema(schema),
        )
        timeout_ms = max(MIN_HTTP_TIMEOUT_MS, int(timeout_s * MS_PER_SECOND))
        client = genai.Client(
            api_key=self._api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )
        try:
            return await asyncio.wait_for(
                client.aio.models.generate_content(
                    model=self.model, contents=prompt, config=config
                ),
                timeout=timeout_s,
            )
        except TimeoutError as exc:
            raise ProviderCallError("GEMINI_TIMEOUT", latency_ms=_elapsed_ms(start)) from exc
        except Exception as exc:
            raise ProviderCallError(
                f"GEMINI_ERROR_{type(exc).__name__}", latency_ms=_elapsed_ms(start)
            ) from exc

    async def generate(
        self,
        system: str,
        context: AIContext,
        user: str | None,
        schema: type[BaseModel],
        timeout_s: float = DEFAULT_TIMEOUT_S,
    ) -> StructuredReply:
        """Invoke Gemini and validate structured JSON output against schema."""
        start = time.perf_counter()
        prompt = _render_user_contents(context, user, schema, self._allowed_tip_ids)
        response = await self._invoke_sdk(system, prompt, schema, timeout_s, start)
        elapsed = _elapsed_ms(start)
        raw_text = getattr(response, "text", None)
        if not isinstance(raw_text, str) or not raw_text.strip():
            raise ProviderCallError("GEMINI_EMPTY_RESPONSE", latency_ms=elapsed)
        try:
            parsed = schema.model_validate_json(raw_text)
        except (ValidationError, ValueError) as exc:
            raise ProviderCallError("GEMINI_SCHEMA_ERROR", latency_ms=elapsed) from exc
        return StructuredReply(data=parsed, provider="gemini", model=self.model, latency_ms=elapsed)


class GroqProvider:
    """Groq OpenAI-compatible strict JSON schema HTTP provider via httpx."""

    name: str = "groq"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "openai/gpt-oss-20b",
        allowed_tip_ids: list[str] | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = api_key
        self.model = model
        self._allowed_tip_ids = allowed_tip_ids
        self._client = client

    def _build_payload(self, system: str, prompt: str, schema: type[BaseModel]) -> dict[str, Any]:
        return {
            "model": self.model,
            "temperature": PROVIDER_TEMPERATURE,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": schema.__name__,
                    "strict": True,
                    "schema": build_provider_json_schema(schema),
                },
            },
        }

    async def _post_request(
        self, payload: dict[str, Any], timeout_s: float, start: float
    ) -> httpx.Response:
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        try:
            if self._client is not None:
                return await self._client.post(
                    GROQ_CHAT_COMPLETIONS_URL, headers=headers, json=payload, timeout=timeout_s
                )
            async with httpx.AsyncClient(timeout=timeout_s) as owned_client:
                return await owned_client.post(
                    GROQ_CHAT_COMPLETIONS_URL, headers=headers, json=payload, timeout=timeout_s
                )
        except httpx.TimeoutException as exc:
            raise ProviderCallError("GROQ_TIMEOUT", latency_ms=_elapsed_ms(start)) from exc
        except httpx.HTTPError as exc:
            raise ProviderCallError("GROQ_HTTP_ERROR", latency_ms=_elapsed_ms(start)) from exc

    async def generate(
        self,
        system: str,
        context: AIContext,
        user: str | None,
        schema: type[BaseModel],
        timeout_s: float = DEFAULT_TIMEOUT_S,
    ) -> StructuredReply:
        """Call Groq chat completions and validate strict JSON schema response."""
        start = time.perf_counter()
        prompt = _render_user_contents(context, user, schema, self._allowed_tip_ids)
        resp = await self._post_request(
            self._build_payload(system, prompt, schema), timeout_s, start
        )
        elapsed = _elapsed_ms(start)
        if resp.status_code != HTTP_OK:
            raise ProviderCallError(f"GROQ_HTTP_{resp.status_code}", latency_ms=elapsed)
        try:
            choices = resp.json().get("choices") or []
            content = choices[0]["message"]["content"]
            if not isinstance(content, str):
                raise ValueError("Missing message content string")
            parsed = schema.model_validate_json(content)
        except (
            KeyError,
            IndexError,
            TypeError,
            ValueError,
            ValidationError,
            json.JSONDecodeError,
        ) as exc:
            raise ProviderCallError("GROQ_SCHEMA_ERROR", latency_ms=elapsed) from exc
        return StructuredReply(data=parsed, provider="groq", model=self.model, latency_ms=elapsed)


def select_providers(
    settings: Settings,
    *,
    allowed_tip_ids: list[str] | None = None,
    groq_http_client: httpx.AsyncClient | None = None,
) -> list[LLMProvider]:
    """Build ordered LLM provider chain from runtime settings."""
    if settings.purvai_fake_providers:
        return [FakeLLMProvider()]
    providers: list[LLMProvider] = []
    if settings.gemini_api_key is not None:
        providers.append(
            GeminiProvider(
                api_key=settings.gemini_api_key.get_secret_value(),
                model=settings.ai_model,
                allowed_tip_ids=allowed_tip_ids,
            )
        )
    if settings.groq_api_key is not None:
        providers.append(
            GroqProvider(
                api_key=settings.groq_api_key.get_secret_value(),
                model=settings.ai_fallback_model,
                allowed_tip_ids=allowed_tip_ids,
                client=groq_http_client,
            )
        )
    return providers
