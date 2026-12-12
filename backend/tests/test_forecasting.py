import numpy as np
import pandas as pd
import pytest

from app.core.config import Settings
from app.core.errors import InsufficientDataError
from app.services import forecasting
from app.services.datasets import generate_synthetic


def _series(days=300, crop="onion", market="hubballi"):
    df = generate_synthetic(days=days)
    s = df[(df.commodity == crop) & (df.market == market)].copy()
    s["date"] = pd.to_datetime(s["date"])
    return s.set_index("date")


@pytest.fixture
def settings():
    return Settings(_env_file=None, backtest_windows=3)


def test_metrics_are_computed_correctly():
    m = forecasting._metrics(np.array([100.0, 200.0]), np.array([110.0, 170.0]))
    assert m["mae"] == pytest.approx(20.0)
    assert m["rmse"] == pytest.approx(np.sqrt((100 + 900) / 2))
    assert m["mape"] == pytest.approx((10 + 15) / 2)


def test_naive_baseline_repeats_last_price():
    p = pd.Series([1.0, 2.0, 3.0] * 10, index=pd.date_range("2025-01-01", periods=30))
    assert list(forecasting._naive(p, p, 3)) == [3.0, 3.0, 3.0]


def test_backtest_never_trains_on_held_out_dates(monkeypatch):
    s = _series(200)
    prep = forecasting.prepare(s)
    seen = []
    orig = dict(forecasting.MODELS)

    def spy(p, a, h):
        seen.append(p.index[-1])
        return orig["naive"](p, a, h)

    monkeypatch.setattr(forecasting, "MODELS", {**orig, "naive": spy})
    bt = forecasting.backtest(prep, 7, 3, 45)
    cut_dates = [prep.price.index[len(prep.price) - k * 7] for k in (3, 2, 1)]
    # Each training set ends the day before its held-out window starts.
    assert seen == [d - pd.Timedelta(days=1) for d in cut_dates]
    assert bt["windows"] == 3 and len(bt["actual"]) == 21


def test_forecast_output_compares_models_against_naive(settings):
    r = forecasting.forecast(_series(300), 7, settings)
    assert len(r["forecast"]) == 7
    ids = {m["id"] for m in r["models"]}
    assert ids == set(forecasting.MODEL_IDS)
    naive = next(m for m in r["models"] if m["id"] == "naive")
    assert naive["is_baseline"] and naive["mae_improvement_pct"] == 0
    sel = next(m for m in r["models"] if m["id"] == r["selected_model"])
    assert sel["mae"] == min(m["mae"] for m in r["models"] if m["available"])
    for p in r["forecast"]:
        assert p["lower"] <= p["price"] <= p["upper"]
    assert "not_guaranteed" in r["limitations"]
    assert r["evaluation"]["test_points"] == 21
    # Forecast dates start the day after the last observation.
    assert r["forecast"][0]["date"] > r["last_observed_date"]


def test_insufficient_history_is_reported(settings):
    with pytest.raises(InsufficientDataError):
        forecasting.forecast(_series(300).iloc[-40:], 7, settings)


def test_short_gaps_filled_for_modelling_and_counted(settings):
    s = _series(200).drop(index=_series(200).index[[100, 101, 150]])
    prep = forecasting.prepare(s)
    assert prep.filled_days == 3 and prep.price.isna().sum() == 0


def test_works_when_optional_model_libraries_cannot_load(settings, monkeypatch):
    """Windows Smart App Control may block scikit-learn / statsmodels DLLs: skip those models."""
    forecasting.clear_cache()
    monkeypatch.setattr(
        forecasting, "_library_ok", {"sklearn.ensemble": False, "statsmodels.tsa.arima.model": False}
    )
    r = forecasting.forecast(_series(300), 7, settings)
    avail = {m["id"]: m["available"] for m in r["models"]}
    assert avail["random_forest"] is False and avail["arima"] is False
    assert avail["naive"] and avail["moving_average"]
    assert r["selected_model"] in {"naive", "seasonal_naive", "moving_average"}
    assert "models_unavailable" in r["limitations"]
    assert len(r["forecast"]) == 7
