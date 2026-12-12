"""Builds grounded, structured answers from platform data. The frontend renders them in the
reply language; an optional LLM may rephrase them but never adds facts."""

from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.repositories import records as rec_repo
from app.schemas.market import CompareMarket, CompareRequest
from app.services import settings_service
from app.services.assistant.nlu import Parsed
from app.services.market import hub

MAX_ROWS = 6


def _sources(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: dict[tuple, dict[str, Any]] = {}
    for r in rows:
        key = (r.get("source"), r.get("data_kind"))
        d = r.get("date") or r.get("last_date") or (r.get("freshness") or {}).get("reported_date")
        if key not in seen or (d and d > (seen[key]["latest_date"] or "")):
            seen[key] = {
                "source": r.get("source"),
                "data_kind": r.get("data_kind") or (r.get("data_kinds") or [None])[0],
                "latest_date": d,
            }
    return list(seen.values())


def _scopes(p: Parsed) -> list[tuple[str | None, str | None]]:
    """Narrowest area first, then wider: district -> state -> all India."""
    out: list[tuple[str | None, str | None]] = []
    for sc in ((p.state_code, p.district), (p.state_code, None), (None, None)):
        if sc not in out:
            out.append(sc)
    return out


def _area(p: Parsed) -> dict[str, Any]:
    return {"state_code": p.state_code, "district": p.district}


def answer(db: Session, settings: Settings, p: Parsed) -> dict[str, Any]:
    if rec_repo.count(db) == 0 and p.intent not in ("help", "unknown"):
        return {"kind": "no_data", "data": {}}
    needs_crop = ("price", "best_market", "forecast", "compare")
    if p.intent in needs_crop and not p.crop_id:
        return {"kind": "need_crop", "data": {"intent": p.intent}}
    fn = {
        "price": _price,
        "best_market": _best_market,
        "compare": _best_market,
        "forecast": _forecast,
        "arrivals": _arrivals,
        "excess_supply": _excess,
        "explain_alert": _explain_alert,
        "report": _report,
        "transport": _transport,
    }.get(p.intent)
    if fn is None:
        return {"kind": "help", "data": {}}
    try:
        return fn(db, settings, p)
    except AppError as exc:
        return {"kind": "unavailable", "data": {"code": exc.code, "intent": p.intent}}


def _price(db, settings, p: Parsed) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for key in p.market_keys[:3]:
        rows += hub.latest_prices(db, crop_id=p.crop_id, market_key=key, limit=3)["rows"]
    scope = "markets"
    if not rows and p.district:
        rows, scope = (
            hub.latest_prices(db, crop_id=p.crop_id, state_code=p.state_code, district=p.district)["rows"],
            "district",
        )
    if not rows and p.state_code:
        rows, scope = hub.latest_prices(db, crop_id=p.crop_id, state_code=p.state_code)["rows"], "state"
    if not rows:
        rows, scope = hub.latest_prices(db, crop_id=p.crop_id)["rows"], "india"
    if not rows:
        return {"kind": "no_crop_data", "data": {"crop_id": p.crop_id}}
    rows = rows[:MAX_ROWS]
    return {
        "kind": "price",
        "data": {"crop_id": p.crop_id, "scope": scope, "rows": rows, **_area(p)},
        "sources": _sources(rows),
    }


def _best_market(db, settings, p: Parsed) -> dict[str, Any]:
    keys = list(p.market_keys)
    if len(keys) < 2:
        latest: list[dict[str, Any]] = []
        for st, _d in _scopes(p):
            latest = hub.latest_prices(db, crop_id=p.crop_id, state_code=st, lookback_days=7)["rows"]
            if latest:
                break
        for r in latest:
            if r["market_key"] not in keys:
                keys.append(r["market_key"])
            if len(keys) >= 5:
                break
    if not keys:
        return {"kind": "no_crop_data", "data": {"crop_id": p.crop_id}}
    rate = settings_service.load_assumptions(db).transport.rate_per_qtl_per_km
    only_one_distance = p.distance_km if len(p.market_keys) == 1 else None
    req = CompareRequest(
        crop_id=p.crop_id,
        quantity_qtl=p.quantity_qtl or 10,
        markets=[
            CompareMarket(market_key=k, distance_km=only_one_distance if k in p.market_keys else None)
            for k in keys[:6]
        ],
        transport_rate_per_qtl_per_km=rate,
    )
    res = hub.compare(db, req)
    rows = [r for r in res["rows"] if r.get("available")]
    rows.sort(key=lambda r: -(r["price"]))
    return {
        "kind": "compare" if p.intent == "compare" else "best_market",
        "data": {
            "crop_id": p.crop_id,
            "quantity_qtl": req.quantity_qtl,
            "quantity_assumed": p.quantity_qtl is None,
            "rows": rows[:MAX_ROWS],
            "ranking": res["ranking"],
            "missing_transport": res["missing_transport"],
            "explanation": res["explanation"],
            "rate": rate,
            **_area(p),
        },
        "sources": _sources([{**r, "date": r["price_date"], "source": None} for r in rows]),
    }


def _pick_market(db, p: Parsed) -> str | None:
    for key in p.market_keys:
        if hub.latest_prices(db, crop_id=p.crop_id, market_key=key, limit=1)["rows"]:
            return key
    rows: list[dict[str, Any]] = []
    for st, d in _scopes(p):
        rows = hub.latest_prices(db, crop_id=p.crop_id, state_code=st, district=d, lookback_days=14)["rows"]
        if rows:
            break
    if not rows:
        return None
    # The market with the most records for this crop (longest history -> most reliable forecast).
    counts = {
        r["market_key"]: (
            rec_repo.mandi(db, r["market_key"]).record_count if rec_repo.mandi(db, r["market_key"]) else 0
        )
        for r in rows
    }
    return max(counts, key=counts.get)


def _forecast(db, settings, p: Parsed) -> dict[str, Any]:
    key = _pick_market(db, p)
    if key is None:
        return {"kind": "no_crop_data", "data": {"crop_id": p.crop_id}}
    try:
        fc = hub.forecast(db, settings, crop_id=p.crop_id, market_key=key, variety=None, horizon=7)
    except AppError as exc:
        return {
            "kind": "forecast_unavailable",
            "data": {"crop_id": p.crop_id, "market_key": key, "code": exc.code, "details": exc.details},
        }
    last = fc["forecast"][-1]
    sel = next(m for m in fc["models"] if m["id"] == fc["selected_model"])
    base = next(m for m in fc["models"] if m["id"] == fc["baseline_model"])
    m = rec_repo.mandi(db, key)
    change = round((last["price"] / fc["last_price"] - 1) * 100, 1)
    return {
        "kind": "forecast",
        "data": {
            "crop_id": p.crop_id,
            "market_key": key,
            "market": m.name if m else key,
            "last_price": fc["last_price"],
            "last_date": fc["last_observed_date"],
            "end": last,
            "change_pct": change,
            "direction": "up" if change > 2 else "down" if change < -2 else "flat",
            "model": fc["selected_model"],
            "mae": sel["mae"],
            "baseline_mae": base["mae"],
            "beats_baseline": sel["id"] == base["id"] or sel.get("beats_baseline", False),
            "data_kinds": fc["data_kinds"],
            "limitations": fc.get("limitations", []),
        },
        "sources": [
            {"source": None, "data_kind": fc["data_kinds"][0], "latest_date": fc["last_observed_date"]}
        ],
        "disclaimer": "forecast",
    }


def _signals(db, p: Parsed, crop: bool = True, want=lambda sg: bool(sg["markets"])) -> dict[str, Any]:
    """Signals for the narrowest area that has results; widens the area, then drops the crop filter."""
    sg: dict[str, Any] = {"markets": [], "alerts": []}
    crops = [p.crop_id, None] if (crop and p.crop_id) else [None]
    market = p.market_keys[0] if len(p.market_keys) == 1 else None
    for cid in crops:
        for st, d in _scopes(p):
            sg = hub.signals(
                db,
                crop_id=cid,
                state_code=st,
                district=d,
                market_key=market if (st, d) == (p.state_code, p.district) else None,
            )
            if want(sg):
                sg["scope"] = {"crop_id": cid, "state_code": st, "district": d}
                return sg
    sg["scope"] = None
    return sg


def _arrivals(db, settings, p: Parsed) -> dict[str, Any]:
    sg = _signals(db, p, want=lambda g: any(m.get("supply_qtl_per_day") is not None for m in g["markets"]))
    rows = [m for m in sg["markets"] if m.get("supply_qtl_per_day") is not None]
    rows.sort(key=lambda m: -(m["arrival_ratio"] or 0))
    if not rows:
        return {
            "kind": "no_arrivals",
            "data": {"crop_id": p.crop_id, "has_prices": bool(sg["markets"]), **_area(p)},
        }
    keep = [
        "crop_id",
        "market",
        "district",
        "state",
        "last_date",
        "supply_qtl_per_day",
        "normal_arrivals_qtl_per_day",
        "arrival_ratio",
        "status",
        "price_change_pct",
        "data_kinds",
    ]
    out = [{k: r.get(k) for k in keep} for r in rows[:MAX_ROWS]]
    return {
        "kind": "arrivals",
        "data": {"crop_id": p.crop_id, "rows": out, "scope": sg.get("scope"), **_area(p)},
        "sources": _sources([{**r, "data_kind": r["data_kinds"][0]} for r in rows]),
    }


def _excess(db, settings, p: Parsed) -> dict[str, Any]:
    sg = _signals(
        db, p, want=lambda g: any(a["type"] in ("excess_arrivals", "oversupply") for a in g["alerts"])
    )
    alerts = [a for a in sg["alerts"] if a["type"] in ("excess_arrivals", "oversupply")]
    seen, rows = set(), []
    for a in alerts:
        k = (a["crop_id"], a["market_key"])
        if k in seen:
            continue
        seen.add(k)
        rows.append(
            {k2: a.get(k2) for k2 in ("crop_id", "market", "district", "state", "severity", "value", "basis")}
            | {
                "date": a["freshness"]["reported_date"],
                "price_change_pct": a["metrics"]["price_change_pct"],
                "data_kind": a["data_kinds"][0],
            }
        )
    if not rows:
        return {
            "kind": "no_excess",
            "data": {"crop_id": p.crop_id, "has_arrivals": sg.get("has_arrivals", False), **_area(p)},
        }
    return {
        "kind": "excess_supply",
        "data": {"crop_id": p.crop_id, "rows": rows[:MAX_ROWS], "scope": sg.get("scope"), **_area(p)},
        "sources": _sources(rows),
    }


def _explain_alert(db, settings, p: Parsed) -> dict[str, Any]:
    sg = _signals(db, p, want=lambda g: bool(g["alerts"]))
    if not sg["alerts"]:
        return {"kind": "no_alerts", "data": {"crop_id": p.crop_id, **_area(p)}}
    a = sg["alerts"][0]
    m = a["metrics"]
    keep = (
        "recent_price",
        "baseline_price",
        "price_change_pct",
        "supply_qtl_per_day",
        "normal_arrivals_qtl_per_day",
        "arrival_ratio",
        "estimated_demand_qtl_per_day",
        "demand_basis",
        "estimated_surplus_qtl_per_day",
        "estimated_shortage_qtl_per_day",
        "volatility_cv_pct",
        "recent_window",
        "baseline_window",
    )
    return {
        "kind": "explain_alert",
        "data": {
            "alert": {
                k: a.get(k)
                for k in (
                    "type",
                    "severity",
                    "basis",
                    "value",
                    "threshold",
                    "crop_id",
                    "market",
                    "district",
                    "state",
                    "data_kinds",
                    "freshness",
                )
            },
            "metrics": {k: m.get(k) for k in keep},
        },
        "sources": [
            {"source": None, "data_kind": a["data_kinds"][0], "latest_date": a["freshness"]["reported_date"]}
        ],
    }


def _report(db, settings, p: Parsed) -> dict[str, Any]:
    o: dict[str, Any] = {}
    for st, d in _scopes(p):
        o = hub.overview(db, state_code=st, district=d, crop_id=None)
        if o.get("area_has_data"):
            break
    if not o.get("area_has_data"):
        return {"kind": "no_data", "data": _area(p)}
    sg = _signals(db, p, crop=p.crop_id is not None)
    from collections import Counter

    counts = Counter(a["type"] for a in sg["alerts"])
    return {
        "kind": "report",
        "data": {
            "latest_date": o["latest_date"],
            "markets_reporting": o["markets_reporting"],
            "commodities_reporting": o["commodities_reporting"],
            "crop_id": o["crop_id"],
            "best_prices": o["best_prices"][:3],
            "alert_counts": dict(counts),
            "data_kinds": o["data_kinds"],
            "top_alert": {
                k: sg["alerts"][0].get(k) for k in ("type", "crop_id", "market", "value", "severity")
            }
            if sg["alerts"]
            else None,
            **_area(p),
        },
        "sources": [{"source": None, "data_kind": o["data_kinds"][0], "latest_date": o["latest_date"]}],
    }


def _transport(db, settings, p: Parsed) -> dict[str, Any]:
    t = settings_service.load_assumptions(db).transport
    if p.distance_km is None:
        return {
            "kind": "need_distance",
            "data": {"rate": t.rate_per_qtl_per_km, "handling": t.handling_per_qtl},
        }
    qty = p.quantity_qtl or 10
    per_qtl = p.distance_km * t.rate_per_qtl_per_km + t.handling_per_qtl
    return {
        "kind": "transport",
        "data": {
            "distance_km": p.distance_km,
            "quantity_qtl": qty,
            "quantity_assumed": p.quantity_qtl is None,
            "rate": t.rate_per_qtl_per_km,
            "handling": t.handling_per_qtl,
            "per_qtl": round(per_qtl, 2),
            "total": round(per_qtl * qty, 2),
            "crop_id": p.crop_id,
        },
    }
