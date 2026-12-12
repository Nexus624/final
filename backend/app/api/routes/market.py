"""Pan-India market hub: crops, regions, mandi directory, prices, signals, forecast, comparison, search."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Path, Query

from app.api.routes.analytics import SettingsDep
from app.core.errors import NotFoundError
from app.db.session import DbSession
from app.repositories import records as rec_repo
from app.schemas.market import CompareRequest, DistanceRequest, SignalRules, SimulateRequest
from app.services.market import crop_master, directory, geo, hub, regions

router = APIRouter(tags=["India market hub"])

CropId = Annotated[str, Query(min_length=2, max_length=60, pattern=r"^[a-z0-9_]+$")]
StateCode = Annotated[str | None, Query(min_length=2, max_length=3, pattern=r"^[A-Z]{2,3}$")]
District = Annotated[str | None, Query(max_length=80)]
MarketKey = Annotated[str | None, Query(max_length=200)]
Variety = Annotated[str | None, Query(max_length=120)]


@router.get("/crops", summary="Crop master: every crop with names in all supported languages")
def crops(db: DbSession):
    coverage = rec_repo.crop_coverage(db)
    seed = crop_master.seed_data()
    out = []
    for c in crop_master.all_crops(db):
        markets, last = coverage.get(c["id"], (0, None))
        out.append(
            {**c, "markets_with_records": markets, "last_reported": last.isoformat() if last else None}
        )
    return {
        "categories": seed["categories"],
        "crops": out,
        "unmatched_commodities": rec_repo.unmatched_commodities(db, 20),
    }


@router.get("/crops/{crop_id}", summary="One crop with the varieties reported for it")
def crop_detail(db: DbSession, crop_id: str):
    c = crop_master.get(db, crop_id)
    if c is None:
        raise NotFoundError(f"Unknown crop '{crop_id}'.", code="unknown_crop")
    return {**c, "varieties": [{"name": v or "—", "records": n} for v, n in rec_repo.varieties(db, crop_id)]}


@router.get("/regions", summary="All 28 States and 8 Union Territories with directory coverage")
def region_list(db: DbSession):
    counts: dict[str | None, int] = {}
    districts: dict[str | None, int] = {}
    for code, _, n in rec_repo.districts(db):
        counts[code] = counts.get(code, 0) + n
        districts[code] = districts.get(code, 0) + 1
    return {
        "regions": [
            {**r, "markets": counts.get(r["code"], 0), "districts": districts.get(r["code"], 0)}
            for r in regions.regions()
        ]
    }


@router.get("/regions/{state_code}/districts", summary="Districts with at least one reporting mandi")
def district_list(db: DbSession, state_code: str):
    if regions.region(state_code) is None:
        raise NotFoundError("Unknown state code.", code="unknown_state")
    return {
        "state_code": state_code,
        "districts": [{"name": d, "markets": n} for _, d, n in rec_repo.districts(db, state_code)],
    }


@router.get(
    "/regions/pincode/{pin}", summary="Map a PIN code to its district (India Pincode Directory, data.gov.in)"
)
def pincode(settings: SettingsDep, pin: Annotated[str, Path(pattern=r"^[1-9][0-9]{5}$")]):
    return directory.pincode_lookup(settings, pin)


@router.get("/mandis", summary="Searchable mandi directory (markets that appear in records)")
def mandis(
    db: DbSession,
    state_code: StateCode = None,
    district: District = None,
    q: Annotated[str | None, Query(max_length=80)] = None,
    limit: Annotated[int, Query(ge=1, le=2000)] = 300,
):
    rows = rec_repo.mandis(db, state_code=state_code, district=district, q=q, limit=limit)
    return {"mandis": [directory.mandi_out(m) for m in rows], "count": len(rows)}


@router.get(
    "/market-data/prices", summary="Latest reported prices (min / max / modal, arrivals, date, source)"
)
def market_prices(
    db: DbSession,
    crop_id: Annotated[str | None, Query(max_length=60, pattern=r"^[a-z0-9_]+$")] = None,
    state_code: StateCode = None,
    district: District = None,
    market_key: MarketKey = None,
    variety: Variety = None,
    on: date | None = None,
    limit: Annotated[int, Query(ge=1, le=2000)] = 300,
):
    return hub.latest_prices(
        db,
        crop_id=crop_id,
        state_code=state_code,
        district=district,
        market_key=market_key,
        variety=variety,
        on=on,
        limit=limit,
    )


@router.get("/market-data/history", summary="Price and arrival history for up to 8 markets")
def market_history(
    db: DbSession,
    crop_id: CropId,
    market_keys: Annotated[list[str], Query(min_length=1, max_length=8)],
    variety: Variety = None,
    days: Annotated[int, Query(ge=7, le=1095)] = 180,
):
    return hub.history(db, crop_id=crop_id, market_keys=market_keys, variety=variety, days=days)


@router.get("/market-data/signals", summary="Supply-demand signals and alerts with evidence")
def market_signals(
    db: DbSession,
    crop_id: Annotated[str | None, Query(max_length=60, pattern=r"^[a-z0-9_]+$")] = None,
    state_code: StateCode = None,
    district: District = None,
    market_key: MarketKey = None,
):
    return hub.signals(db, crop_id=crop_id, state_code=state_code, district=district, market_key=market_key)


@router.get(
    "/market-data/forecast", summary="Price forecast for one crop in one mandi, with held-out accuracy"
)
def market_forecast(
    db: DbSession,
    settings: SettingsDep,
    crop_id: CropId,
    market_key: Annotated[str, Query(min_length=3, max_length=200)],
    variety: Variety = None,
    horizon: Annotated[int, Query(ge=1, le=14)] = 7,
):
    return hub.forecast(
        db, settings, crop_id=crop_id, market_key=market_key, variety=variety, horizon=horizon
    )


@router.post("/market-data/compare", summary="Compare mandis by estimated net revenue")
def market_compare(db: DbSession, body: CompareRequest):
    return hub.compare(db, body)


@router.post("/market-data/distances", summary="Estimated road distances from the farmer to mandis")
def market_distances(db: DbSession, settings: SettingsDep, body: DistanceRequest):
    return geo.distances(db, settings, **body.model_dump())


@router.post("/market-data/simulate", summary="What-if: price effect of a change in arrivals (SIMULATED)")
def market_simulate(db: DbSession, body: SimulateRequest):
    return hub.simulate(db, body)


@router.get("/market-data/overview", summary="Compact dashboard summary for an area")
def market_overview(
    db: DbSession,
    state_code: StateCode = None,
    district: District = None,
    crop_id: Annotated[str | None, Query(max_length=60, pattern=r"^[a-z0-9_]+$")] = None,
):
    return hub.overview(db, state_code=state_code, district=district, crop_id=crop_id)


@router.get("/market-data/rules", response_model=SignalRules, summary="Signal thresholds")
def get_rules(db: DbSession):
    return hub.load_rules(db)


@router.put("/market-data/rules", response_model=SignalRules, summary="Update signal thresholds")
def put_rules(db: DbSession, body: SignalRules):
    return hub.save_rules(db, body)


@router.get("/search", summary="Autocomplete across crops (all languages), states, districts and mandis")
def search(
    db: DbSession,
    q: Annotated[str, Query(min_length=1, max_length=80)],
    limit: Annotated[int, Query(ge=1, le=20)] = 6,
):
    key = crop_master.norm(q)
    crops = [
        {"id": c["id"], "category": c["category"], "names": c["names"], "matched": c["matched"]}
        for c in crop_master.search(db, q, limit)
    ]
    states = [
        r
        for r in regions.regions()
        if key
        and (
            crop_master.norm(r["name"]).startswith(key)
            or key in crop_master.norm(r["name"])
            or key == r["code"].lower()
            or any(key in crop_master.norm(a) for a in r["aliases"])
        )
    ][:limit]
    districts = []
    if len(key) >= 2:
        seen = set()
        for code, d, n in rec_repo.districts(db):
            if key in crop_master.norm(d) and (code, d) not in seen:
                seen.add((code, d))
                districts.append(
                    {"state_code": code, "state": regions.state_name(code, ""), "name": d, "markets": n}
                )
            if len(districts) >= limit:
                break
    mandis = [directory.mandi_out(m) for m in rec_repo.mandis(db, q=q, limit=limit)] if len(key) >= 2 else []
    return {"q": q, "crops": crops, "states": states, "districts": districts, "mandis": mandis}
