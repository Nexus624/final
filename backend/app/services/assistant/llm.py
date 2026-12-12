"""Optional LLM layer. Provider-independent: the model only rephrases grounded facts that the
platform already retrieved (JSON), in the farmer's language. API keys stay on the server.

AI_PROVIDER=anthropic          -> official Anthropic Python SDK (Messages API)
AI_PROVIDER=openai_compatible  -> any OpenAI-compatible /chat/completions endpoint (AI_BASE_URL)
"""

import json
import logging
from typing import Any

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)

LANG_NAMES = {
    "en": "English",
    "kn": "Kannada",
    "hi": "Hindi",
    "mr": "Marathi",
    "te": "Telugu",
    "ta": "Tamil",
    "ml": "Malayalam",
}
DEFAULT_ANTHROPIC_MODEL = "claude-opus-5-5"

SYSTEM_PROMPT = """You are Agri AI Assistant inside AGRI INTELLIGENCE, an Indian agricultural market platform used by farmers.

You receive the farmer's question and a JSON object called FACTS that the platform retrieved from its own database
(mandi prices, arrivals, supply-demand signals, forecasts, net-revenue comparisons). Write the reply for the farmer.

Rules:
- Use only numbers, places, dates and sources that appear in FACTS. Never invent prices, arrivals, weather,
  market availability, forecast accuracy or government schemes. If FACTS lacks something the farmer asked for,
  say plainly what is missing and how they can get it in the app.
- Always mention the reporting date of any price you quote. If data_kind is "synthetic", say clearly that it is
  test data, not real market prices.
- Forecasts are estimates, never guaranteed selling prices; say so whenever you mention one.
- "Estimated" values (demand, surplus, shortage) are calculations, not official figures; say so if you use them.
- Prices are in rupees per quintal. Write short, simple sentences a farmer with little technical knowledge can follow.
  At most about 120 words. No markdown tables.
- Reply in {language}."""


class LlmError(Exception):
    pass


def available(settings: Settings) -> bool:
    return settings.ai_provider != "none" and settings.ai_api_key is not None


def _model(settings: Settings) -> str:
    return settings.ai_model or (DEFAULT_ANTHROPIC_MODEL if settings.ai_provider == "anthropic" else "")


def compose(
    settings: Settings, *, lang: str, question: str, history: list[dict[str, str]], facts: dict[str, Any]
) -> str:
    system = SYSTEM_PROMPT.format(language=LANG_NAMES.get(lang, "English"))
    user = f"Farmer's question:\n{question}\n\nFACTS (JSON):\n{json.dumps(facts, ensure_ascii=False, default=str)}"
    msgs = [{"role": m["role"], "content": m["content"]} for m in history[-6:] if m.get("content")]
    msgs.append({"role": "user", "content": user})
    if settings.ai_provider == "anthropic":
        return _anthropic(settings, system, msgs)
    if settings.ai_provider == "openai_compatible":
        return _openai_compatible(settings, system, msgs)
    raise LlmError("No AI provider configured")


def _anthropic(settings: Settings, system: str, msgs: list[dict[str, str]]) -> str:
    try:
        import anthropic  # lazy: optional dependency (may be blocked by Windows Smart App Control)
    except Exception as exc:  # noqa: BLE001
        raise LlmError(f"Anthropic SDK unavailable: {type(exc).__name__}") from exc
    client = anthropic.Anthropic(
        api_key=settings.ai_api_key.get_secret_value(), timeout=settings.ai_timeout_seconds, max_retries=2
    )
    model = _model(settings)
    try:
        kwargs: dict[str, Any] = {
            "model": model,
            "max_tokens": 2000,
            "system": system,
            "messages": msgs,
            "output_config": {"effort": "low"},
        }
        if model in (
            "claude-opus-5-5",
            "claude-opus-5",
            "claude-fable-5-2",
            "claude-fable-5-1",
            "claude-sonnet-5-5",
        ):
            # Server-side fallback if a safety classifier declines (routed by category).
            resp = client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs
            )
        else:
            resp = client.messages.create(**kwargs)
    except anthropic.APIConnectionError as exc:
        raise LlmError("Cannot reach the AI provider") from exc
    except anthropic.RateLimitError as exc:
        raise LlmError("AI provider rate limit reached") from exc
    except anthropic.APIStatusError as exc:
        raise LlmError(f"AI provider error (HTTP {exc.status_code})") from exc
    if resp.stop_reason == "refusal":
        raise LlmError("AI provider declined to answer")
    text = "".join(b.text for b in resp.content if b.type == "text").strip()
    if not text:
        raise LlmError("Empty AI response")
    return text


def _openai_compatible(settings: Settings, system: str, msgs: list[dict[str, str]]) -> str:
    if not settings.ai_base_url or not settings.ai_model:
        raise LlmError("AI_BASE_URL and AI_MODEL are required for openai_compatible")
    try:
        r = httpx.post(
            settings.ai_base_url.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {settings.ai_api_key.get_secret_value()}"},
            json={
                "model": settings.ai_model,
                "messages": [{"role": "system", "content": system}, *msgs],
                "max_tokens": 800,
            },
            timeout=settings.ai_timeout_seconds,
        )
    except httpx.HTTPError as exc:
        raise LlmError("Cannot reach the AI provider") from exc
    if r.status_code >= 400:
        raise LlmError(f"AI provider error (HTTP {r.status_code})")
    try:
        text = r.json()["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, ValueError, AttributeError) as exc:
        raise LlmError("Unexpected AI response") from exc
    if not text:
        raise LlmError("Empty AI response")
    return text
