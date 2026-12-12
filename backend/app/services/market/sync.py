"""Synchronisation of official market data, CSV imports of Agmarknet reports, and freshness.

Guarantees
* Never re-downloads when the last successful sync is younger than MARKET_SYNC_MIN_AGE_MINUTES
  (unless forced by an admin-triggered refresh, which is itself rate limited).
* Retries temporary failures with exponential backoff (in the client) and logs every attempt
  in `sync_runs` with counts and the error text.
* Duplicate rows are detected on (kind, market, commodity, variety, grade, date) and updated
  only when a value changed.
"""

import logging
import threading
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.errors import AppError, ValidationFailedError
from app.repositories import records as rec_repo
from app.repositories import sync_runs
from app.services.market.sources import normalise
from app.services.market.sources.ogd import OgdClient, SourceError

logger = logging.getLogger(__name__)

SOURCE_OGD_CURRENT = "ogd_current"
SOURCE_OGD_VARIETY = "ogd_variety"
SOURCE_CSV = "csv_upload"

_sync_lock = threading.Lock()


class SyncInProgressError(AppError):
    status_code = 409
    code = "sync_in_progress"


class SyncTooSoonError(AppError):
    status_code = 429
    code = "sync_too_soon"


class SourceNotConfiguredError(AppError):
    status_code = 503
    code = "source_not_configured"


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(dt: datetime | None) -> datetime | None:
    return dt.replace(tzinfo=UTC) if dt is not None and dt.tzinfo is None else dt


def sync_ogd(
    db: Session,
    settings: Settings,
    *,
    trigger: str = "manual",
    force: bool = False,
    filters: dict[str, str] | None = None,
    resource: str = SOURCE_OGD_CURRENT,
    client: OgdClient | None = None,
) -> dict[str, Any]:
    if not settings.ogd_configured and client is None:
        raise SourceNotConfiguredError(
            "Official data sync needs DATA_GOV_IN_API_KEY in backend/.env (free key from data.gov.in).",
        )
    last_ok = sync_runs.last(db, resource, status=("success", "partial"))
    if last_ok and not force:
        age = _now() - _aware(last_ok.finished_at or last_ok.started_at)
        if age < timedelta(minutes=settings.market_sync_min_age_minutes):
            raise SyncTooSoonError(
                "Data was refreshed recently; cached data is being used.",
                details={
                    "last_success": (last_ok.finished_at or last_ok.started_at).isoformat(),
                    "retry_after_minutes": settings.market_sync_min_age_minutes,
                },
            )
    if not _sync_lock.acquire(blocking=False):
        raise SyncInProgressError("A synchronisation is already running.")
    resource_id = (
        settings.ogd_current_resource_id
        if resource == SOURCE_OGD_CURRENT
        else settings.ogd_variety_resource_id
    )
    run = sync_runs.start(db, resource, trigger, {"filters": filters or {}, "resource_id": resource_id})
    own_client = client is None
    try:
        client = client or OgdClient(settings)
        retrieved = _now()
        touched: set[str] = set()
        reasons: dict[str, int] = {}
        try:
            for page in client.fetch_all(resource_id, filters):
                run.requests_made += page.requests
                run.fetched += len(page.records)
                run.source_updated_at = run.source_updated_at or page.updated_at
                rows = []
                for raw in page.records:
                    r, why = normalise.to_record(
                        db, raw, source=resource, retrieved_at=retrieved, source_updated_at=page.updated_at
                    )
                    if r is None:
                        reasons[why or "invalid"] = reasons.get(why or "invalid", 0) + 1
                        continue
                    rows.append(r)
                    touched.add(r["market_key"])
                ins, upd, dup = rec_repo.upsert(db, rows)
                run.inserted += ins
                run.updated += upd
                run.duplicates += dup
                run.rejected = sum(reasons.values())
                db.commit()
        except SourceError as exc:
            if touched:
                rec_repo.refresh_mandis(db, touched)
            status = "partial" if run.fetched else "failed"
            run.params = {**run.params, "rejected_reasons": reasons}
            sync_runs.finish(db, run, status, _now(), error=str(exc))
            logger.warning("OGD sync %s: %s", status, exc)
            return run_dict(run)
        if touched:
            rec_repo.refresh_mandis(db, touched)
            _attach(db)
        run.params = {**run.params, "rejected_reasons": reasons}
        sync_runs.finish(db, run, "success", _now())
        return run_dict(run)
    except Exception as exc:  # unexpected: log and record, never leave a run "running"
        logger.exception("OGD sync crashed")
        sync_runs.finish(db, run, "failed", _now(), error=f"{type(exc).__name__}: {exc}"[:500])
        raise
    finally:
        if own_client and client is not None:
            client.close()
        _sync_lock.release()


def import_csv(
    db: Session, content: bytes, *, data_kind: str, source_note: str, price_unit: str = "quintal"
) -> dict[str, Any]:
    """Import an Agmarknet / data.gov.in CSV export into the market records."""
    from app.services.ingestion import read_csv_bytes

    if data_kind not in ("observed", "synthetic"):
        raise ValidationFailedError("data_kind must be 'observed' or 'synthetic'.")
    df = read_csv_bytes(content)
    cols = {normalise.flat({c: None}).popitem()[0] for c in df.columns}
    missing = [c for c in ("state", "market", "commodity", "modalprice") if c not in cols]
    if not ({"arrivaldate", "date", "pricedate", "reporteddate"} & cols):
        missing.append("arrival_date")
    if missing:
        raise ValidationFailedError(
            "Required columns are missing.", code="missing_columns", details={"missing": missing}
        )
    # A unit in the price header ("Modal Price (Rs./Kg)") overrides the chosen unit.
    for c in df.columns:
        lc = str(c).lower()
        if "price" in lc and ("/kg" in lc or "per kg" in lc):
            price_unit = "kg"
    run = sync_runs.start(
        db, SOURCE_CSV, "import", {"data_kind": data_kind, "note": source_note[:300], "rows": len(df)}
    )
    retrieved = _now()
    rows, reasons, examples = [], {}, []
    for i, raw in enumerate(df.to_dict("records"), start=2):
        r, why = normalise.to_record(
            db, raw, source=SOURCE_CSV, data_kind=data_kind, price_unit=price_unit, retrieved_at=retrieved
        )
        if r is None:
            reasons[why] = reasons.get(why, 0) + 1
            if len(examples) < 20:
                examples.append({"line": i, "reason": why})
            continue
        rows.append(r)
    ins, upd, dup = rec_repo.upsert(db, rows)
    if rows:
        rec_repo.refresh_mandis(db, {r["market_key"] for r in rows})
        _attach(db)
    run.fetched, run.inserted, run.updated, run.duplicates = len(df), ins, upd, dup
    run.rejected = sum(reasons.values())
    run.params = {**run.params, "rejected_reasons": reasons, "examples": examples}
    sync_runs.finish(db, run, "success" if rows else "failed", _now(), None if rows else "No valid rows")
    out = run_dict(run)
    out["unmatched_commodities"] = sorted({r["commodity"] for r in rows if r["crop_id"] is None})[:30]
    out["arrivals_included"] = sum(1 for r in rows if r["arrival_qtl"] is not None)
    return out


def _attach(db: Session) -> None:
    from app.services.market.directory import attach_known_coordinates

    attach_known_coordinates(db)


def run_dict(run) -> dict[str, Any]:
    return {
        "id": run.id,
        "source": run.source,
        "trigger": run.trigger,
        "status": run.status,
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "requests_made": run.requests_made,
        "fetched": run.fetched,
        "inserted": run.inserted,
        "updated": run.updated,
        "duplicates": run.duplicates,
        "rejected": run.rejected,
        "source_updated_at": run.source_updated_at,
        "error": run.error,
        "params": {k: v for k, v in (run.params or {}).items() if k != "resource_id"},
    }


# ---------------------------------------------------------------------------------------------
# Background scheduler (one thread per process). Disabled without an API key or with interval 0.
# ---------------------------------------------------------------------------------------------

_stop = threading.Event()
_thread: threading.Thread | None = None


def start_scheduler(settings: Settings, session_factory: sessionmaker) -> bool:
    global _thread
    if (
        not settings.ogd_configured
        or settings.market_sync_interval_minutes == 0
        or settings.app_env == "test"
    ):
        return False
    if _thread and _thread.is_alive():
        return True
    _stop.clear()

    def loop() -> None:
        # Small delay so start-up is not slowed down, then sync at the configured interval.
        if _stop.wait(20):
            return
        while not _stop.is_set():
            try:
                with session_factory() as db:
                    sync_ogd(db, settings, trigger="scheduled")
            except (SyncTooSoonError, SyncInProgressError):
                pass
            except Exception:
                logger.exception("Scheduled market sync failed")
            if _stop.wait(settings.market_sync_interval_minutes * 60):
                return

    _thread = threading.Thread(target=loop, name="market-sync", daemon=True)
    _thread.start()
    return True


def stop_scheduler() -> None:
    _stop.set()


def scheduler_running() -> bool:
    return bool(_thread and _thread.is_alive())
