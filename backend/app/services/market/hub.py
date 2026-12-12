"""Queries and analytics over market records (official or uploaded). Pure business logic:
all database access goes through app.repositories.

Provenance vocabulary used in every response
  observed   – a value reported by the source (price, arrivals, traded quantity)
  estimated  – derived by a documented formula from observed values (demand, surplus, shortage)
  forecast   – produced by a forecasting model
"""

import copy
from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import InsufficientDataError, NotFoundError
from app.repositories import records as rec_repo
from app.schemas.market import CompareRequest, SignalRules, SimulateRequest
from app.services import forecasting
from app.services.market import crop_master, freshness, regions

SETTINGS_KEY = "market_signal_rules"


# ---------------------------------------------------------------------------------------------
# Rules (stored with the other app settings)
# ---------------------------------------------------------------------------------------------


def load_rules(db: Session) -> SignalRules:
    from app.db.models import AppSetting

    row = db.get(AppSetting, SETTINGS_KEY)
    return SignalRules.model_validate(row.value) if row else SignalRules()


def save_rules(db: Session, rules: SignalRules) -> SignalRules:
    from app.db.models import AppSetting

    row = db.get(AppSetting, SETTINGS_KEY)
    if row is None:
        db.add(AppSetting(key=SETTINGS_KEY, value=rules.model_dump()))
    else:
        row.value = rules.model_dump()
    db.commit()
    return rules


# ---------------------------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------------------------


def _f(v: Any, nd: int = 2) -> float | None:
    if v is None:
        return None
    try:
        fv = float(v)
    except (TypeError, ValueError):
        return None
    return None if np.isnan(fv) else round(fv, nd)


def _s(v: Any) -> Any:
    """A text field from a DataFrame row: pandas may turn a missing value into NaN."""
    return None if v is None or (isinstance(v, float) and np.isnan(v)) else v


def _record_out(r: pd.Series) -> dict[str, Any]:
    retrieved = (
        r["retrieved_at"].to_pydatetime()
        if hasattr(r["retrieved_at"], "to_pydatetime")
        else r["retrieved_at"]
    )
    return {
        "market_key": _s(r["market_key"]),
        "market": _s(r["market"]),
        "district": _s(r["district"]),
        "state": _s(r["state"]),
        "state_code": _s(r["state_code"]),
        "commodity": _s(r["commodity"]),
        "crop_id": _s(r["crop_id"]),
        "variety": _s(r["variety"]),
        "grade": _s(r["grade"]),
        "date": r["arrival_date"].isoformat(),
        "min_price": _f(r["min_price"]),
        "max_price": _f(r["max_price"]),
        "modal_price": _f(r["modal_price"]),
        "arrival_qtl": _f(r["arrival_qtl"], 1),
        "traded_qtl": _f(r["traded_qtl"], 1),
        "price_unit": "Rs/quintal",
        "price_unit_reported": r["price_unit_reported"],
        "source": r["source"],
        "data_kind": r["data_kind"],
        "freshness": freshness.describe(r["arrival_date"], retrieved),
    }


def _summary(df: pd.DataFrame) -> dict[str, Any]:
    if df.empty:
        return {
            "records": 0,
            "data_kinds": [],
            "sources": [],
            "latest_date": None,
            "freshness": freshness.describe(None),
        }
    last = df["arrival_date"].max()
    retrieved = df.loc[df["arrival_date"] == last, "retrieved_at"].max()
    retrieved = retrieved.to_pydatetime() if hasattr(retrieved, "to_pydatetime") else retrieved
    return {
        "records": int(len(df)),
        "data_kinds": sorted(df["data_kind"].unique().tolist()),
        "sources": sorted(df["source"].unique().tolist()),
        "latest_date": last.isoformat(),
        "freshness": freshness.describe(last, retrieved),
    }


def _require_crop(db: Session, crop_id: str) -> dict[str, Any]:
    c = crop_master.get(db, crop_id)
    if c is None:
        raise NotFoundError(f"Unknown crop '{crop_id}'.", code="unknown_crop")
    return c


# ---------------------------------------------------------------------------------------------
# Prices and history
# ---------------------------------------------------------------------------------------------


def latest_prices(
    db: Session,
    *,
    crop_id: str | None = None,
    state_code: str | None = None,
    district: str | None = None,
    market_key: str | None = None,
    variety: str | None = None,
    on: date | None = None,
    lookback_days: int = 30,
    limit: int = 500,
) -> dict[str, Any]:
    """Latest report per market × commodity × variety × grade (or exactly `on` that date)."""
    if crop_id:
        _require_crop(db, crop_id)
    end = on or rec_repo.latest_date(db, crop_id=crop_id, state_code=state_code, market_key=market_key)
    if end is None:
        return {"rows": [], "summary": _summary(pd.DataFrame()), "total": 0}
    start = on or (end - timedelta(days=lookback_days))
    df = rec_repo.frame(
        db,
        crop_id=crop_id,
        state_code=state_code,
        district=district,
        market_keys=[market_key] if market_key else None,
        variety=variety,
        date_from=start,
        date_to=end,
    )
    if df.empty:
        return {"rows": [], "summary": _summary(df), "total": 0}
    df = (
        df.sort_values("arrival_date")
        .groupby(["market_key", "commodity", "variety", "grade"], as_index=False)
        .tail(1)
    )
    df = df.assign(price_flag=_price_flags(df))
    if crop_id:
        # One crop: best price first is what a seller looks for.
        df = df.sort_values(["arrival_date", "modal_price"], ascending=[False, False])
    else:
        # All crops: highest price first would only list flowers, spices and source errors.
        df = df.sort_values(
            ["arrival_date", "commodity", "state", "market"], ascending=[False, True, True, True]
        )
    rows = []
    for _, r in df.head(limit).iterrows():
        out = _record_out(r)
        out["price_flag"] = r["price_flag"]
        rows.append(out)
    return {
        "rows": rows,
        "summary": _summary(df),
        "total": int(len(df)),
        "by_state": _by_state(df) if crop_id else [],
        "unusual_prices": int(df["price_flag"].notna().sum()),
    }


UNUSUAL_PRICE_FACTOR = 10.0
UNUSUAL_PRICE_MIN_REPORTS = 5


def _price_flags(df: pd.DataFrame) -> pd.Series:
    """Marks a reported modal price more than 10x above or below the median of the same commodity
    on the same day (with at least 5 reports). The price is still shown as reported; the flag
    only tells the reader to check it against the source."""
    keys = ["commodity", "arrival_date"]
    med = df.groupby(keys)["modal_price"].transform("median")
    n = df.groupby(keys)["modal_price"].transform("count")
    enough = n >= UNUSUAL_PRICE_MIN_REPORTS
    flags = pd.Series([None] * len(df), index=df.index, dtype=object)
    flags[enough & (df["modal_price"] > med * UNUSUAL_PRICE_FACTOR)] = "unusual_high"
    flags[enough & (df["modal_price"] < med / UNUSUAL_PRICE_FACTOR)] = "unusual_low"
    return flags


def _by_state(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Latest modal prices of one crop summarised per state (unusual prices left out)."""
    d = df[df["price_flag"].isna()]
    if d.empty:
        return []
    g = d.groupby(["state_code", "state"], dropna=False)["modal_price"]
    out = [
        {
            "state_code": _s(code),
            "state": _s(name),
            "mandis": int(d.loc[grp.index, "market_key"].nunique()),
            "median_price": _f(grp.median()),
            "min_price": _f(grp.min()),
            "max_price": _f(grp.max()),
        }
        for (code, name), grp in g
    ]
    return sorted(out, key=lambda x: -(x["median_price"] or 0))


def _series(df: pd.DataFrame, variety: str | None) -> tuple[pd.DataFrame, str]:
    """One daily series for one market: a single variety (most reported unless given), median over grades."""
    if df.empty:
        return df, ""
    if variety is None:
        recent = df[df["arrival_date"] >= df["arrival_date"].max() - timedelta(days=90)]
        counts = recent["variety"].value_counts()  # variety is always a string ("" when unreported)
        # Most reported variety; ties go to the alphabetically first (same rule as _series_many).
        variety = min(counts[counts == counts.max()].index)
    d = df[df["variety"] == variety]
    g = d.groupby("arrival_date").agg(
        modal_price=("modal_price", "median"),
        min_price=("min_price", "median"),
        max_price=("max_price", "median"),
        arrival_qtl=("arrival_qtl", lambda s: s.sum(min_count=1)),
        traded_qtl=("traded_qtl", lambda s: s.sum(min_count=1)),
    )
    g.index = pd.to_datetime(g.index)
    return g.sort_index(), variety


_SERIES_AGG = {"modal_price": "median", "min_price": "median", "max_price": "median"}


def _series_many(df: pd.DataFrame) -> dict[tuple[str, str], tuple[pd.DataFrame, str]]:
    """`_series` for every (crop_id, market_key) at once — one aggregation instead of one per market.

    Same rules: the most reported variety in the market's last 90 days, median over grades,
    arrivals / traded quantities summed (missing stays missing).
    """
    if df.empty:
        return {}
    keys = ["crop_id", "market_key"]
    last = df.groupby(keys)["arrival_date"].transform("max")
    recent = df[df["arrival_date"] >= last - timedelta(days=90)]
    counts = recent.groupby([*keys, "variety"]).size().rename("n").reset_index()
    counts = counts.sort_values([*keys, "n", "variety"], ascending=[True, True, False, True])
    pick = counts.drop_duplicates(keys).set_index(keys)["variety"].rename("_variety")
    chosen = pick.to_dict()
    d = df.join(pick, on=keys)
    d = d[d["variety"] == d["_variety"]].astype({"arrival_qtl": float, "traded_qtl": float})
    grouped = d.groupby([*keys, "arrival_date"])
    agg = grouped.agg(_SERIES_AGG)
    agg["arrival_qtl"] = grouped["arrival_qtl"].sum(min_count=1)
    agg["traded_qtl"] = grouped["traded_qtl"].sum(min_count=1)
    agg = agg.reset_index()  # sorted by crop, market, date
    cols = ["modal_price", "min_price", "max_price", "arrival_qtl", "traded_qtl"]
    values = agg[cols].to_numpy(dtype=float)
    dates = pd.DatetimeIndex(pd.to_datetime(agg["arrival_date"]), name="arrival_date")
    pairs = list(zip(agg["crop_id"], agg["market_key"], strict=True))
    out: dict[tuple[str, str], tuple[pd.DataFrame, str]] = {}
    start = 0
    for i in range(1, len(pairs) + 1):
        if i == len(pairs) or pairs[i] != pairs[start]:
            k = pairs[start]
            out[k] = (pd.DataFrame(values[start:i], index=dates[start:i], columns=cols), chosen[k])
            start = i
    return out


def history(
    db: Session, *, crop_id: str, market_keys: list[str], variety: str | None = None, days: int = 180
) -> dict[str, Any]:
    _require_crop(db, crop_id)
    out = []
    for key in market_keys[:8]:
        end = rec_repo.latest_date(db, crop_id=crop_id, market_key=key)
        if end is None:
            out.append({"market_key": key, "available": False, "points": []})
            continue
        df = rec_repo.frame(
            db, crop_id=crop_id, market_keys=[key], date_from=end - timedelta(days=days), date_to=end
        )
        s, v = _series(df, variety)
        m = rec_repo.mandi(db, key)
        out.append(
            {
                "market_key": key,
                "market": m.name if m else key,
                "district": m.district if m else "",
                "state": m.state if m else "",
                "available": not s.empty,
                "variety": v,
                "data_kinds": sorted(df["data_kind"].unique().tolist()),
                "points": [
                    {
                        "date": i.date().isoformat(),
                        "modal_price": _f(r.modal_price),
                        "min_price": _f(r.min_price),
                        "max_price": _f(r.max_price),
                        "arrival_qtl": _f(r.arrival_qtl, 1),
                        "traded_qtl": _f(r.traded_qtl, 1),
                    }
                    for i, r in s.iterrows()
                ],
                "freshness": freshness.describe(end),
            }
        )
    return {"crop_id": crop_id, "series": out}


# ---------------------------------------------------------------------------------------------
# Supply-demand signals
# ---------------------------------------------------------------------------------------------

SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2}


def _analyse_single_day(s: pd.DataFrame) -> dict[str, Any]:
    """`analyse_series` for a one-day series (common right after the first sync): no baseline,
    no change and no volatility can be measured, so there are never alerts. Same metrics."""
    day = s.index[0].date().isoformat()
    row = s.iloc[0]
    supply = _f(row["arrival_qtl"], 1)
    traded = _f(row["traded_qtl"], 1)
    m: dict[str, Any] = {
        "last_date": day,
        "last_price": _f(row["modal_price"]),
        "recent_points": 1,
        "baseline_points": 0,
        "recent_window": [day, day],
        "baseline_window": None,
        "baseline_price": None,
        "recent_price": _f(row["modal_price"]),
        "price_change_pct": None,
        "last_change_pct": None,
        "zscore": None,
        "volatility_cv_pct": None,
        "same_season_last_year_price": None,
        "supply_qtl_per_day": supply,
        "normal_arrivals_qtl_per_day": None,
        "normal_arrivals_basis": None,
        "arrival_ratio": None,
        "traded_qtl_per_day": traded,
        "estimated_demand_qtl_per_day": traded,
        "demand_basis": "observed_traded_quantity" if traded is not None else "unavailable",
    }
    gap = supply - traded if supply is not None and traded is not None else None
    m["estimated_surplus_qtl_per_day"] = (
        _f(gap, 1) if gap is not None and gap > 0 else (0.0 if gap is not None else None)
    )
    m["estimated_shortage_qtl_per_day"] = (
        _f(-gap, 1) if gap is not None and gap < 0 else (0.0 if gap is not None else None)
    )
    m["status"] = "unknown"
    return {"metrics": m, "alerts": []}


def analyse_series(s: pd.DataFrame, rules: SignalRules, shelf_life_days: int) -> dict[str, Any]:
    """Transparent indicators for one market series. Returns metrics + alerts (without location)."""
    if len(s) == 1 and rules.min_baseline_points >= 1:
        return _analyse_single_day(s)
    last = s.index.max()
    recent = s[s.index > last - pd.Timedelta(days=rules.recent_days)]
    base = s[
        (s.index <= last - pd.Timedelta(days=rules.recent_days))
        & (s.index > last - pd.Timedelta(days=rules.recent_days + rules.baseline_days))
    ]
    m: dict[str, Any] = {
        "last_date": last.date().isoformat(),
        "last_price": _f(s["modal_price"].iloc[-1]),
        "recent_points": int(len(recent)),
        "baseline_points": int(len(base)),
        "recent_window": [recent.index.min().date().isoformat(), last.date().isoformat()],
        "baseline_window": [base.index.min().date().isoformat(), base.index.max().date().isoformat()]
        if len(base)
        else None,
    }
    enough = len(base) >= rules.min_baseline_points and len(recent) >= 1
    # Price movement vs baseline
    base_price = base["modal_price"].median() if enough else None
    recent_price = recent["modal_price"].mean()
    m["baseline_price"] = _f(base_price)
    m["recent_price"] = _f(recent_price)
    m["price_change_pct"] = _f((recent_price / base_price - 1) * 100, 1) if base_price else None
    # Day-to-day change as a z-score of log returns in the baseline
    m["last_change_pct"] = m["zscore"] = None
    if len(s) >= 2:
        prev = s["modal_price"].iloc[-2]
        m["last_change_pct"] = _f((s["modal_price"].iloc[-1] / prev - 1) * 100, 1)
        rets = np.log(base["modal_price"]).diff().dropna()
        if len(rets) >= rules.min_baseline_points and rets.std() > 0:
            m["zscore"] = _f((np.log(s["modal_price"].iloc[-1] / prev) - rets.mean()) / rets.std(), 2)
    last14 = s[s.index > last - pd.Timedelta(days=14)]["modal_price"]
    m["volatility_cv_pct"] = (
        _f(last14.std() / last14.mean() * 100, 1) if len(last14) >= 5 and last14.mean() else None
    )
    # Same season last year (±21 days) where history allows
    ly = s[(s.index >= last - pd.Timedelta(days=365 + 21)) & (s.index <= last - pd.Timedelta(days=365 - 21))]
    m["same_season_last_year_price"] = _f(ly["modal_price"].median()) if len(ly) >= 3 else None
    # Supply (observed arrivals)
    arr_recent = recent["arrival_qtl"].dropna()
    arr_base = base["arrival_qtl"].dropna()
    arr_ly = ly["arrival_qtl"].dropna()
    m["supply_qtl_per_day"] = _f(arr_recent.mean(), 1) if len(arr_recent) else None
    m["normal_arrivals_qtl_per_day"] = None
    m["normal_arrivals_basis"] = None
    if len(arr_ly) >= 3:
        m["normal_arrivals_qtl_per_day"], m["normal_arrivals_basis"] = (
            _f(arr_ly.median(), 1),
            "same_season_last_year",
        )
    elif len(arr_base) >= rules.min_baseline_points:
        m["normal_arrivals_qtl_per_day"], m["normal_arrivals_basis"] = (
            _f(arr_base.median(), 1),
            "baseline_median",
        )
    ratio = None
    if m["supply_qtl_per_day"] is not None and m["normal_arrivals_qtl_per_day"]:
        ratio = m["supply_qtl_per_day"] / m["normal_arrivals_qtl_per_day"]
    m["arrival_ratio"] = _f(ratio, 3)
    # Traded quantity (observed only when the source reports it)
    traded = recent["traded_qtl"].dropna()
    m["traded_qtl_per_day"] = _f(traded.mean(), 1) if len(traded) else None
    # Estimated demand: observed traded quantity if available, else the normal arrival level
    if m["traded_qtl_per_day"] is not None:
        m["estimated_demand_qtl_per_day"], m["demand_basis"] = (
            m["traded_qtl_per_day"],
            "observed_traded_quantity",
        )
    elif m["normal_arrivals_qtl_per_day"] is not None:
        m["estimated_demand_qtl_per_day"], m["demand_basis"] = (
            m["normal_arrivals_qtl_per_day"],
            m["normal_arrivals_basis"],
        )
    else:
        m["estimated_demand_qtl_per_day"], m["demand_basis"] = None, "unavailable"
    gap = None
    if m["supply_qtl_per_day"] is not None and m["estimated_demand_qtl_per_day"] is not None:
        gap = m["supply_qtl_per_day"] - m["estimated_demand_qtl_per_day"]
    m["estimated_surplus_qtl_per_day"] = (
        _f(gap, 1) if gap is not None and gap > 0 else (0.0 if gap is not None else None)
    )
    m["estimated_shortage_qtl_per_day"] = (
        _f(-gap, 1) if gap is not None and gap < 0 else (0.0 if gap is not None else None)
    )

    alerts: list[dict[str, Any]] = []
    pc, z = m["price_change_pct"], m["zscore"]

    def add(
        kind: str, severity: str, basis: str, value: float | None, threshold: float, evidence: list[str]
    ) -> None:
        alerts.append(
            {
                "type": kind,
                "severity": severity,
                "basis": basis,
                "value": value,
                "threshold": threshold,
                "evidence": evidence,
            }
        )

    if ratio is not None and ratio >= rules.excess_arrival_ratio:
        sev = "high" if ratio >= rules.high_excess_arrival_ratio else "medium"
        add(
            "excess_arrivals",
            sev,
            "observed",
            _f((ratio - 1) * 100, 0),
            rules.excess_arrival_ratio,
            ["supply_qtl_per_day", "normal_arrivals_qtl_per_day", "arrival_ratio"],
        )
        if pc is not None and pc < 0:
            add(
                "oversupply",
                "high" if pc <= -rules.price_move_pct else "medium",
                "estimated",
                pc,
                rules.excess_arrival_ratio,
                ["arrival_ratio", "price_change_pct", "estimated_surplus_qtl_per_day"],
            )
            if shelf_life_days <= rules.perishable_shelf_days:
                add(
                    "wastage_risk",
                    sev,
                    "estimated",
                    shelf_life_days,
                    rules.perishable_shelf_days,
                    ["arrival_ratio", "price_change_pct", "shelf_life_days"],
                )
    if ratio is not None and ratio <= rules.shortage_arrival_ratio:
        sev = "high" if ratio <= rules.severe_shortage_arrival_ratio else "medium"
        add(
            "shortage",
            sev,
            "estimated",
            _f((1 - ratio) * 100, 0),
            rules.shortage_arrival_ratio,
            [
                "supply_qtl_per_day",
                "normal_arrivals_qtl_per_day",
                "arrival_ratio",
                "estimated_shortage_qtl_per_day",
            ],
        )
    if (pc is not None and pc <= -rules.price_move_pct) or (z is not None and z <= -rules.zscore_threshold):
        add(
            "price_drop",
            "high" if pc is not None and pc <= -2 * rules.price_move_pct else "medium",
            "observed",
            pc if pc is not None else m["last_change_pct"],
            rules.price_move_pct,
            ["recent_price", "baseline_price", "price_change_pct", "zscore"],
        )
    if (pc is not None and pc >= rules.price_move_pct) or (z is not None and z >= rules.zscore_threshold):
        add(
            "price_rise",
            "high" if pc is not None and pc >= 2 * rules.price_move_pct else "medium",
            "observed",
            pc if pc is not None else m["last_change_pct"],
            rules.price_move_pct,
            ["recent_price", "baseline_price", "price_change_pct", "zscore"],
        )
    cv = m["volatility_cv_pct"]
    if cv is not None and cv >= rules.volatility_cv_pct:
        add(
            "volatility",
            "high" if cv >= 2 * rules.volatility_cv_pct else "low",
            "observed",
            cv,
            rules.volatility_cv_pct,
            ["volatility_cv_pct"],
        )
    status = "unknown"
    if ratio is not None:
        status = (
            "surplus"
            if ratio >= rules.excess_arrival_ratio
            else "shortage"
            if ratio <= rules.shortage_arrival_ratio
            else "balanced"
        )
    m["status"] = status
    return {"metrics": m, "alerts": alerts}


_signals_cache: dict[tuple, dict[str, Any]] = {}
_SIGNALS_CACHE_SIZE = 32


def signals(
    db: Session,
    *,
    crop_id: str | None = None,
    state_code: str | None = None,
    district: str | None = None,
    market_key: str | None = None,
    limit: int = 200,
) -> dict[str, Any]:
    """Cached per filter set; recomputed when records, rules or the date change."""
    rules = load_rules(db)
    key = (
        crop_id,
        state_code,
        district,
        market_key,
        limit,
        rules.model_dump_json(),
        rec_repo.fingerprint(db),
        freshness.today_ist(),
    )
    hit = _signals_cache.get(key)
    if hit is None:
        hit = _compute_signals(
            db,
            rules,
            crop_id=crop_id,
            state_code=state_code,
            district=district,
            market_key=market_key,
            limit=limit,
        )
        if len(_signals_cache) >= _SIGNALS_CACHE_SIZE:
            _signals_cache.pop(next(iter(_signals_cache)))
        _signals_cache[key] = hit
    return copy.deepcopy(hit)


def _compute_signals(
    db: Session,
    rules: SignalRules,
    *,
    crop_id: str | None,
    state_code: str | None,
    district: str | None,
    market_key: str | None,
    limit: int,
) -> dict[str, Any]:
    end = rec_repo.latest_date(db, crop_id=crop_id, state_code=state_code, market_key=market_key)
    if end is None:
        return {"rules": rules.model_dump(), "markets": [], "alerts": [], "summary": _summary(pd.DataFrame())}
    start = end - timedelta(days=rules.recent_days + rules.baseline_days + 400)
    df = rec_repo.frame(
        db,
        crop_id=crop_id,
        state_code=state_code,
        district=district,
        market_keys=[market_key] if market_key else None,
        date_from=start,
        date_to=end,
    )
    df = df[df["crop_id"].notna()]
    cutoff = end - timedelta(days=rules.max_data_age_days)
    rows, alerts = [], []
    # Supply concentration: share of each market in its state's recent arrivals for the crop.
    recent_cut = end - timedelta(days=rules.recent_days)
    rec_arr = df[(df["arrival_date"] > recent_cut) & df["arrival_qtl"].notna()]
    state_tot = rec_arr.groupby(["crop_id", "state_code"])["arrival_qtl"].sum()
    mkt_tot = rec_arr.groupby(["crop_id", "state_code", "market_key"])["arrival_qtl"].sum()
    series = _series_many(
        df[df.groupby(["crop_id", "market_key"])["arrival_date"].transform("max") >= cutoff]
    )
    # Per-market labels in one pass (the last row in date order carries the current names).
    keys = ["crop_id", "market_key"]
    last_rows = df.groupby(keys).tail(1).set_index(keys)
    last_dates = df.groupby(keys)["arrival_date"].max()
    kinds = df[[*keys, "data_kind"]].drop_duplicates().groupby(keys)["data_kind"].agg(sorted)
    for cid, key in sorted(series):
        crop = crop_master.get(db, cid)
        s, variety = series[(cid, key)]
        res = analyse_series(s, rules, crop["shelf_life_days"] if crop else 30)
        first = last_rows.loc[(cid, key)]
        share = None
        st = first["state_code"]
        if (cid, st, key) in mkt_tot.index and state_tot.get((cid, st)):
            share = _f(mkt_tot[(cid, st, key)] / state_tot[(cid, st)] * 100, 1)
        loc = {
            "crop_id": cid,
            "market_key": key,
            "market": first["market"],
            "district": first["district"],
            "state": first["state"],
            "state_code": st,
            "variety": variety,
            "data_kinds": list(kinds[(cid, key)]),
            "freshness": freshness.describe(last_dates[(cid, key)]),
        }
        res["metrics"]["supply_share_in_state_pct"] = share
        rows.append({**loc, **res["metrics"]})
        for a in res["alerts"]:
            alerts.append({**loc, **a, "id": f"{a['type']}:{cid}:{key}", "metrics": res["metrics"]})
    alerts.sort(
        key=lambda a: (SEVERITY_RANK[a["severity"]], a["freshness"]["age_days"] or 0, -(abs(a["value"] or 0)))
    )
    return {
        "rules": rules.model_dump(),
        "markets": rows[:limit],
        "alerts": alerts[:limit],
        "summary": _summary(df),
        "has_arrivals": bool(df["arrival_qtl"].notna().any()),
        "has_traded": bool(df["traded_qtl"].notna().any()),
    }


# ---------------------------------------------------------------------------------------------
# Forecast, comparison, overview
# ---------------------------------------------------------------------------------------------


def forecast(
    db: Session, settings: Settings, *, crop_id: str, market_key: str, variety: str | None, horizon: int
) -> dict[str, Any]:
    _require_crop(db, crop_id)
    df = rec_repo.frame(db, crop_id=crop_id, market_keys=[market_key])
    if df.empty:
        raise InsufficientDataError("No records for this crop in this market.", code="no_series")
    s, v = _series(df, variety)
    key = ("hub", crop_id, market_key, v, len(s), str(s.index.max()), float(s["modal_price"].iloc[-1]))
    series = s[["modal_price", "arrival_qtl"]].assign(price_imputed=False, arrival_imputed=False)
    fc = forecasting.forecast(series, horizon, settings, cache_key=key)
    return {
        "crop_id": crop_id,
        "market_key": market_key,
        "variety": v,
        "data_kinds": sorted(df["data_kind"].unique().tolist()),
        **fc,
    }


def compare(db: Session, req: CompareRequest) -> dict[str, Any]:
    _require_crop(db, req.crop_id)
    today = freshness.today_ist()
    rows = []
    for m in req.markets:
        mandi = rec_repo.mandi(db, m.market_key)
        df = rec_repo.frame(
            db,
            crop_id=req.crop_id,
            market_keys=[m.market_key],
            date_from=today - timedelta(days=max(req.max_price_age_days, 1) + 60),
        )
        if df.empty:
            rows.append(
                {
                    "market_key": m.market_key,
                    "market": mandi.name if mandi else m.market_key,
                    "available": False,
                    "reason": "no_recent_price",
                }
            )
            continue
        s, v = _series(df, req.variety)
        if s.empty:
            rows.append(
                {
                    "market_key": m.market_key,
                    "market": mandi.name if mandi else m.market_key,
                    "available": False,
                    "reason": "variety_not_reported",
                }
            )
            continue
        last = s.index.max().date()
        price = float(s["modal_price"].iloc[-1])
        age = (today - last).days
        if m.transport_cost_per_qtl is not None:
            transport, basis = m.transport_cost_per_qtl, "entered_cost"
        elif m.distance_km is not None:
            transport, basis = m.distance_km * req.transport_rate_per_qtl_per_km, "distance_x_rate"
        else:
            transport, basis = None, "missing"
        gross = price * req.quantity_qtl
        rows.append(
            {
                "market_key": m.market_key,
                "market": mandi.name if mandi else m.market_key,
                "district": mandi.district if mandi else "",
                "state": mandi.state if mandi else "",
                "available": True,
                "variety": v,
                "price": round(price, 2),
                "price_date": last.isoformat(),
                "price_age_days": age,
                "stale": age > req.max_price_age_days,
                "data_kinds": sorted(df["data_kind"].unique().tolist()),
                "gross": round(gross, 2),
                "transport_per_qtl": _f(transport),
                "transport_total": _f(transport * req.quantity_qtl) if transport is not None else None,
                "transport_basis": basis,
                "other_expenses_total": round(req.other_expenses_per_qtl * req.quantity_qtl, 2),
                "net": round(
                    gross
                    - (transport or 0) * req.quantity_qtl
                    - req.other_expenses_per_qtl * req.quantity_qtl,
                    2,
                )
                if transport is not None
                else None,
                "net_per_qtl": round(price - transport - req.other_expenses_per_qtl, 2)
                if transport is not None
                else None,
            }
        )
    ranked = sorted([r for r in rows if r.get("net") is not None and not r["stale"]], key=lambda r: -r["net"])
    for i, r in enumerate(ranked, 1):
        r["rank"] = i
    best = ranked[0] if ranked else None
    by_price = max(
        (r for r in rows if r.get("available") and not r["stale"]), key=lambda r: r["price"], default=None
    )
    explanation: dict[str, Any] = {"best": best["market_key"] if best else None}
    if best and len(ranked) > 1:
        explanation["margin_over_next"] = round(best["net"] - ranked[1]["net"], 2)
        explanation["next"] = ranked[1]["market_key"]
    if best and by_price and by_price["market_key"] != best["market_key"]:
        explanation["highest_price_market"] = by_price["market_key"]
        explanation["highest_price_net_loss"] = (
            round(best["net"] - (by_price.get("net") or 0), 2) if by_price.get("net") is not None else None
        )
    return {
        "crop_id": req.crop_id,
        "quantity_qtl": req.quantity_qtl,
        "rows": rows,
        "ranking": [r["market_key"] for r in ranked],
        "explanation": explanation,
        "missing_transport": [r["market_key"] for r in rows if r.get("transport_basis") == "missing"],
        "assumptions": {
            "transport_rate_per_qtl_per_km": req.transport_rate_per_qtl_per_km,
            "other_expenses_per_qtl": req.other_expenses_per_qtl,
            "max_price_age_days": req.max_price_age_days,
        },
    }


def overview(
    db: Session, *, state_code: str | None = None, district: str | None = None, crop_id: str | None = None
) -> dict[str, Any]:
    total = rec_repo.count(db)
    if total == 0:
        return {"has_data": False, "records_total": 0}
    end = rec_repo.latest_date(db, state_code=state_code)
    if end is None:
        return {"has_data": True, "records_total": total, "area_has_data": False}
    df = rec_repo.frame(
        db, state_code=state_code, district=district, date_from=end - timedelta(days=120), date_to=end
    )
    if df.empty:
        return {"has_data": True, "records_total": total, "area_has_data": False}
    today_df = df[df["arrival_date"] == end]
    matched = df[df["crop_id"].notna()]
    if crop_id is None and not matched.empty:
        crop_id = (
            matched[matched["arrival_date"] > end - timedelta(days=14)]["crop_id"].value_counts().idxmax()
            if not matched[matched["arrival_date"] > end - timedelta(days=14)].empty
            else matched["crop_id"].value_counts().idxmax()
        )
    trend, arrivals, best = [], [], []
    if crop_id:
        c = df[df["crop_id"] == crop_id]
        daily = c.groupby("arrival_date").agg(
            median_price=("modal_price", "median"),
            markets=("market_key", "nunique"),
            arrival_qtl=("arrival_qtl", lambda s: s.sum(min_count=1)),
        )
        trend = [
            {"date": d.isoformat(), "median_price": _f(r.median_price), "markets": int(r.markets)}
            for d, r in daily.iterrows()
        ]
        arrivals = [
            {"date": d.isoformat(), "arrival_qtl": _f(r.arrival_qtl, 1), "markets": int(r.markets)}
            for d, r in daily.iterrows()
            if r.arrival_qtl == r.arrival_qtl and r.arrival_qtl is not None
        ]
        latest = c.sort_values("arrival_date").groupby("market_key").tail(1)
        latest = latest[latest["arrival_date"] >= end - timedelta(days=7)].sort_values(
            "modal_price", ascending=False
        )
        best = [_record_out(r) for _, r in latest.head(5).iterrows()]
    activity = [
        {
            "state_code": code,
            "state": regions.state_name(code, code or "—"),
            "markets": m,
            "commodities": n,
            "records": r,
        }
        for code, m, n, r in rec_repo.state_activity(db, rec_repo.latest_date(db))
    ]
    activity.sort(key=lambda a: -a["records"])
    return {
        "has_data": True,
        "area_has_data": True,
        "records_total": total,
        "crop_id": crop_id,
        "latest_date": end.isoformat(),
        "freshness": _summary(df)["freshness"],
        "data_kinds": sorted(df["data_kind"].unique().tolist()),
        "markets_reporting": int(today_df["market_key"].nunique()),
        "commodities_reporting": int(today_df["commodity"].nunique()),
        "records_on_latest_date": int(len(today_df)),
        "states_reporting": len({a["state_code"] for a in activity if a["state_code"]}),
        "states_total": len(regions.regions()),
        "price_trend": trend,
        "arrival_trend": arrivals,
        "best_prices": best,
        "regional_activity": activity,
    }


# ---------------------------------------------------------------------------------------------
# What-if simulation (SIMULATED output; never shown as a forecast or as reported data)
# ---------------------------------------------------------------------------------------------

MIN_ELASTICITY_POINTS = 30


def _estimate_flexibility(s: pd.DataFrame) -> dict[str, Any]:
    """Price flexibility from the mandi's own history: OLS slope of log(price) on log(arrivals).

    Flexibility f means "1% more arrivals goes with about f% lower price". Only accepted when there
    are enough days with both values and the relationship is inverse (negative slope)."""
    d = s[(s["arrival_qtl"] > 0) & (s["modal_price"] > 0)].dropna(subset=["arrival_qtl", "modal_price"])
    n = len(d)
    if n < MIN_ELASTICITY_POINTS:
        return {"usable": False, "reason": "too_few_arrival_days", "points": n}
    x = np.log(d["arrival_qtl"].to_numpy(dtype=float))
    y = np.log(d["modal_price"].to_numpy(dtype=float))
    if float(np.std(x)) == 0:
        return {"usable": False, "reason": "arrivals_constant", "points": n}
    slope, intercept = np.polyfit(x, y, 1)
    pred = slope * x + intercept
    ss_res = float(np.sum((y - pred) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2)) or 1.0
    r2 = max(0.0, 1 - ss_res / ss_tot)
    if slope >= 0:
        return {"usable": False, "reason": "no_inverse_relationship", "points": n, "r2": round(r2, 3)}
    return {"usable": True, "flexibility": round(float(min(-slope, 3.0)), 3), "points": n, "r2": round(r2, 3)}


def simulate(db: Session, req: SimulateRequest) -> dict[str, Any]:
    _require_crop(db, req.crop_id)
    df = rec_repo.frame(
        db,
        crop_id=req.crop_id,
        market_keys=[req.market_key],
        date_from=freshness.today_ist() - timedelta(days=730),
    )
    if df.empty:
        raise InsufficientDataError("No records for this crop in this market.", code="no_series")
    s, v = _series(df, req.variety)
    if s.empty:
        raise InsufficientDataError("This variety is not reported in this market.", code="no_series")
    mandi = rec_repo.mandi(db, req.market_key)
    last = s.index.max()
    price = float(s["modal_price"].iloc[-1])
    recent = s[s.index > last - pd.Timedelta(days=7)]["arrival_qtl"].dropna()
    base_arrivals = float(recent.mean()) if len(recent) else None

    est = _estimate_flexibility(s)
    flex = est["flexibility"] if est["usable"] else req.assumed_flexibility
    basis = "estimated_from_history" if est["usable"] else "assumed"
    factor = 1 + req.arrival_change_pct / 100
    sim_price = price * factor ** (-flex)

    def money(p: float) -> dict[str, float]:
        gross = p * req.quantity_qtl
        costs = (req.transport_cost_per_qtl + req.other_expenses_per_qtl) * req.quantity_qtl
        return {
            "price": round(p, 2),
            "gross": round(gross, 2),
            "costs": round(costs, 2),
            "net": round(gross - costs, 2),
        }

    base, scen = money(price), money(sim_price)
    curve = [
        {"arrival_change_pct": c, "price": round(price * (1 + c / 100) ** (-flex), 2)}
        for c in range(-50, 101, 10)
    ]
    return {
        "crop_id": req.crop_id,
        "market_key": req.market_key,
        "market": mandi.name if mandi else req.market_key,
        "district": mandi.district if mandi else "",
        "state": mandi.state if mandi else "",
        "variety": v,
        "data_kinds": sorted(df["data_kind"].unique().tolist()),
        "last_date": last.date().isoformat(),
        "base_arrivals_qtl": _f(base_arrivals, 1),
        "scenario_arrivals_qtl": _f(base_arrivals * factor, 1) if base_arrivals is not None else None,
        "arrival_change_pct": req.arrival_change_pct,
        "flexibility": flex,
        "flexibility_basis": basis,
        "estimate": est,
        "baseline": base,
        "scenario": scen,
        "price_change_pct": round((sim_price / price - 1) * 100, 2),
        "net_change": round(scen["net"] - base["net"], 2),
        "curve": curve,
        "kind": "simulated",
    }
