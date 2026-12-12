"""Supply-demand imbalance detection with transparent, configurable rules.

For each crop × market (from the active dataset):
  supply  = mean daily arrivals over the last `recent_window_days` observed days
  demand  = the user's configured demand (quintals/day) if set, otherwise a PROXY of "normal" arrivals:
            the median daily arrivals in the same ±3-week season one year earlier (so a normal harvest
            peak is not mistaken for a glut); if the data has no previous year, the median over the
            preceding `baseline_window_days`
  ratio   = supply / demand
  price trend = mean price of the recent window vs the window before it (%)
  expected change = 7-day forecast vs last price (%), when a forecast is available

Rules (thresholds in Settings → Detection rules):
  excess_supply   ratio ≥ surplus_ratio (high if ≥ high_surplus_ratio)
  shortage        ratio ≤ shortage_ratio (high if ≤ severe_shortage_ratio)
  price_crash     excess supply AND (price trend or expected change ≤ −crash_drop_pct) → high;
                  excess supply AND any fall → medium
  wastage         excess quintals/day × crop shelf-life days > storage capacity → high;
                  > wastage_storage_share × capacity → medium
"""

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from app.schemas.settings import Assumptions


@dataclass
class MarketState:
    commodity: str
    market: str
    last_date: str
    last_price: float
    supply_qtl_per_day: float | None
    demand_qtl_per_day: float | None
    demand_source: str  # 'configured' | 'same_season_last_year' | 'recent_median' | 'unavailable'
    ratio: float | None
    price_trend_pct: float | None
    recent_days: int

    def as_dict(self) -> dict[str, Any]:
        return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in self.__dict__.items()}


def market_state(series_df: pd.DataFrame, commodity: str, market: str, a: Assumptions) -> MarketState:
    rules = a.detection
    s = series_df.sort_index()
    recent = s.iloc[-rules.recent_window_days :]
    before = s.iloc[-2 * rules.recent_window_days : -rules.recent_window_days]
    baseline = s.iloc[-(rules.recent_window_days + rules.baseline_window_days) : -rules.recent_window_days]

    supply = recent["arrival_qtl"].mean() if recent["arrival_qtl"].notna().any() else None
    configured = a.demand_qtl_per_day.get(f"{commodity}:{market}")
    last = s.index[-1]
    last_year = s.loc[last - pd.Timedelta(days=365 + 21) : last - pd.Timedelta(days=365 - 21)]
    if configured:
        demand, source = float(configured), "configured"
    elif last_year["arrival_qtl"].notna().sum() >= 14:
        demand, source = float(last_year["arrival_qtl"].median()), "same_season_last_year"
    elif baseline["arrival_qtl"].notna().sum() >= 14:
        demand, source = float(baseline["arrival_qtl"].median()), "recent_median"
    else:
        demand, source = None, "unavailable"
    ratio = float(supply / demand) if supply is not None and demand else None
    trend = None
    if len(before) >= 3 and before["modal_price"].mean() > 0:
        trend = float((recent["modal_price"].mean() / before["modal_price"].mean() - 1) * 100)
    return MarketState(
        commodity=commodity,
        market=market,
        last_date=s.index[-1].date().isoformat(),
        last_price=float(s["modal_price"].iloc[-1]),
        supply_qtl_per_day=None if supply is None or np.isnan(supply) else float(supply),
        demand_qtl_per_day=demand,
        demand_source=source,
        ratio=ratio,
        price_trend_pct=trend,
        recent_days=int(len(recent)),
    )


def classify(state: MarketState, a: Assumptions, expected_change_pct: float | None) -> dict[str, Any]:
    """Apply the rules to one market state. Returns status + alerts with the rule that fired."""
    r = a.detection
    alerts: list[dict[str, Any]] = []
    status = "unknown" if state.ratio is None else "balanced"
    base = {"commodity": state.commodity, "market": state.market}
    ratio = state.ratio

    if ratio is not None and ratio >= r.surplus_ratio:
        status = "surplus"
        sev = "high" if ratio >= r.high_surplus_ratio else "medium"
        alerts.append(
            {
                **base,
                "type": "excess_supply",
                "severity": sev,
                "rule": f"supply/demand ≥ {r.high_surplus_ratio if sev == 'high' else r.surplus_ratio}",
                "threshold": r.high_surplus_ratio if sev == "high" else r.surplus_ratio,
                "values": {
                    "ratio": round(ratio, 2),
                    "supply": round(state.supply_qtl_per_day or 0, 1),
                    "demand": round(state.demand_qtl_per_day or 0, 1),
                },
            }
        )
        falls = [v for v in (state.price_trend_pct, expected_change_pct) if v is not None]
        worst = min(falls) if falls else None
        if worst is not None and worst < 0:
            sev = "high" if worst <= -r.crash_drop_pct else "medium"
            alerts.append(
                {
                    **base,
                    "type": "price_crash_risk",
                    "severity": sev,
                    "threshold": r.crash_drop_pct,
                    "rule": f"surplus and price fall ≤ −{r.crash_drop_pct:g}%"
                    if sev == "high"
                    else "surplus and falling price",
                    "values": {"ratio": round(ratio, 2), "price_change_pct": round(worst, 1)},
                }
            )
        excess = (state.supply_qtl_per_day or 0) - (state.demand_qtl_per_day or 0)
        shelf = a.crops[state.commodity].shelf_life_days
        capacity = a.markets[state.market].storage_capacity_qtl
        backlog = excess * shelf
        if excess > 0 and backlog > r.wastage_storage_share * capacity:
            sev = "high" if backlog > capacity else "medium"
            alerts.append(
                {
                    **base,
                    "type": "wastage_risk",
                    "severity": sev,
                    "rule": f"excess × shelf-life > {'100' if sev == 'high' else round(r.wastage_storage_share * 100)}% of storage",
                    "threshold": 100 if sev == "high" else round(r.wastage_storage_share * 100),
                    "values": {
                        "excess_per_day": round(excess, 1),
                        "shelf_life_days": shelf,
                        "backlog_qtl": round(backlog, 0),
                        "storage_capacity_qtl": capacity,
                    },
                }
            )
    elif ratio is not None and ratio <= r.shortage_ratio:
        status = "shortage"
        sev = "high" if ratio <= r.severe_shortage_ratio else "medium"
        alerts.append(
            {
                **base,
                "type": "shortage",
                "severity": sev,
                "rule": f"supply/demand ≤ {r.severe_shortage_ratio if sev == 'high' else r.shortage_ratio}",
                "threshold": r.severe_shortage_ratio if sev == "high" else r.shortage_ratio,
                "values": {
                    "ratio": round(ratio, 2),
                    "supply": round(state.supply_qtl_per_day or 0, 1),
                    "demand": round(state.demand_qtl_per_day or 0, 1),
                    "price_change_pct": None
                    if expected_change_pct is None
                    else round(expected_change_pct, 1),
                },
            }
        )
    return {"status": status, "alerts": alerts}


SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}
