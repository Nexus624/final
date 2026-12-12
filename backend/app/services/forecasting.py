"""Crop price forecasting with honest, held-out evaluation.

Method
1. Daily series: observed modal prices; short gaps (≤7 days, e.g. market holidays) are filled by
   time interpolation *for modelling only* and counted in the response.
2. Candidate models: naive (last price, the baseline), weekly seasonal naive, 7-day moving average,
   ARIMA(1,1,1) on log price, and a Random Forest on lagged log-price changes + arrival pressure.
3. Rolling-origin backtest: the model is trained only on data before each cut-off and forecasts the
   next H days, which it has never seen. Repeated for several cut-offs; MAE / RMSE / MAPE are averaged
   over all held-out points.
4. The model with the lowest held-out MAE is used. If nothing beats the naive baseline we say so and
   use the naive forecast.
5. An approximate 80 % range comes from the chosen model's held-out errors (log-scale quantiles,
   widened with the forecast step).
"""

import logging
import os
import warnings
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from threading import Lock
from typing import Any

import numpy as np
import pandas as pd

from app.core.config import Settings
from app.core.errors import InsufficientDataError

logger = logging.getLogger(__name__)

MODEL_IDS = ("naive", "seasonal_naive", "moving_average", "arima", "random_forest")
# Models that need an optional compiled library. If the library cannot be loaded (not installed,
# or blocked by Windows Smart App Control) the model is skipped and reported as unavailable.
_MODEL_LIBRARY = {"arima": "statsmodels.tsa.arima.model", "random_forest": "sklearn.ensemble"}
_library_ok: dict[str, bool] = {}


def model_available(name: str) -> bool:
    lib = _MODEL_LIBRARY.get(name)
    if lib is None:
        return True
    if lib not in _library_ok:
        try:
            __import__(lib)
            _library_ok[lib] = True
        except Exception as exc:  # ImportError, or OSError from a blocked DLL
            logger.warning("model %s disabled: cannot load %s (%s)", name, lib, exc)
            _library_ok[lib] = False
    return _library_ok[lib]


BASELINE = "naive"
INTERVAL_LEVEL = 0.8
MAX_GAP_FILL_DAYS = 7
MAX_TRAIN_DAYS = 730

_cache: dict[tuple, dict[str, Any]] = {}
_lock = Lock()


def clear_cache() -> None:
    with _lock:
        _cache.clear()


@dataclass
class Prepared:
    price: pd.Series  # daily, log-free ₹/qtl, gaps ≤7 days filled
    arrival: pd.Series  # daily quintals (filled forward/back for features only)
    observed_mask: pd.Series  # True where the price was in the data (not filled)
    filled_days: int
    largest_gap_days: int


def prepare(series_df: pd.DataFrame) -> Prepared:
    s = series_df["modal_price"].astype(float)
    full = pd.date_range(s.index.min(), s.index.max(), freq="D")
    price = s.reindex(full)
    observed = price.notna()
    gaps = (~observed).astype(int).groupby(observed.cumsum()).sum()
    largest_gap = int(gaps.max()) if len(gaps) else 0
    price = price.interpolate(method="time", limit=MAX_GAP_FILL_DAYS, limit_area="inside")
    # Longer gaps: keep only the most recent contiguous stretch so models never learn across holes.
    if price.isna().any():
        last_nan = price[price.isna()].index.max()
        price = price.loc[last_nan + pd.Timedelta(days=1) :]
        observed = observed.loc[price.index]
    arrival = series_df["arrival_qtl"].astype(float).reindex(full).loc[price.index]
    arrival = arrival.interpolate(limit_direction="both") if arrival.notna().any() else arrival
    price = price.iloc[-MAX_TRAIN_DAYS:]
    return Prepared(
        price=price,
        arrival=arrival.loc[price.index],
        observed_mask=observed.loc[price.index],
        filled_days=int((~observed.loc[price.index]).sum()),
        largest_gap_days=largest_gap,
    )


# ---------------------------------------------------------------------------------------------
# Models: each takes the training price/arrival series and returns `h` forecasts.
# ---------------------------------------------------------------------------------------------


def _naive(p: pd.Series, a: pd.Series, h: int) -> np.ndarray:
    return np.repeat(p.iloc[-1], h)


def _seasonal_naive(p: pd.Series, a: pd.Series, h: int) -> np.ndarray:
    last_week = p.iloc[-7:].to_numpy()
    return np.array([last_week[i % 7] for i in range(h)])


def _moving_average(p: pd.Series, a: pd.Series, h: int) -> np.ndarray:
    return np.repeat(p.iloc[-7:].mean(), h)


def _arima(p: pd.Series, a: pd.Series, h: int) -> np.ndarray:
    from statsmodels.tsa.arima.model import ARIMA

    y = np.log(p.to_numpy())
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = ARIMA(y, order=(1, 1, 1)).fit()
        return np.exp(res.forecast(h))


_LAGS = (2, 3, 7, 14)


def _calendar(dates: pd.DatetimeIndex) -> np.ndarray:
    dow = dates.day_of_week.to_numpy()
    doy = dates.day_of_year.to_numpy()
    return np.column_stack(
        [
            np.sin(2 * np.pi * dow / 7),
            np.cos(2 * np.pi * dow / 7),
            np.sin(2 * np.pi * doy / 365.25),
            np.cos(2 * np.pi * doy / 365.25),
        ]
    )


def _rf_features(logp: np.ndarray, log_arr_pressure: np.ndarray, cal: np.ndarray, t: int) -> list[float]:
    """Features to predict log p[t] - log p[t-1], using only information up to t-1 (+ the calendar)."""
    prev = logp[t - 1]
    window = logp[t - 7 : t]
    diffs = np.diff(logp[t - 8 : t])
    return [
        *(prev - logp[t - k] for k in _LAGS),
        prev - window.mean(),
        diffs.std(),
        *cal[t],
        log_arr_pressure[t - 1],
    ]


def _arrival_pressure(a: pd.Series) -> np.ndarray:
    """log(7-day mean arrivals / 56-day mean arrivals): >0 means more supply than usual."""
    if a.isna().all():
        return np.zeros(len(a))
    ma7 = a.rolling(7, min_periods=3).mean()
    ma56 = a.rolling(56, min_periods=14).mean()
    out = np.log((ma7 / ma56).clip(lower=0.05)).fillna(0.0)
    return out.to_numpy()


# Trees are built on threads (same results as one thread: each tree has its own fixed seed).
_RF_JOBS = max(1, min(4, os.cpu_count() or 1))


def _random_forest(p: pd.Series, a: pd.Series, h: int) -> np.ndarray:
    from sklearn.ensemble import RandomForestRegressor

    logp = np.log(p.to_numpy())
    pressure = _arrival_pressure(a)
    dates = p.index
    start = max(_LAGS) + 1
    future_dates = pd.date_range(dates[-1] + pd.Timedelta(days=1), periods=h, freq="D")
    cal = _calendar(dates.append(future_dates))
    X = [_rf_features(logp, pressure, cal, t) for t in range(start, len(logp))]
    y = [logp[t] - logp[t - 1] for t in range(start, len(logp))]
    model = RandomForestRegressor(
        n_estimators=60, min_samples_leaf=5, max_features=0.6, random_state=0, n_jobs=_RF_JOBS
    )
    model.fit(np.array(X), np.array(y))
    trees = model.estimators_
    # Recursive forecast. Future arrivals are unknown: arrival pressure is held at its last value.
    lp = list(logp)
    pr = list(pressure) + [pressure[-1]] * h
    out = []
    for i in range(h):
        t = len(logp) + i
        feats = _rf_features(np.array(lp), np.array(pr), cal, t)
        # Same as model.predict (mean of the trees), without its per-call validation and thread start-up,
        # which dominated the run time for one-row predictions.
        x = np.asarray([feats], dtype=np.float32)
        step = float(np.mean([tree.predict(x, check_input=False)[0] for tree in trees]))
        lp.append(lp[-1] + step)
        out.append(np.exp(lp[-1]))
    return np.array(out)


MODELS: dict[str, Callable[[pd.Series, pd.Series, int], np.ndarray]] = {
    "naive": _naive,
    "seasonal_naive": _seasonal_naive,
    "moving_average": _moving_average,
    "arima": _arima,
    "random_forest": _random_forest,
}


def _metrics(actual: np.ndarray, pred: np.ndarray) -> dict[str, float]:
    err = pred - actual
    return {
        "mae": float(np.mean(np.abs(err))),
        "rmse": float(np.sqrt(np.mean(err**2))),
        "mape": float(np.mean(np.abs(err) / actual) * 100),
    }


def backtest(prep: Prepared, horizon: int, windows: int, min_train: int) -> dict[str, Any]:
    n = len(prep.price)
    usable = min(windows, (n - min_train) // horizon)
    if usable < 1:
        raise InsufficientDataError(
            "Not enough history to evaluate a forecast.",
            code="insufficient_history",
            details={"days_available": n, "days_needed": min_train + horizon},
        )
    preds: dict[str, list[np.ndarray]] = {m: [] for m in MODELS if model_available(m)}
    actuals: list[np.ndarray] = []
    steps: list[np.ndarray] = []
    cutoffs: list[pd.Timestamp] = []
    for k in range(usable, 0, -1):
        cut = n - k * horizon
        train_p, train_a = prep.price.iloc[:cut], prep.arrival.iloc[:cut]
        actual = prep.price.iloc[cut : cut + horizon].to_numpy()
        actuals.append(actual)
        steps.append(np.arange(1, horizon + 1))
        cutoffs.append(prep.price.index[cut])
        for name in preds:
            fn = MODELS[name]
            try:
                preds[name].append(np.asarray(fn(train_p, train_a, horizon), dtype=float))
            except Exception as exc:  # a model failing must not break the others
                logger.warning("model %s failed in backtest: %s", name, exc)
                preds[name].append(np.full(horizon, np.nan))
    actual_all = np.concatenate(actuals)
    results: dict[str, Any] = {m: None for m in MODELS}
    for name, chunks in preds.items():
        p = np.concatenate(chunks)
        if np.isnan(p).any():
            results[name] = None
            continue
        results[name] = {**_metrics(actual_all, p), "pred": p}
    return {
        "results": results,
        "actual": actual_all,
        "steps": np.concatenate(steps),
        "windows": usable,
        "test_start": cutoffs[0].date(),
        "test_end": prep.price.index[-1].date(),
    }


def forecast(
    series_df: pd.DataFrame, horizon: int, settings: Settings, *, cache_key: tuple | None = None
) -> dict[str, Any]:
    if cache_key is not None:
        with _lock:
            if (cache_key, horizon) in _cache:
                return _cache[(cache_key, horizon)]
    prep = prepare(series_df)
    min_train = settings.min_history_days
    if len(prep.price) < min_train + horizon:
        raise InsufficientDataError(
            "Not enough continuous daily history to forecast this crop and market.",
            code="insufficient_history",
            details={"days_available": len(prep.price), "days_needed": min_train + horizon},
        )
    bt = backtest(prep, horizon, settings.backtest_windows, min_train)
    base = bt["results"][BASELINE]
    models = []
    for name in MODEL_IDS:
        r = bt["results"].get(name)
        if r is None:
            models.append({"id": name, "available": False})
            continue
        models.append(
            {
                "id": name,
                "available": True,
                "mae": round(r["mae"], 2),
                "rmse": round(r["rmse"], 2),
                "mape": round(r["mape"], 2),
                "is_baseline": name == BASELINE,
                "beats_baseline": name != BASELINE and r["mae"] < base["mae"],
                "mae_improvement_pct": round((base["mae"] - r["mae"]) / base["mae"] * 100, 1)
                if base["mae"]
                else 0.0,
            }
        )
    candidates = [m for m in models if m.get("available")]
    best = min(candidates, key=lambda m: m["mae"])
    selected = best["id"]

    # Final forecast: refit the chosen model on all data.
    point = np.asarray(MODELS[selected](prep.price, prep.arrival, horizon), dtype=float)
    # Interval from held-out log errors of the chosen model, scaled by sqrt(step).
    pred_bt = bt["results"][selected]["pred"]
    log_err = np.log(bt["actual"] / pred_bt)
    scale = np.sqrt(bt["steps"] / bt["steps"].mean())
    norm_err = log_err / scale
    lo_q, hi_q = np.quantile(norm_err, [(1 - INTERVAL_LEVEL) / 2, 1 - (1 - INTERVAL_LEVEL) / 2])
    last_date = prep.price.index[-1].date()
    step_scale = np.sqrt(np.arange(1, horizon + 1) / bt["steps"].mean())
    fc = [
        {
            "date": (last_date + timedelta(days=i + 1)).isoformat(),
            "price": round(float(point[i]), 2),
            "lower": round(float(point[i] * np.exp(lo_q * step_scale[i])), 2),
            "upper": round(float(point[i] * np.exp(hi_q * step_scale[i])), 2),
        }
        for i in range(horizon)
    ]

    history_days = 120
    hist = prep.price.iloc[-history_days:]
    raw_imputed = series_df["price_imputed"].reindex(hist.index).fillna(False).astype(bool)
    arrivals_obs = series_df["arrival_qtl"].reindex(hist.index)
    history = [
        {
            "date": d.date().isoformat(),
            "price": round(float(v), 2),
            "observed": bool(prep.observed_mask.loc[d]) and not bool(raw_imputed.loc[d]),
            "arrival_qtl": None if pd.isna(arrivals_obs.loc[d]) else round(float(arrivals_obs.loc[d]), 1),
        }
        for d, v in hist.items()
    ]

    limitations = ["not_guaranteed", "arrivals_held_constant" if selected == "random_forest" else None]
    if selected == BASELINE:
        limitations.append("baseline_selected")
    if prep.filled_days:
        limitations.append("gaps_filled")
    if len(prep.price) < 180:
        limitations.append("short_history")
    if (date.today() - last_date).days > 14:
        limitations.append("stale_data")
    if bt["windows"] < settings.backtest_windows:
        limitations.append("few_test_windows")
    if not all(model_available(m) for m in MODEL_IDS):
        limitations.append("models_unavailable")

    result = {
        "horizon": horizon,
        "last_observed_date": last_date.isoformat(),
        "last_price": round(float(prep.price.iloc[-1]), 2),
        "history": history,
        "forecast": fc,
        "selected_model": selected,
        "baseline_model": BASELINE,
        "models": models,
        "evaluation": {
            "method": "rolling_origin",
            "windows": bt["windows"],
            "horizon": horizon,
            "test_points": int(len(bt["actual"])),
            "test_start": bt["test_start"].isoformat(),
            "test_end": bt["test_end"].isoformat(),
        },
        "interval_level": INTERVAL_LEVEL,
        "data_quality": {
            "days_used": int(len(prep.price)),
            "filled_days": prep.filled_days,
            "largest_gap_days": prep.largest_gap_days,
        },
        "limitations": [x for x in limitations if x],
    }
    if cache_key is not None:
        with _lock:
            _cache[(cache_key, horizon)] = result
    return result
