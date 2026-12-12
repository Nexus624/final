"""Agri AI Assistant endpoint (rate limited; the AI key never leaves the server)."""

from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.api.routes.analytics import SettingsDep
from app.core.ratelimit import chat_limiter, client_id
from app.db.session import DbSession
from app.services.assistant import llm, service

router = APIRouter(tags=["Assistant"])


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatContext(BaseModel):
    crop_id: str | None = Field(None, max_length=60, pattern=r"^[a-z0-9_]+$")
    market_key: str | None = Field(None, max_length=200)
    state_code: str | None = Field(None, max_length=3, pattern=r"^[A-Z]{2,3}$")
    district: str | None = Field(None, max_length=80)
    intent: str | None = Field(None, max_length=30, pattern=r"^[a-z_]+$")


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    language: Literal["en", "kn", "hi", "mr", "te", "ta", "ml"] = "en"
    history: list[Turn] = Field(default_factory=list, max_length=20)
    context: ChatContext = Field(default_factory=ChatContext)


@router.get("/assistant/status", summary="Whether an AI provider is configured (never returns the key)")
def status(settings: SettingsDep):
    return {
        "ai_configured": llm.available(settings),
        "provider": settings.ai_provider,
        "model": settings.ai_model
        or (llm.DEFAULT_ANTHROPIC_MODEL if settings.ai_provider == "anthropic" else None),
    }


@router.post("/assistant/chat", summary="Ask the assistant a market question")
def chat(db: DbSession, settings: SettingsDep, request: Request, body: ChatRequest):
    chat_limiter.check(client_id(request), settings.chat_rate_limit_per_minute)
    return service.chat(
        db,
        settings,
        message=body.message.strip(),
        ui_lang=body.language,
        history=[t.model_dump() for t in body.history],
        context=body.context.model_dump(),
    )
