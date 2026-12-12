import pandas as pd
import pytest

from app.schemas.settings import Assumptions, DetectionRules
from app.services import engine
from app.services.supply_demand import MarketState, classify, market_state


def state(ratio, supply=100.0, demand=None, trend=0.0, commodity="tomato", market="hubballi"):
    demand = demand if demand is not None else supply / ratio
    return MarketState(commodity, market, "2025-01-01", 1000.0, supply, demand, "configured", ratio, trend, 7)


def types(res):
    return {(a["type"], a["severity"]) for a in res["alerts"]}


def test_surplus_and_shortage_thresholds():
    a = Assumptions()
    assert classify(state(1.0), a, None)["status"] == "balanced"
    assert ("excess_supply", "medium") in types(classify(state(1.3), a, None))
    assert ("excess_supply", "high") in types(classify(state(1.6), a, None))
    assert ("shortage", "medium") in types(classify(state(0.75), a, None))
    assert ("shortage", "high") in types(classify(state(0.5), a, None))


def test_price_crash_needs_surplus_and_a_fall():
    a = Assumptions()
    assert ("price_crash_risk", "high") in types(classify(state(1.3, trend=-12.0), a, None))
    assert ("price_crash_risk", "medium") in types(classify(state(1.3, trend=-3.0), a, None))
    assert not any(t == "price_crash_risk" for t, _ in types(classify(state(1.3, trend=5.0), a, 2.0)))
    assert not any(t == "price_crash_risk" for t, _ in types(classify(state(1.0, trend=-30.0), a, None)))


def test_wastage_uses_shelf_life_and_storage():
    a = Assumptions()
    a.markets["hubballi"].storage_capacity_qtl = 1000
    # excess 300/day × 7 days shelf life = 2100 > 1000 -> high
    assert ("wastage_risk", "high") in types(classify(state(1.5, supply=900, demand=600), a, None))
    a.markets["hubballi"].storage_capacity_qtl = 3000  # 2100 > 0.5×3000 but < 3000 -> medium
    assert ("wastage_risk", "medium") in types(classify(state(1.5, supply=900, demand=600), a, None))


def test_rules_are_configurable():
    a = Assumptions(detection=DetectionRules(surplus_ratio=1.4, high_surplus_ratio=2.0))
    assert classify(state(1.3), a, None)["status"] == "balanced"
    with pytest.raises(ValueError):
        DetectionRules(surplus_ratio=1.5, high_surplus_ratio=1.2)


def test_configured_demand_overrides_proxy():
    idx = pd.date_range("2025-01-01", periods=60)
    s = pd.DataFrame({"modal_price": 1000.0, "arrival_qtl": 100.0}, index=idx)
    a = Assumptions()
    assert market_state(s, "tomato", "hubballi", a).demand_source == "recent_median"
    a.demand_qtl_per_day["tomato:hubballi"] = 50
    st = market_state(s, "tomato", "hubballi", a)
    assert st.demand_source == "configured" and st.ratio == pytest.approx(2.0)


def test_net_revenue_formula_and_not_just_highest_price():
    rows = [
        {
            "market": "far",
            "expected_price": {"price": 2000.0, "lower": None, "upper": None},
            "transport_cost_per_qtl": 600.0,
        },
        {
            "market": "near",
            "expected_price": {"price": 1600.0, "lower": None, "upper": None},
            "transport_cost_per_qtl": 50.0,
        },
    ]
    res = engine.rank_markets(rows, 10)
    near = next(r for r in res["markets"] if r["market"] == "near")
    assert near["gross_revenue"] == 16000 and near["transport_total"] == 500 and near["net_revenue"] == 15500
    assert res["explanation"]["recommended"] == "near"
    assert res["explanation"]["highest_price_market"] == "far"
    assert res["explanation"]["highest_price_is_recommended"] is False
    assert res["explanation"]["net_advantage"] == 15500 - (20000 - 6000)


def test_transport_cost_uses_assumptions():
    a = Assumptions()
    same = engine.transport_cost_per_qtl("hubballi", "hubballi", a)
    assert same == {"road_km": 0.0, "cost_per_qtl": a.transport.handling_per_qtl}
    far = engine.transport_cost_per_qtl("hubballi", "bengaluru", a)
    assert far["cost_per_qtl"] == pytest.approx(
        a.transport.handling_per_qtl + a.transport.rate_per_qtl_per_km * far["road_km"], abs=0.05
    )
    double = engine.transport_cost_per_qtl("hubballi", "bengaluru", a, rate_multiplier=2)
    assert double["cost_per_qtl"] > far["cost_per_qtl"]


def test_every_alert_reports_the_threshold_that_fired():
    a = Assumptions()
    for res, expected in (
        (classify(state(1.3), a, None), {"excess_supply": a.detection.surplus_ratio}),
        (classify(state(1.6), a, None), {"excess_supply": a.detection.high_surplus_ratio}),
        (classify(state(0.5), a, None), {"shortage": a.detection.severe_shortage_ratio}),
        (classify(state(1.3, trend=-12.0), a, None), {"price_crash_risk": a.detection.crash_drop_pct}),
    ):
        got = {al["type"]: al["threshold"] for al in res["alerts"]}
        for k, v in expected.items():
            assert got[k] == v
