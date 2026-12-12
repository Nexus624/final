"""Agri AI Assistant: language detection, intents, grounded answers, AI provider and fallback."""

from types import SimpleNamespace

import pytest
from pydantic import SecretStr

from app.core.ratelimit import chat_limiter
from app.services.assistant import llm, nlu

API = "/api/v1"


@pytest.mark.parametrize(
    ("text", "ui", "lang"),
    [
        ("What is the onion price?", "kn", "en"),
        ("ಈರುಳ್ಳಿ ಬೆಲೆ ಎಷ್ಟು?", "en", "kn"),
        ("प्याज़ का भाव क्या है?", "en", "hi"),
        ("कांद्याचा भाव किती आहे?", "en", "mr"),
        ("ఉల్లిపాయ ధర ఎంత?", "en", "te"),
        ("வெங்காயம் விலை என்ன?", "en", "ta"),
        ("ഉള്ളി വില എത്ര?", "en", "ml"),
    ],
)
def test_language_detection(text, ui, lang):
    assert nlu.detect_language(text, ui) == lang


@pytest.mark.parametrize(
    ("text", "intent"),
    [
        ("today's tomato price", "price"),
        ("ಟೊಮೇಟೊ ಬೆಲೆ ಏರುತ್ತದೆಯೇ?", "forecast"),
        ("which market gives the best net revenue", "best_market"),
        ("transport cost for 40 km", "transport"),
        ("which market has excess supply", "excess_supply"),
        ("आवक की स्थिति", "arrivals"),
        ("compare Pune and Lasalgaon", "compare"),
        ("explain this alert", "explain_alert"),
        ("give me a report", "report"),
    ],
)
def test_intents(text, intent):
    assert nlu.detect_intent(text) == intent


@pytest.fixture
def chat_client(client):
    chat_limiter.reset()
    assert client.post(f"{API}/sources/synthetic", json={"days": 120}).status_code == 201
    return client


def ask(c, message, language="en", context=None):
    r = c.post(
        f"{API}/assistant/chat", json={"message": message, "language": language, "context": context or {}}
    )
    assert r.status_code == 200, r.text
    return r.json()


def test_price_answer_is_grounded_with_source_and_date(chat_client):
    r = ask(chat_client, "What is today's tomato price in Kolar?")
    assert r["kind"] == "price" and r["data"]["crop_id"] == "tomato"
    row = r["data"]["rows"][0]
    assert row["market"] == "Kolar" and row["date"] and row["data_kind"] == "synthetic"
    assert r["sources"][0]["latest_date"] and r["ai"]["used"] is False
    assert r["context"]["crop_id"] == "tomato"


def test_regional_language_question_answered_in_that_language(chat_client):
    r = ask(chat_client, "ಈರುಳ್ಳಿ ಬೆಲೆ ಎಷ್ಟು?", language="en")
    assert r["lang"] == "kn" and r["kind"] == "price" and r["data"]["crop_id"] == "onion"


def test_forecast_has_disclaimer_and_accuracy(chat_client):
    r = ask(chat_client, "Will onion price increase in Lasalgaon?")
    assert r["kind"] == "forecast" and r["disclaimer"] == "forecast"
    assert r["data"]["mae"] is not None and r["data"]["baseline_mae"] is not None


def test_follow_up_keeps_context(chat_client):
    first = ask(chat_client, "Onion price in Pune?")
    r = ask(chat_client, "and in Azadpur?", context=first["context"])
    assert r["intent"] == "price" and r["data"]["rows"][0]["market"] == "Azadpur"


def test_missing_crop_and_distance_are_asked_for(chat_client):
    assert ask(chat_client, "what is the price today?")["kind"] == "need_crop"
    assert ask(chat_client, "how much transport cost?")["kind"] == "need_distance"
    t = ask(chat_client, "transport cost for 50 km and 20 quintal")
    assert t["kind"] == "transport" and t["data"]["total"] == pytest.approx((50 * 0.45 + 25) * 20)


def test_no_data_is_explained(client):
    chat_limiter.reset()
    assert ask(client, "tomato price?")["kind"] == "no_data"


def test_best_market_never_ranks_without_transport(chat_client):
    r = ask(chat_client, "Which market gives me the best net revenue for 20 quintal onion?")
    assert r["kind"] == "best_market" and r["data"]["quantity_qtl"] == 20
    assert r["data"]["ranking"] == [] and r["data"]["missing_transport"]


def test_ai_provider_rephrases_and_failure_falls_back(chat_client, settings, monkeypatch):
    from app.core.config import get_settings

    ai = settings.model_copy(
        update={
            "ai_provider": "openai_compatible",
            "ai_api_key": SecretStr("x"),
            "ai_model": "m",
            "ai_base_url": "https://llm.example",
        }
    )
    chat_client.app.dependency_overrides[get_settings] = lambda: ai
    seen = {}

    def fake_post(url, headers, json, timeout):
        seen.update(url=url, auth=headers["Authorization"], body=json)
        return SimpleNamespace(status_code=200, json=lambda: {"choices": [{"message": {"content": "ಉತ್ತರ"}}]})

    monkeypatch.setattr(llm.httpx, "post", fake_post)
    r = ask(chat_client, "ಈರುಳ್ಳಿ ಬೆಲೆ ಎಷ್ಟು?")
    assert r["ai"]["used"] and r["text"] == "ಉತ್ತರ" and r["data"]["rows"]  # cards still come from data
    assert (
        "Kannada" in seen["body"]["messages"][0]["content"]
        and "FACTS" in seen["body"]["messages"][-1]["content"]
    )

    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: SimpleNamespace(status_code=500, json=lambda: {}))
    r = ask(chat_client, "onion price?")
    assert r["ai"]["used"] is False and r["ai"]["error"] and r["kind"] == "price"


def test_anthropic_provider_uses_sdk_and_handles_refusal(settings, monkeypatch):
    anthropic = pytest.importorskip("anthropic")
    calls = []

    class FakeMessages:
        def create(self, **kw):
            calls.append(kw)
            return SimpleNamespace(
                stop_reason=self.stop, content=[SimpleNamespace(type="text", text="Answer")]
            )

    msgs = FakeMessages()

    class FakeClient:
        def __init__(self, **kw):
            self.messages = msgs
            self.beta = SimpleNamespace(messages=msgs)

    monkeypatch.setattr(anthropic, "Anthropic", FakeClient)
    s = settings.model_copy(update={"ai_provider": "anthropic", "ai_api_key": SecretStr("k")})
    msgs.stop = "end_turn"
    assert llm.compose(s, lang="hi", question="q", history=[], facts={}) == "Answer"
    assert calls[0]["model"] == "claude-opus-5-5" and "Hindi" in calls[0]["system"]
    msgs.stop = "refusal"
    with pytest.raises(llm.LlmError):
        llm.compose(s, lang="en", question="q", history=[], facts={})


def test_status_never_returns_key(client, settings):
    body = client.get(f"{API}/assistant/status").json()
    assert body == {"ai_configured": False, "provider": "none", "model": None}


def test_chat_validation_and_rate_limit(client, settings):
    chat_limiter.reset()
    assert client.post(f"{API}/assistant/chat", json={"message": ""}).status_code == 422
    assert client.post(f"{API}/assistant/chat", json={"message": "x", "language": "fr"}).status_code == 422
    codes = [client.post(f"{API}/assistant/chat", json={"message": "hello"}).status_code for _ in range(22)]
    assert 429 in codes
    chat_limiter.reset()
