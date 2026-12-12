"""Honest freshness labels. 'live' is used only when the source reported today's date AND we
retrieved it within the last 3 hours; older data is never described as live."""

from datetime import UTC, date, datetime, timedelta, timezone

# Fixed UTC+05:30 (India has no daylight saving; avoids needing tzdata on Windows).
IST = timezone(timedelta(hours=5, minutes=30), "IST")
LIVE_RETRIEVAL_HOURS = 3
RECENT_DAYS = 7


def today_ist(now: datetime | None = None) -> date:
    return (now or datetime.now(UTC)).astimezone(IST).date()


def classify(reported: date | None, retrieved_at: datetime | None = None, now: datetime | None = None) -> str:
    """live | today | recent | historical | unavailable"""
    if reported is None:
        return "unavailable"
    now = now or datetime.now(UTC)
    today = today_ist(now)
    if reported >= today:
        if retrieved_at is not None:
            r = retrieved_at if retrieved_at.tzinfo else retrieved_at.replace(tzinfo=UTC)
            if now - r <= timedelta(hours=LIVE_RETRIEVAL_HOURS):
                return "live"
        return "today"
    if (today - reported).days <= RECENT_DAYS:
        return "recent"
    return "historical"


def describe(reported: date | None, retrieved_at: datetime | None = None) -> dict:
    if retrieved_at is not None and retrieved_at.tzinfo is None:
        retrieved_at = retrieved_at.replace(tzinfo=UTC)  # SQLite drops the zone; values are stored in UTC
    status = classify(reported, retrieved_at)
    return {
        "status": status,
        "reported_date": reported.isoformat() if reported else None,
        "age_days": (today_ist() - reported).days if reported else None,
        "retrieved_at": retrieved_at.isoformat() if retrieved_at else None,
    }
