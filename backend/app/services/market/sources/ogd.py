"""Client for the Open Government Data Platform India API (https://api.data.gov.in).

Datasets used (published by the Directorate of Marketing & Inspection / Agmarknet):
  * Current Daily Price of Various Commodities from Various Markets (Mandi)
  * Variety-wise Daily Market Prices Data of Commodity
Both report prices in Rs./Quintal per the dataset documentation and do NOT include arrival
quantities, so arrivals come only from uploaded Agmarknet reports.

Request:  GET {base}/{resource_id}?api-key=KEY&format=json&limit=N&offset=M&filters[field]=value
The API key is a server-side secret read from DATA_GOV_IN_API_KEY.
"""

import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Lock
from typing import Any

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)

_rate_lock = Lock()
_last_request_at = 0.0


class SourceError(Exception):
    def __init__(self, message: str, *, retryable: bool, status: int | None = None):
        super().__init__(message)
        self.retryable = retryable
        self.status = status


@dataclass
class Page:
    records: list[dict[str, Any]]
    total: int | None
    updated_at: datetime | None
    requests: int = 1
    raw_meta: dict[str, Any] = field(default_factory=dict)


def _respect_rate_limit(interval: float) -> None:
    global _last_request_at
    with _rate_lock:
        wait = _last_request_at + interval - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_request_at = time.monotonic()


def _parse_updated(meta: dict[str, Any]) -> datetime | None:
    for k in ("updated_date", "updated"):
        v = meta.get(k)
        if v in (None, ""):
            continue
        try:
            if isinstance(v, (int, float)) or str(v).isdigit():
                return datetime.fromtimestamp(int(v), UTC)
            dt = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
        except (ValueError, OSError):
            continue
    return None


class OgdClient:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        if settings.data_gov_in_api_key is None:
            raise SourceError("DATA_GOV_IN_API_KEY is not set", retryable=False)
        self.s = settings
        self._key = settings.data_gov_in_api_key.get_secret_value()
        self._client = httpx.Client(
            timeout=settings.ogd_timeout_seconds,
            transport=transport,
            headers={"Accept": "application/json", "User-Agent": "agri-intelligence/0.2"},
        )

    def close(self) -> None:
        self._client.close()

    def fetch_page(
        self, resource_id: str, *, offset: int, limit: int, filters: dict[str, str] | None = None
    ) -> Page:
        params: dict[str, Any] = {"api-key": self._key, "format": "json", "offset": offset, "limit": limit}
        for k, v in (filters or {}).items():
            params[f"filters[{k}]"] = v
        url = f"{self.s.data_gov_in_base_url.rstrip('/')}/{resource_id}"
        attempts = 0
        while True:
            attempts += 1
            _respect_rate_limit(self.s.ogd_request_interval_seconds)
            try:
                resp = self._client.get(url, params=params)
                if resp.status_code in (429, 500, 502, 503, 504):
                    raise SourceError(
                        f"HTTP {resp.status_code} from data.gov.in", retryable=True, status=resp.status_code
                    )
                if resp.status_code in (401, 403):
                    raise SourceError(
                        f"data.gov.in rejected the API key (HTTP {resp.status_code})",
                        retryable=False,
                        status=resp.status_code,
                    )
                if resp.status_code >= 400:
                    raise SourceError(
                        f"HTTP {resp.status_code} from data.gov.in", retryable=False, status=resp.status_code
                    )
                try:
                    body = resp.json()
                except ValueError as exc:
                    raise SourceError("data.gov.in returned a non-JSON response", retryable=True) from exc
                if not isinstance(body, dict) or not isinstance(body.get("records"), list):
                    msg = body.get("message") if isinstance(body, dict) else None
                    raise SourceError(
                        f"Unexpected response from data.gov.in: {msg or 'no records field'}", retryable=False
                    )
                total = body.get("total")
                return Page(
                    records=body["records"],
                    total=int(total) if str(total).isdigit() else None,
                    updated_at=_parse_updated(body),
                    requests=attempts,
                    raw_meta={k: body.get(k) for k in ("title", "updated_date", "total", "count")},
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                err = SourceError(
                    f"Network error contacting data.gov.in: {type(exc).__name__}", retryable=True
                )
            except SourceError as exc:
                err = exc
            if not err.retryable or attempts > self.s.ogd_max_retries:
                err.attempts = attempts  # type: ignore[attr-defined]
                raise err
            backoff = min(30.0, 2.0**attempts)
            logger.warning("data.gov.in request failed (%s); retry %d in %.0fs", err, attempts, backoff)
            time.sleep(backoff)

    def fetch_all(self, resource_id: str, filters: dict[str, str] | None = None):
        """Yields pages until the reported total is reached or ogd_max_pages is hit."""
        offset, pages = 0, 0
        while pages < self.s.ogd_max_pages:
            page = self.fetch_page(resource_id, offset=offset, limit=self.s.ogd_page_size, filters=filters)
            pages += 1
            yield page
            offset += len(page.records)
            if not page.records or (page.total is not None and offset >= page.total):
                return
            if len(page.records) < self.s.ogd_page_size and page.total is None:
                return
