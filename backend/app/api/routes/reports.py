import csv
import io
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response

from app.core.config import Settings, get_settings
from app.db.session import DbSession
from app.services import datasets, engine

router = APIRouter(prefix="/reports", tags=["Reports"])
SettingsDep = Annotated[Settings, Depends(get_settings)]
Crop = Annotated[Literal["tomato", "onion"], Query()]


def build_summary(db, settings, commodity: str) -> dict:
    ds, a = engine.require(db)
    forecasts = []
    for m in engine.available_markets(db, ds, commodity):
        fc = engine._try_forecast(db, settings, ds, commodity, m)
        if fc:
            sel = next(x for x in fc["models"] if x["id"] == fc["selected_model"])
            base = next(x for x in fc["models"] if x["id"] == fc["baseline_model"])
            forecasts.append(
                {
                    "market": m,
                    "last_price": fc["last_price"],
                    "last_observed_date": fc["last_observed_date"],
                    "forecast": fc["forecast"],
                    "selected_model": fc["selected_model"],
                    "mae": sel["mae"],
                    "rmse": sel["rmse"],
                    "baseline_mae": base["mae"],
                    "baseline_rmse": base["rmse"],
                    "evaluation": fc["evaluation"],
                }
            )
        else:
            forecasts.append({"market": m, "unavailable": True})
    intel = engine.intelligence(db, settings, ds, a, commodity)
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "dataset": datasets.dataset_info(ds),
        "commodity": commodity,
        "prices": engine.latest_prices(db, ds, commodity),
        "forecasts": forecasts,
        "intelligence": intel["rows"],
        "alerts": intel["alerts"],
        "assumptions": {"transport": a.transport.model_dump(), "detection": a.detection.model_dump()},
    }


@router.get("/summary", summary="Market report for one crop (prices, forecasts, alerts)")
def summary(db: DbSession, settings: SettingsDep, commodity: Crop):
    return build_summary(db, settings, commodity)


@router.get("/summary.csv", summary="The same report as CSV")
def summary_csv(db: DbSession, settings: SettingsDep, commodity: Crop):
    rep = build_summary(db, settings, commodity)
    buf = io.StringIO()
    w = csv.writer(buf)
    ds = rep["dataset"]
    w.writerow(["AGRI INTELLIGENCE report", commodity, rep["generated_at"]])
    w.writerow(["dataset", ds["name"], "source_type", ds["source_type"], ds["date_min"], ds["date_max"]])
    if ds["source_type"] == "synthetic":
        w.writerow(["WARNING", "SYNTHETIC DEMO DATA - not real market records"])
    w.writerow([])
    w.writerow(
        ["section", "market", "date", "value_type", "price_rs_per_qtl", "lower", "upper", "arrival_qtl"]
    )
    for p in rep["prices"]:
        w.writerow(
            ["latest_price", p["market"], p["date"], "observed", p["modal_price"], "", "", p["arrival_qtl"]]
        )
    for f in rep["forecasts"]:
        for pt in f.get("forecast", []):
            w.writerow(
                ["forecast", f["market"], pt["date"], "forecast", pt["price"], pt["lower"], pt["upper"], ""]
            )
    w.writerow([])
    w.writerow(
        ["model_evaluation", "market", "selected_model", "mae", "rmse", "baseline_mae", "baseline_rmse"]
    )
    for f in rep["forecasts"]:
        if not f.get("unavailable"):
            w.writerow(
                [
                    "",
                    f["market"],
                    f["selected_model"],
                    f["mae"],
                    f["rmse"],
                    f["baseline_mae"],
                    f["baseline_rmse"],
                ]
            )
    w.writerow([])
    w.writerow(["alerts", "market", "type", "severity", "rule"])
    for al in rep["alerts"]:
        w.writerow(["", al["market"], al["type"], al["severity"], al["rule"]])
    return Response(
        buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="agri-intelligence-{commodity}-report.csv"'},
    )
