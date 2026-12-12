"""Chat orchestration: parse -> retrieve grounded facts -> (optional) LLM phrasing -> response."""

import logging
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.services.assistant import answers, llm, nlu

logger = logging.getLogger(__name__)


def chat(
    db: Session,
    settings: Settings,
    *,
    message: str,
    ui_lang: str,
    history: list[dict[str, str]],
    context: dict[str, Any],
) -> dict[str, Any]:
    p = nlu.parse(db, message, ui_lang, context)
    # Follow-up without keywords ("and in Belagavi?") keeps the previous intent.
    if p.intent == "unknown" and context.get("intent") and (p.crop_id or p.market_keys or p.district):
        p.intent = context["intent"]
    ans = answers.answer(db, settings, p)
    out: dict[str, Any] = {
        "lang": p.lang,
        "intent": p.intent,
        "kind": ans["kind"],
        "data": ans.get("data", {}),
        "sources": ans.get("sources", []),
        "disclaimer": ans.get("disclaimer"),
        "context": {
            "crop_id": p.crop_id,
            "market_key": p.market_keys[0] if p.market_keys else context.get("market_key"),
            "state_code": p.state_code,
            "district": p.district,
            "intent": p.intent if p.intent not in ("unknown", "help") else context.get("intent"),
        },
        "text": None,
        "ai": {
            "configured": llm.available(settings),
            "used": False,
            "provider": settings.ai_provider,
            "error": None,
        },
    }
    if llm.available(settings) and ans["kind"] not in ("need_crop", "need_distance"):
        try:
            out["text"] = llm.compose(
                settings,
                lang=p.lang,
                question=message,
                history=history,
                facts={"answer_kind": ans["kind"], **ans},
            )
            out["ai"]["used"] = True
        except llm.LlmError as exc:
            logger.warning("AI provider failed, using built-in answer: %s", exc)
            out["ai"]["error"] = str(exc)
    return out
