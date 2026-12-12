"""Orchestrates the analytics services against the active dataset.

Every value returned carries its provenance:
  'observed'  – a record from the imported dataset (synthetic datasets are flagged via dataset.source_type)
  'forecast'  – produced by the forecasting model
  'simulated' – produced by a what-if scenario
"""

from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.core.catalog import CROP_IDS, MARKET_IDS, straight_line_km
from app.core.config import Settings
from app.core.errors import InsufficientDataError, ValidationFailedError
from app.db.models import Dataset
from app.schemas.settings import Assumptions
from app.services import datasets, forecasting, settings_service
from app.services.supply_demand import SEVERITY_ORDER, classify, market_state

STANDARD_HORIZON = 7


def _check_crop(commodity: str) -> None:
    if commodity not in CROP_IDS:
        raise ValidationFailedError(f"Unknown crop '{commodity}'.", code="unknown_crop")


def available_markets(db: Session, ds: Dataset, commodity: str) -> list[str]:
    df = datasets.observations_frame(db, ds.id)
    present = set(df.loc[df["commodity"] == commodity, "market"].unique())
    return [m for m in MARKET_IDS if m in present]


def get_forecast(
    db: Session, settings: Settings, ds: Dataset, commodity: str, market: str, horizon: int = STANDARD_HORIZON
) -> dict[str, Any]:
    _check_crop(commodity)
    s = datasets.series(db, ds.id, commodity, market)
    h = STANDARD_HORIZON if horizon <= STANDARD_HORIZON else 14 if horizon <= 14 else horizon
    result = forecasting.forecast(s, h, settings, cache_key=(ds.id, commodity, market))
    if h != horizon:
        result = {**result, "horizon": horizon, "forecast": result["forecast"][:horizon]}
    return result


def _try_forecast(db, settings, ds, commodity, market, horizon=STANDARD_HORIZON) -> dict[str, Any] | None:
    try:
        return get_forecast(db, settings, ds, commodity, market, horizon)
    except InsufficientDataError:
        return None


# ---------------------------------------------------------------------------------------------
# Market prices
# ---------------------------------------------------------------------------------------------


def latest_prices(db: Session, ds: Dataset, commodity: str | None = None) -> list[dict[str, Any]]:
    df = datasets.observations_frame(db, ds.id)
    out = []
    for crop in CROP_IDS if commodity is None else [commodity]:
        for market in MARKET_IDS:
            g = df[(df["commodity"] == crop) & (df["market"] == market)].sort_values("date")
            if g.empty:
                continue
            last, prev = g.iloc[-1], g.iloc[-2] if len(g) > 1 else None
            week = g[g["date"] > last["date"] - pd.Timedelta(days=7)]
            out.append(
                {
                    "commodity": crop,
                    "market": market,
                    "date": last["date"].date().isoformat(),
                    "modal_price": float(last["modal_price"]),
                    "min_price": None if pd.isna(last["min_price"]) else float(last["min_price"]),
                    "max_price": None if pd.isna(last["max_price"]) else float(last["max_price"]),
                    "arrival_qtl": None if pd.isna(last["arrival_qtl"]) else float(last["arrival_qtl"]),
                    "previous_price": None if prev is None else float(prev["modal_price"]),
                    "previous_date": None if prev is None else prev["date"].date().isoformat(),
                    "avg_7d": round(float(week["modal_price"].mean()), 2),
                    "price_imputed": bool(last["price_imputed"]),
                }
            )
    return out


def price_history(db: Session, ds: Dataset, commodity: str, days: int) -> dict[str, Any]:
    _check_crop(commodity)
    df = datasets.observations_frame(db, ds.id)
    g = df[df["commodity"] == commodity]
    if g.empty:
        raise InsufficientDataError("No records for this crop in the active dataset.", code="no_series")
    end = g["date"].max()
    g = g[g["date"] > end - pd.Timedelta(days=days)]
    rows: dict[str, dict[str, Any]] = {}
    for r in g.itertuples(index=False):
        key = r.date.date().isoformat()
        row = rows.setdefault(key, {"date": key})
        row[r.market] = float(r.modal_price)
        row[f"{r.market}_arrival"] = None if pd.isna(r.arrival_qtl) else float(r.arrival_qtl)
    return {
        "commodity": commodity,
        "markets": sorted(g["market"].unique().tolist()),
        "points": [rows[k] for k in sorted(rows)],
    }


# ---------------------------------------------------------------------------------------------
# Supply-demand intelligence
# ---------------------------------------------------------------------------------------------


def intelligence(
    db: Session,
    settings: Settings,
    ds: Dataset,
    a: Assumptions,
    commodity: str | None = None,
    with_forecast: bool = True,
) -> dict[str, Any]:
    rows, alerts = [], []
    for crop in CROP_IDS if commodity is None else [commodity]:
        for market in available_markets(db, ds, crop):
            s = datasets.series(db, ds.id, crop, market)
            st = market_state(s, crop, market, a)
            fc = _try_forecast(db, settings, ds, crop, market) if with_forecast else None
            exp_change = None
            if fc:
                exp_change = (fc["forecast"][-1]["price"] / fc["last_price"] - 1) * 100
            res = classify(st, a, exp_change)
            rows.append(
                {
                    **st.as_dict(),
                    "expected_change_pct": None if exp_change is None else round(exp_change, 1),
                    "status": res["status"],
                }
            )
            alerts.extend(res["alerts"])
    alerts.sort(key=lambda x: (SEVERITY_ORDER[x["severity"]], x["commodity"], x["market"]))
    for i, al in enumerate(alerts):
        al["id"] = f"{al['type']}:{al['commodity']}:{al['market']}"
        al["rank"] = i + 1
    return {
        "rows": rows,
        "alerts": alerts,
        "rules": a.detection.model_dump(),
        "shelf_life_days": {k: v.shelf_life_days for k, v in a.crops.items()},
        "storage_capacity_qtl": {k: v.storage_capacity_qtl for k, v in a.markets.items()},
    }


# ---------------------------------------------------------------------------------------------
# Transport + recommendation
# ---------------------------------------------------------------------------------------------


def transport_cost_per_qtl(
    origin: str, market: str, a: Assumptions, rate_multiplier: float = 1.0
) -> dict[str, float]:
    t = a.transport
    km = 0.0 if origin == market else straight_line_km(origin, market) * t.road_factor
    cost = t.handling_per_qtl + t.rate_per_qtl_per_km * rate_multiplier * km
    return {"road_km": round(km, 1), "cost_per_qtl": round(cost, 2)}


def expected_price(fc: dict[str, Any] | None, latest: dict[str, Any], sell_in_days: int) -> dict[str, Any]:
    if sell_in_days == 0 or fc is None:
        return {
            "price": latest["modal_price"],
            "lower": None,
            "upper": None,
            "source": "observed",
            "date": latest["date"],
        }
    p = fc["forecast"][sell_in_days - 1]
    return {
        "price": p["price"],
        "lower": p["lower"],
        "upper": p["upper"],
        "source": "forecast",
        "date": p["date"],
    }


def rank_markets(rows: list[dict[str, Any]], quantity: float) -> dict[str, Any]:
    for r in rows:
        q = quantity
        r["gross_revenue"] = round(r["expected_price"]["price"] * q, 2)
        r["transport_total"] = round(r["transport_cost_per_qtl"] * q, 2)
        r["net_revenue"] = round(r["gross_revenue"] - r["transport_total"], 2)
        lo, hi = r["expected_price"]["lower"], r["expected_price"]["upper"]
        r["net_revenue_low"] = None if lo is None else round((lo - r["transport_cost_per_qtl"]) * q, 2)
        r["net_revenue_high"] = None if hi is None else round((hi - r["transport_cost_per_qtl"]) * q, 2)
        r["net_per_qtl"] = round(r["expected_price"]["price"] - r["transport_cost_per_qtl"], 2)
    ranked = sorted(rows, key=lambda r: r["net_revenue"], reverse=True)
    for i, r in enumerate(ranked):
        r["rank"] = i + 1
    best = ranked[0]
    highest = max(ranked, key=lambda r: r["expected_price"]["price"])
    runner = ranked[1] if len(ranked) > 1 else None
    explanation = {
        "recommended": best["market"],
        "highest_price_market": highest["market"],
        "highest_price_is_recommended": highest["market"] == best["market"],
        "net_advantage": None if runner is None else round(best["net_revenue"] - runner["net_revenue"], 2),
        "runner_up": None if runner is None else runner["market"],
        "price_difference_vs_highest": round(
            highest["expected_price"]["price"] - best["expected_price"]["price"], 2
        ),
        "transport_saving_vs_highest": round(highest["transport_total"] - best["transport_total"], 2),
        # Ranges overlap -> the choice is not clear-cut; say so.
        "uncertain": bool(
            runner
            and best["net_revenue_low"] is not None
            and runner["net_revenue_high"] is not None
            and best["net_revenue_low"] < runner["net_revenue_high"]
        ),
    }
    return {"markets": ranked, "explanation": explanation}


def recommend(
    db: Session,
    settings: Settings,
    ds: Dataset,
    a: Assumptions,
    *,
    commodity: str,
    quantity: float,
    origin: str,
    sell_in_days: int,
    price_overrides: dict[str, dict[str, Any]] | None = None,
    rate_multiplier: float = 1.0,
) -> dict[str, Any]:
    _check_crop(commodity)
    latest = {r["market"]: r for r in latest_prices(db, ds, commodity)}
    if not latest:
        raise InsufficientDataError("No records for this crop in the active dataset.", code="no_series")
    intel = {r["market"]: r for r in intelligence(db, settings, ds, a, commodity)["rows"]}
    rows = []
    for market in available_markets(db, ds, commodity):
        fc = _try_forecast(db, settings, ds, commodity, market, max(sell_in_days, STANDARD_HORIZON))
        ep = (price_overrides or {}).get(market) or expected_price(fc, latest[market], sell_in_days)
        tc = transport_cost_per_qtl(origin, market, a, rate_multiplier)
        supply = intel.get(market, {}).get("supply_qtl_per_day")
        rows.append(
            {
                "market": market,
                "expected_price": ep,
                "road_km": tc["road_km"],
                "transport_cost_per_qtl": tc["cost_per_qtl"],
                "forecast_available": fc is not None,
                "market_status": intel.get(market, {}).get("status"),
                "large_quantity": bool(supply and quantity > 0.25 * supply),
                "avg_daily_arrival_qtl": supply,
            }
        )
    result = rank_markets(rows, quantity)
    return {
        "commodity": commodity,
        "quantity_qtl": quantity,
        "origin": origin,
        "sell_in_days": sell_in_days,
        "transport_assumptions": a.transport.model_dump(),
        "formula": "net = expected price × quantity − transport cost per quintal × quantity",
        **result,
    }


# ---------------------------------------------------------------------------------------------
# What-if simulation
# ---------------------------------------------------------------------------------------------


def price_flexibility(series_df: pd.DataFrame, a: Assumptions) -> dict[str, Any]:
    """Estimate how strongly price reacts to supply: slope of log(weekly price) on log(weekly arrivals)."""
    s = series_df[["modal_price", "arrival_qtl"]].dropna()
    weekly = s.resample("W").mean().dropna()
    default = {
        "value": a.simulation.default_price_flexibility,
        "source": "assumption",
        "samples": len(weekly),
    }
    if len(weekly) < 20:
        return default
    x, y = np.log(weekly["arrival_qtl"].to_numpy()), np.log(weekly["modal_price"].to_numpy())
    x = x - x.mean()
    slope = float((x * (y - y.mean())).sum() / (x**2).sum())
    resid = y - y.mean() - slope * x
    se = float(np.sqrt((resid**2).sum() / (len(x) - 2) / (x**2).sum()))
    if slope >= -0.05 or slope < -3 or abs(slope / se) < 2:
        return {**default, "estimate_rejected": round(slope, 3)}
    return {
        "value": round(slope, 3),
        "source": "estimated",
        "samples": len(weekly),
        "std_error": round(se, 3),
    }


def simulate(
    db: Session,
    settings: Settings,
    ds: Dataset,
    a: Assumptions,
    *,
    commodity: str,
    arrival_change_pct: float,
    demand_change_pct: float,
    storage_change_pct: float,
    transport_change_pct: float,
    apply_to: str,
    quantity: float,
    origin: str,
    sell_in_days: int,
) -> dict[str, Any]:
    _check_crop(commodity)
    if apply_to != "all" and apply_to not in MARKET_IDS:
        raise ValidationFailedError("apply_to must be 'all' or a market id.", code="invalid_scope")
    markets = available_markets(db, ds, commodity)
    if not markets:
        raise InsufficientDataError("No records for this crop in the active dataset.", code="no_series")

    a_sim = a.model_copy(deep=True)
    for m in a_sim.markets.values():
        m.storage_capacity_qtl = max(0.0, m.storage_capacity_qtl * (1 + storage_change_pct / 100))

    original = recommend(
        db, settings, ds, a, commodity=commodity, quantity=quantity, origin=origin, sell_in_days=sell_in_days
    )
    orig_by_market = {r["market"]: r for r in original["markets"]}
    rows, overrides, sim_alerts, orig_alerts = [], {}, [], []
    for market in markets:
        s = datasets.series(db, ds.id, commodity, market)
        st = market_state(s, commodity, market, a)
        fc = _try_forecast(db, settings, ds, commodity, market)
        exp_change = None if fc is None else (fc["forecast"][-1]["price"] / fc["last_price"] - 1) * 100
        orig_cls = classify(st, a, exp_change)
        orig_alerts += orig_cls["alerts"]

        affected = apply_to in ("all", market)
        arr_f = 1 + (arrival_change_pct / 100 if affected else 0)
        dem_f = 1 + (demand_change_pct / 100 if affected else 0)
        flex = price_flexibility(s, a)
        factor = float((arr_f / dem_f) ** flex["value"]) if arr_f > 0 and dem_f > 0 else 1.0

        sim_state = market_state(s, commodity, market, a)
        if sim_state.supply_qtl_per_day is not None:
            sim_state.supply_qtl_per_day *= arr_f
        if sim_state.demand_qtl_per_day is not None:
            sim_state.demand_qtl_per_day *= dem_f
        if sim_state.supply_qtl_per_day is not None and sim_state.demand_qtl_per_day:
            sim_state.ratio = sim_state.supply_qtl_per_day / sim_state.demand_qtl_per_day
        ep = orig_by_market[market]["expected_price"]
        sim_ep = {
            "price": round(ep["price"] * factor, 2),
            "lower": None if ep["lower"] is None else round(ep["lower"] * factor, 2),
            "upper": None if ep["upper"] is None else round(ep["upper"] * factor, 2),
            "source": "simulated",
            "date": ep["date"],
        }
        overrides[market] = sim_ep
        sim_change = (sim_ep["price"] / st.last_price - 1) * 100
        sim_cls = classify(sim_state, a_sim, sim_change)
        sim_alerts += sim_cls["alerts"]
        rows.append(
            {
                "market": market,
                "affected": affected,
                "price_flexibility": flex,
                "original": {
                    "supply": st.supply_qtl_per_day,
                    "demand": st.demand_qtl_per_day,
                    "ratio": st.ratio,
                    "status": orig_cls["status"],
                    "expected_price": ep,
                    "alerts": [x["type"] for x in orig_cls["alerts"]],
                },
                "simulated": {
                    "supply": sim_state.supply_qtl_per_day,
                    "demand": sim_state.demand_qtl_per_day,
                    "ratio": sim_state.ratio,
                    "status": sim_cls["status"],
                    "expected_price": sim_ep,
                    "alerts": [x["type"] for x in sim_cls["alerts"]],
                },
                "price_change_pct": round((factor - 1) * 100, 2),
                "storage_capacity_qtl": {
                    "original": a.markets[market].storage_capacity_qtl,
                    "simulated": a_sim.markets[market].storage_capacity_qtl,
                },
            }
        )
    simulated = recommend(
        db,
        settings,
        ds,
        a_sim,
        commodity=commodity,
        quantity=quantity,
        origin=origin,
        sell_in_days=sell_in_days,
        price_overrides=overrides,
        rate_multiplier=1 + transport_change_pct / 100,
    )
    return {
        "label": "simulated",
        "commodity": commodity,
        "scenario": {
            "arrival_change_pct": arrival_change_pct,
            "demand_change_pct": demand_change_pct,
            "storage_change_pct": storage_change_pct,
            "transport_change_pct": transport_change_pct,
            "apply_to": apply_to,
            "quantity_qtl": quantity,
            "origin": origin,
            "sell_in_days": sell_in_days,
        },
        "method": "price × ((1 + arrival change) / (1 + demand change)) ^ price flexibility",
        "markets": rows,
        "recommendation": {
            "original": original,
            "simulated": simulated,
            "changed": original["explanation"]["recommended"] != simulated["explanation"]["recommended"],
        },
        "alerts": {"original": orig_alerts, "simulated": sim_alerts},
    }


# ---------------------------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------------------------


def analytics(db: Session, settings: Settings, ds: Dataset, a: Assumptions, commodity: str) -> dict[str, Any]:
    _check_crop(commodity)
    out = []
    for market in available_markets(db, ds, commodity):
        s = datasets.series(db, ds.id, commodity, market)
        last90 = s[s.index > s.index.max() - pd.Timedelta(days=90)]
        returns = np.log(s["modal_price"]).diff().dropna()
        both = s[["modal_price", "arrival_qtl"]].dropna()
        corr = None
        if len(both) >= 14 and both["arrival_qtl"].std() > 0:
            corr = float(
                np.corrcoef(np.log(both["modal_price"]), np.log(both["arrival_qtl"].clip(lower=0.01)))[0, 1]
            )
        monthly = s["modal_price"].groupby(s.index.month).mean()
        fc = _try_forecast(db, settings, ds, commodity, market)
        out.append(
            {
                "market": market,
                "days": int(len(s)),
                "mean_price_90d": round(float(last90["modal_price"].mean()), 2),
                "min_price_90d": float(last90["modal_price"].min()),
                "max_price_90d": float(last90["modal_price"].max()),
                "volatility_pct": round(float(returns.iloc[-90:].std() * 100), 2)
                if len(returns) > 10
                else None,
                "cv_90d_pct": round(
                    float(last90["modal_price"].std() / last90["modal_price"].mean() * 100), 2
                ),
                "price_arrival_correlation": None if corr is None else round(corr, 3),
                "price_flexibility": price_flexibility(s, a),
                "monthly_avg_price": {int(k): round(float(v), 2) for k, v in monthly.items()},
                "models": None if fc is None else fc["models"],
                "selected_model": None if fc is None else fc["selected_model"],
                "scatter": [
                    {"arrival": round(float(r.arrival_qtl), 1), "price": float(r.modal_price)}
                    for r in s.iloc[-180:].itertuples()
                    if not pd.isna(r.arrival_qtl)
                ],
            }
        )
    return {"commodity": commodity, "markets": out}


def require(db: Session) -> tuple[Dataset, Assumptions]:
    return datasets.require_active(db), settings_service.load_assumptions(db)
