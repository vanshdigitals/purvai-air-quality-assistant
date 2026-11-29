"""Offline fixture-backed LLM provider used only when PURVAI_FAKE_PROVIDERS=true."""

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from app.ai.schemas.v1.models import (
    AIContext,
    ChatReply,
    DailyPlanWording,
    IndoorAdvice,
    StructuredReply,
)
from app.config import REPO_ROOT

AI_FIXTURES_DIR = REPO_ROOT / "backend" / "tests" / "fixtures" / "ai"


class FakeLLMProvider:
    """Offline recorded-fixture AI provider used only when PURVAI_FAKE_PROVIDERS=true."""

    name: str = "gemini"

    def __init__(self, fixtures_dir: Path | None = None) -> None:
        self._dir = fixtures_dir or AI_FIXTURES_DIR
        self.model = "fake-gemini-fixture"

    def _align_chat_fixture(self, raw: dict[str, Any], context: AIContext) -> None:
        if raw.get("verdict_level") == context.verdict.level:
            return
        raw["verdict_level"] = context.verdict.level
        recs = raw.get("recommendations") or [
            {"title": "Follow rule guidance", "why": f"AQI is {context.aqi}."}
        ]
        raw["recommendations"] = [
            {
                "action_id": aid,
                "title": rec.get("title", "Follow rule guidance"),
                "why": rec.get("why", f"AQI is {context.aqi}."),
                "tag": "ai_wording",
            }
            for aid, rec in zip(context.verdict.action_ids, recs, strict=False)
        ]

    def _align_plan_fixture(self, raw: dict[str, Any], context: AIContext) -> None:
        raw["verdict_level"] = context.verdict.level
        if not context.plan_periods:
            return
        raw["periods"] = [
            {
                "period": p.period,
                "items": [
                    {
                        "action_id": aid,
                        "title": f"Rule action ({p.period})",
                        "why": f"Peak forecast AQI {p.aqi}.",
                        "tag": "ai_wording",
                    }
                    for aid in p.action_ids
                ],
            }
            for p in context.plan_periods
        ]

    def _load_fixture_payload(
        self, schema: type[BaseModel], context: AIContext, user: str | None
    ) -> dict[str, Any]:
        if schema is ChatReply:
            lower = (user or "").lower()
            name = (
                "chat_guard_fail.json"
                if ("template" in lower or "fallback" in lower)
                else "chat_valid.json"
            )
            raw: dict[str, Any] = json.loads((self._dir / name).read_text(encoding="utf-8"))
            if name == "chat_valid.json":
                self._align_chat_fixture(raw, context)
            return raw
        if schema is DailyPlanWording:
            raw_plan: dict[str, Any] = json.loads(
                (self._dir / "plan_valid.json").read_text(encoding="utf-8")
            )
            self._align_plan_fixture(raw_plan, context)
            return raw_plan
        if schema is IndoorAdvice:
            raw_in: dict[str, Any] = json.loads(
                (self._dir / "indoor_valid.json").read_text(encoding="utf-8")
            )
            raw_in["verdict_level"] = context.verdict.level
            return raw_in
        raise ValueError(f"Unsupported fake fixture schema: {schema.__name__}")

    async def generate(
        self,
        system: str,
        context: AIContext,
        user: str | None,
        schema: type[BaseModel],
        timeout_s: float = 15,
    ) -> StructuredReply:
        """Return validated fixture output aligned to the supplied AIContext."""
        _ = (system, timeout_s)
        raw = self._load_fixture_payload(schema, context, user)
        parsed = schema.model_validate(raw)
        return StructuredReply(
            data=parsed,
            provider="gemini",
            model=self.model,
            latency_ms=1,
        )
