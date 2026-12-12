"""Official data sources: status, freshness, manual refresh and CSV import of Agmarknet reports."""

from typing import Annotated

from fastapi import APIRouter, File, Form, Request, UploadFile
from pydantic import BaseModel, Field

from app.api.routes.analytics import SettingsDep
from app.core.errors import ValidationFailedError
from app.core.ratelimit import client_id, sync_limiter
from app.db.session import DbSession
from app.repositories import records as rec_repo
from app.repositories import sync_runs
from app.services.market import crop_master, freshness, regions, sync

router = APIRouter(tags=["Data sources"])

SOURCES = [
    {
        "id": sync.SOURCE_OGD_CURRENT,
        "name": "Agmarknet daily mandi prices (via data.gov.in)",
        "publisher": "Directorate of Marketing & Inspection, Ministry of Agriculture & Farmers Welfare",
        "url": "https://www.data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi",
        "fields": [
            "state",
            "district",
            "market",
            "commodity",
            "variety",
            "grade",
            "arrival_date",
            "min_price",
            "max_price",
            "modal_price",
        ],
        "provides_arrivals": False,
        "access": "api_key",
    },
    {
        "id": sync.SOURCE_OGD_VARIETY,
        "name": "Variety-wise daily market prices (via data.gov.in)",
        "publisher": "Directorate of Marketing & Inspection, Ministry of Agriculture & Farmers Welfare",
        "url": "https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity",
        "fields": [
            "state",
            "district",
            "market",
            "commodity",
            "variety",
            "grade",
            "arrival_date",
            "min_price",
            "max_price",
            "modal_price",
        ],
        "provides_arrivals": False,
        "access": "api_key",
    },
    {
        "id": sync.SOURCE_CSV,
        "name": "Agmarknet report export (uploaded CSV)",
        "publisher": "Uploaded by a user from agmarknet.gov.in or data.gov.in",
        "url": "https://agmarknet.gov.in/",
        "fields": [
            "state",
            "district",
            "market",
            "commodity",
            "variety",
            "grade",
            "arrival_date",
            "min_price",
            "max_price",
            "modal_price",
            "arrivals",
        ],
        "provides_arrivals": True,
        "access": "manual_upload",
    },
    {
        "id": "enam",
        "name": "e-NAM trade data",
        "publisher": "Small Farmers' Agribusiness Consortium",
        "url": "https://enam.gov.in/web/dashboard/trade-data",
        "fields": [],
        "provides_arrivals": True,
        "access": "not_integrated",
    },
]


def _run(r):
    return sync.run_dict(r) if r else None


@router.get("/sources", summary="Configured sources, last sync, freshness")
def sources_status(db: DbSession, settings: SettingsDep):
    out = []
    for s in SOURCES:
        last = sync_runs.last(db, s["id"])
        last_ok = sync_runs.last(db, s["id"], status=("success", "partial"))
        latest = rec_repo.latest_date(db, source=s["id"]) if s["access"] != "not_integrated" else None
        configured = settings.ogd_configured if s["access"] == "api_key" else s["access"] == "manual_upload"
        stale = bool(last and last.status == "failed" and latest is not None)
        out.append(
            {
                **s,
                "configured": configured,
                "last_run": _run(last),
                "last_success": _run(last_ok),
                "latest_reported_date": latest.isoformat() if latest else None,
                "freshness": freshness.describe(latest),
                "stale_warning": stale,
            }
        )
    return {
        "sources": out,
        "scheduler": {
            "running": sync.scheduler_running(),
            "interval_minutes": settings.market_sync_interval_minutes,
            "min_age_minutes": settings.market_sync_min_age_minutes,
        },
        "records_total": rec_repo.count(db),
        "data_kinds": rec_repo.data_kinds(db),
        "today_ist": freshness.today_ist().isoformat(),
    }


@router.get("/sources/runs", summary="Synchronisation log")
def runs(db: DbSession):
    return {"runs": [sync.run_dict(r) for r in sync_runs.recent(db, 30)]}


class SyncBody(BaseModel):
    source: str = Field(sync.SOURCE_OGD_CURRENT, pattern="^(ogd_current|ogd_variety)$")
    state: str | None = Field(None, max_length=80)
    commodity: str | None = Field(None, max_length=120)
    crop_id: str | None = Field(None, max_length=60, pattern=r"^[a-z0-9_]+$")
    state_code: str | None = Field(None, max_length=3, pattern=r"^[A-Z]{2,3}$")
    # Variety-wise dataset only: narrow a history download to one district / one mandi (much faster).
    district: str | None = Field(None, max_length=80)
    market_key: str | None = Field(None, max_length=200)
    arrival_date: str | None = Field(
        None, pattern=r"^\d{2}/\d{2}/\d{4}$", description="dd/mm/yyyy (variety-wise dataset)"
    )
    force: bool = False


@router.post("/sources/sync", summary="Manual refresh from data.gov.in (rate limited)")
def manual_sync(db: DbSession, settings: SettingsDep, request: Request, body: SyncBody):
    sync_limiter.check(client_id(request))
    filters: dict[str, str] = {}
    variety = body.source == sync.SOURCE_OGD_VARIETY
    state = body.state or (regions.state_name(body.state_code) if body.state_code else None)
    commodity = body.commodity
    if body.crop_id and not commodity:
        # Use the spelling the source itself used for this crop (seen in earlier syncs/imports),
        # otherwise the crop master's English name.
        crop = crop_master.get(db, body.crop_id)
        if crop is None:
            raise ValidationFailedError("Unknown crop.")
        seen = rec_repo.commodity_names(db, body.crop_id)
        commodity = seen[0] if seen else crop["names"]["en"]
    if state:
        filters["State" if variety else "state"] = state
    if commodity:
        filters["Commodity" if variety else "commodity"] = commodity
    if body.arrival_date:
        if not variety:
            raise ValidationFailedError("A date filter is only available for the variety-wise dataset.")
        filters["Arrival_Date"] = body.arrival_date
    narrower: list[tuple[str, dict[str, str]]] = []
    if variety and (body.market_key or body.district):
        mandi = rec_repo.mandi(db, body.market_key) if body.market_key else None
        district = body.district or (mandi.district if mandi else None)
        if mandi:
            narrower.append(("market", {**filters, "District": mandi.district, "Market": mandi.name}))
        if district:
            narrower.append(("district", {**filters, "District": district}))
    elif body.market_key or body.district:
        raise ValidationFailedError(
            "A district or mandi filter is only available for the variety-wise dataset."
        )
    # Try the narrowest slice first (one mandi), widening only if the source has nothing for it.
    # Filtered requests fetch a different slice, so they are not blocked by the cache of the full sync.
    result: dict = {}
    for i, (scope, f) in enumerate([*narrower, ("request", filters)]):
        result = sync.sync_ogd(
            db,
            settings,
            trigger="manual",
            force=body.force or bool(f),
            filters=f or None,
            resource=body.source,
        )
        result = {**result, "scope": scope}
        if result.get("fetched") or i == len(narrower):
            break
    return result


@router.post("/sources/import", status_code=201, summary="Import an Agmarknet / data.gov.in CSV export")
async def import_records(
    db: DbSession,
    file: Annotated[UploadFile, File()],
    data_kind: Annotated[str, Form(pattern="^(observed|synthetic)$")],
    source_note: Annotated[str, Form(min_length=3, max_length=300)],
    price_unit: Annotated[str, Form(pattern="^(quintal|kg)$")] = "quintal",
):
    content = await file.read()
    return sync.import_csv(db, content, data_kind=data_kind, source_note=source_note, price_unit=price_unit)


class SyntheticBody(BaseModel):
    days: int = Field(240, ge=30, le=730)


@router.post(
    "/sources/synthetic", status_code=201, summary="Generate SYNTHETIC test records (labelled synthetic)"
)
def synthetic(db: DbSession, body: SyntheticBody):
    from app.services.market import synthetic as synth

    return synth.generate(db, body.days)


@router.delete(
    "/sources/records/{data_kind}", summary="Delete all records of one kind (e.g. synthetic test data)"
)
def delete_records(db: DbSession, data_kind: str):
    if data_kind not in ("observed", "synthetic"):
        raise ValidationFailedError("data_kind must be 'observed' or 'synthetic'.")
    return {"deleted": rec_repo.delete_kind(db, data_kind)}
