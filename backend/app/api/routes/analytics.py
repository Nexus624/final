from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.core.catalog import CROPS, LOCATION_IDS, LOCATIONS, MARKET_IDS, straight_line_km
from app.core.config import Settings, get_settings
from app.core.errors import ValidationFailedError
from app.db.session import DbSession
from app.schemas.settings import Assumptions
from app.services import datasets, engine, settings_service

router = APIRouter(tags=["Analytics"])
SettingsDep = Annotated[Settings, Depends(get_settings)]
Crop = Annotated[Literal["tomato", "onion"], Query()]
Market = Annotated[Literal["hubballi", "bengaluru", "belagavi"], Query()]


def _ctx(db):
    ds, a = engine.require(db)
    return ds, a, datasets.dataset_info(ds)


@router.get("/catalog", summary="Crops, markets and locations")
def catalog(db: DbSession):
    a = settings_service.load_assumptions(db)
    return {
        "crops": [{"id": c.id, "name": c.name} for c in CROPS],
        "locations": [
            {"id": loc.id, "name": loc.name, "lat": loc.lat, "lon": loc.lon, "is_market": loc.is_market}
            for loc in LOCATIONS
        ],
        "markets": list(MARKET_IDS),
        "road_km": {
            o: {m: round(straight_line_km(o, m) * a.transport.road_factor, 1) for m in MARKET_IDS}
            for o in LOCATION_IDS
        },
    }


@router.get("/markets/prices", summary="Latest observed price in each market")
def prices(db: DbSession, commodity: Crop | None = None):
    ds, _, info = _ctx(db)
    return {"dataset": info, "prices": engine.latest_prices(db, ds, commodity)}


@router.get("/markets/history", summary="Observed price history for all markets")
def history(db: DbSession, commodity: Crop, days: Annotated[int, Query(ge=7, le=1095)] = 180):
    ds, _, info = _ctx(db)
    return {"dataset": info, **engine.price_history(db, ds, commodity, days)}


@router.get("/forecasts", summary="Price forecast for one crop and market, with held-out evaluation")
def forecast(
    db: DbSession,
    settings: SettingsDep,
    commodity: Crop,
    market: Market,
    horizon: Annotated[int, Query(ge=1, le=14)] = 7,
):
    ds, _, info = _ctx(db)
    return {
        "dataset": info,
        "commodity": commodity,
        "market": market,
        **engine.get_forecast(db, settings, ds, commodity, market, horizon),
    }


@router.get("/forecasts/compare", summary="Forecast summary for every market")
def compare(
    db: DbSession, settings: SettingsDep, commodity: Crop, horizon: Annotated[int, Query(ge=1, le=14)] = 7
):
    ds, _, info = _ctx(db)
    out = []
    for m in engine.available_markets(db, ds, commodity):
        fc = engine._try_forecast(db, settings, ds, commodity, m, horizon)
        if fc is None:
            out.append({"market": m, "available": False})
            continue
        last = fc["forecast"][-1]
        sel = next(x for x in fc["models"] if x["id"] == fc["selected_model"])
        base = next(x for x in fc["models"] if x["id"] == fc["baseline_model"])
        out.append(
            {
                "market": m,
                "available": True,
                "last_price": fc["last_price"],
                "last_observed_date": fc["last_observed_date"],
                "end": last,
                "change_pct": round((last["price"] / fc["last_price"] - 1) * 100, 2),
                "selected_model": fc["selected_model"],
                "mae": sel["mae"],
                "rmse": sel["rmse"],
                "baseline_mae": base["mae"],
                "baseline_rmse": base["rmse"],
                "series": [{"date": p["date"], "price": p["price"]} for p in fc["forecast"]],
            }
        )
    return {"dataset": info, "commodity": commodity, "horizon": horizon, "markets": out}


@router.get("/intelligence", summary="Supply-demand status and alerts")
def intelligence(db: DbSession, settings: SettingsDep, commodity: Crop | None = None):
    ds, a, info = _ctx(db)
    return {"dataset": info, **engine.intelligence(db, settings, ds, a, commodity)}


class RecommendationRequest(BaseModel):
    commodity: Literal["tomato", "onion"]
    quantity_qtl: float = Field(gt=0, le=10_000)
    origin: str
    sell_in_days: int = Field(0, ge=0, le=14)


def _origin(origin: str) -> None:
    if origin not in LOCATION_IDS:
        raise ValidationFailedError(f"Unknown location '{origin}'.", code="unknown_location")


@router.post("/recommendations", summary="Rank markets by expected NET revenue")
def recommend(body: RecommendationRequest, db: DbSession, settings: SettingsDep):
    _origin(body.origin)
    ds, a, info = _ctx(db)
    return {
        "dataset": info,
        **engine.recommend(
            db,
            settings,
            ds,
            a,
            commodity=body.commodity,
            quantity=body.quantity_qtl,
            origin=body.origin,
            sell_in_days=body.sell_in_days,
        ),
    }


class SimulationRequest(BaseModel):
    commodity: Literal["tomato", "onion"]
    arrival_change_pct: float = Field(0, ge=-90, le=300)
    demand_change_pct: float = Field(0, ge=-90, le=300)
    storage_change_pct: float = Field(0, ge=-100, le=500)
    transport_change_pct: float = Field(0, ge=-90, le=300)
    apply_to: str = "all"
    quantity_qtl: float = Field(20, gt=0, le=10_000)
    origin: str = "hubballi"
    sell_in_days: int = Field(0, ge=0, le=14)


@router.post("/simulations", summary="What-if scenario (all outputs are SIMULATED)")
def simulate(body: SimulationRequest, db: DbSession, settings: SettingsDep):
    _origin(body.origin)
    ds, a, info = _ctx(db)
    return {
        "dataset": info,
        **engine.simulate(
            db,
            settings,
            ds,
            a,
            commodity=body.commodity,
            arrival_change_pct=body.arrival_change_pct,
            demand_change_pct=body.demand_change_pct,
            storage_change_pct=body.storage_change_pct,
            transport_change_pct=body.transport_change_pct,
            apply_to=body.apply_to,
            quantity=body.quantity_qtl,
            origin=body.origin,
            sell_in_days=body.sell_in_days,
        ),
    }


@router.get("/analytics", summary="Volatility, seasonality, price-arrival relationship, model comparison")
def analytics(db: DbSession, settings: SettingsDep, commodity: Crop):
    ds, a, info = _ctx(db)
    return {"dataset": info, **engine.analytics(db, settings, ds, a, commodity)}


@router.get("/settings", summary="Configurable assumptions and detection rules")
def get_assumptions(db: DbSession):
    return settings_service.load_assumptions(db).model_dump()


@router.put("/settings", summary="Update assumptions and detection rules")
def put_assumptions(body: Assumptions, db: DbSession):
    return settings_service.save_assumptions(db, body).model_dump()


@router.delete("/settings", summary="Restore default assumptions")
def reset_assumptions(db: DbSession):
    return settings_service.save_assumptions(db, Assumptions()).model_dump()
