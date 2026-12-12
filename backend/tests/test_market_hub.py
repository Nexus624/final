"""Pan-India market hub: crop master, sources, sync, freshness, signals, comparison, search."""

from datetime import UTC, date, datetime, timedelta

import httpx
import numpy as np
import pandas as pd
import pytest
from pydantic import SecretStr

from app.core.ratelimit import RateLimitedError, RateLimiter, sync_limiter
from app.db.session import get_engine
from app.schemas.market import SignalRules
from app.services.market import crop_master, freshness, hub, regions, sync
from app.services.market.sources import normalise
from app.services.market.sources.ogd import OgdClient

API = "/api/v1"


@pytest.fixture
def db(settings):
    from sqlalchemy.orm import sessionmaker

    crop_master.invalidate()
    with sessionmaker(bind=get_engine(settings), expire_on_commit=False)() as s:
        crop_master.ensure_seeded(s)
        yield s


# ---- Crop master & regions --------------------------------------------------------------------


def test_catalogue_covers_required_categories_and_crops(db):
    crops = crop_master.all_crops(db)
    ids = {c["id"] for c in crops}
    assert len(crops) >= 85
    for required in (
        "paddy",
        "wheat",
        "ragi",
        "tur",
        "chana",
        "groundnut",
        "mustard",
        "tomato",
        "onion",
        "drumstick",
        "mango",
        "litchi",
        "turmeric",
        "cardamom",
        "cotton",
        "arecanut",
        "rubber",
    ):
        assert required in ids
    assert {c["category"] for c in crops} == {
        "cereals",
        "pulses",
        "oilseeds",
        "vegetables",
        "fruits",
        "spices",
        "commercial",
    }
    assert all(c["names"].get("en") for c in crops)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Tomato", "tomato"),
        ("Arhar (Tur/Red Gram)(Whole)", "tur"),
        ("Green Gram (Moong)(Whole)", "moong"),
        ("Bengal Gram(Gram)(Whole)", "chana"),
        ("Paddy(Dhan)(Common)", "paddy"),
        ("Bhindi(Ladies Finger)", "okra"),
        ("ಈರುಳ್ಳಿ", "onion"),
        ("प्याज़", "onion"),
        ("వేరుశనగ", "groundnut"),
        ("Copra", None),
        ("Some Unknown Flower", None),
    ],
)
def test_commodity_matching(db, raw, expected):
    assert crop_master.match(db, raw) == expected


def test_search_in_regional_languages(db):
    assert crop_master.search(db, "ಟೊಮ")[0]["id"] == "tomato"
    assert crop_master.search(db, "तूर")[0]["id"] == "tur"
    assert crop_master.search(db, "கத்தரி")[0]["id"] == "brinjal"


def test_all_states_and_union_territories():
    rs = regions.regions()
    assert sum(r["type"] == "state" for r in rs) == 28
    assert sum(r["type"] == "ut" for r in rs) == 8
    assert regions.state_code("Orissa") == "OD"
    assert regions.state_code("NCT of Delhi") == "DL"
    assert regions.state_code("Chattisgarh") == "CG"


# ---- Normalisation ------------------------------------------------------------------------------


def test_normalise_ogd_row(db):
    raw = {
        "state": "Karnataka",
        "district": "Dharwad",
        "market": "Hubli (Amaragol)",
        "commodity": "Onion",
        "variety": "Local",
        "grade": "FAQ",
        "arrival_date": "10/12/2026",
        "min_price": "1200",
        "max_price": "2400",
        "modal_price": "1900",
    }
    r, why = normalise.to_record(db, raw, source="ogd_current")
    assert why is None
    assert r["crop_id"] == "onion" and r["state_code"] == "KA" and r["arrival_date"] == date(2026, 12, 10)
    assert r["modal_price"] == 1900 and r["arrival_qtl"] is None  # OGD has no arrivals: never invented


def test_normalise_converts_tonnes_and_rejects_unknown_units(db):
    base = {
        "State": "Maharashtra",
        "District": "Nashik",
        "Market": "Lasalgaon",
        "Commodity": "Onion",
        "Arrival_Date": "2026-12-01",
        "Modal_Price": "2000",
    }
    r, _ = normalise.to_record(db, {**base, "Arrivals (Tonnes)": "12.5"}, source="csv_upload")
    assert r["arrival_qtl"] == 125.0 and r["arrival_unit_reported"] == "tonnes"
    r, _ = normalise.to_record(db, {**base, "Arrivals": "40"}, source="csv_upload")
    assert r["arrival_qtl"] is None and r["arrival_unit_reported"] == "unknown"
    r, _ = normalise.to_record(db, base, source="csv_upload", price_unit="kg")
    assert r["modal_price"] == 200000.0
    assert normalise.to_record(db, {**base, "Modal_Price": "abc"}, source="x")[1] == "bad_modal_price"
    assert (
        normalise.to_record(db, {**base, "Min_Price": "3000", "Max_Price": "1000"}, source="x")[1]
        == "min_above_max"
    )
    future = (date.today() + timedelta(days=5)).isoformat()
    assert normalise.to_record(db, {**base, "Arrival_Date": future}, source="x")[1] == "future_date"


# ---- data.gov.in client + sync (mock transport in the documented response shape) -------------


def _ogd_transport(pages: list[list[dict]], total: int, calls: list, fail_first: int = 0):
    state = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        state["n"] += 1
        if state["n"] <= fail_first:
            return httpx.Response(503, text="busy")
        offset = int(request.url.params["offset"])
        idx = offset // 2
        recs = pages[idx] if idx < len(pages) else []
        return httpx.Response(
            200,
            json={
                "title": "Current Daily Price",
                "updated_date": "2026-12-11T10:00:00Z",
                "total": total,
                "count": len(recs),
                "records": recs,
            },
        )

    return httpx.MockTransport(handler)


def _rows(day: str, price: str = "2000"):
    return [
        {
            "state": "Karnataka",
            "district": "Kolar",
            "market": "Kolar",
            "commodity": "Tomato",
            "variety": "Hybrid",
            "grade": "FAQ",
            "arrival_date": day,
            "min_price": "1500",
            "max_price": "2500",
            "modal_price": price,
        },
        {
            "state": "Orissa",
            "district": "Cuttack",
            "market": "Cuttack",
            "commodity": "Brinjal",
            "variety": "Other",
            "grade": "FAQ",
            "arrival_date": day,
            "min_price": "1000",
            "max_price": "1600",
            "modal_price": "1300",
        },
    ]


def test_sync_paginates_dedupes_and_logs(db, settings):
    s = settings.model_copy(
        update={"ogd_page_size": 2, "ogd_request_interval_seconds": 0, "data_gov_in_api_key": SecretStr("k")}
    )
    calls: list = []
    pages = [_rows("10/12/2026"), _rows("11/12/2026")]
    client = OgdClient(s, transport=_ogd_transport(pages, 4, calls))
    run = sync.sync_ogd(db, s, client=client)
    assert run["status"] == "success" and run["inserted"] == 4 and run["requests_made"] == 2
    assert calls[0].url.params["api-key"] == "k" and calls[0].url.params["format"] == "json"
    # Too soon: cached data is used, no request made.
    with pytest.raises(sync.SyncTooSoonError):
        sync.sync_ogd(db, s, client=OgdClient(s, transport=_ogd_transport(pages, 4, calls)))
    # Forced re-run: same rows -> duplicates, not new rows; a changed price -> updated.
    pages2 = [_rows("10/12/2026", price="2100"), _rows("11/12/2026")]
    run2 = sync.sync_ogd(db, s, force=True, client=OgdClient(s, transport=_ogd_transport(pages2, 4, [])))
    assert run2["inserted"] == 0 and run2["updated"] == 1 and run2["duplicates"] == 3
    mandis = {m.key for m in hub.rec_repo.mandis(db)}
    assert "od|cuttack|cuttack" in mandis  # Orissa normalised to Odisha's code


def test_sync_retries_temporary_failures(db, settings):
    s = settings.model_copy(
        update={
            "ogd_page_size": 2,
            "ogd_request_interval_seconds": 0,
            "data_gov_in_api_key": SecretStr("k"),
            "ogd_max_retries": 2,
        }
    )
    calls: list = []
    import app.services.market.sources.ogd as ogd

    orig = ogd.time.sleep
    ogd.time.sleep = lambda _s: None
    try:
        run = sync.sync_ogd(
            db,
            s,
            client=OgdClient(s, transport=_ogd_transport([_rows("10/12/2026")], 2, calls, fail_first=2)),
        )
    finally:
        ogd.time.sleep = orig
    assert run["status"] == "success" and len(calls) == 3


def test_sync_failure_is_recorded_and_keeps_cached_data(client, settings):
    s = settings.model_copy(
        update={"data_gov_in_api_key": SecretStr("bad"), "ogd_request_interval_seconds": 0}
    )
    from sqlalchemy.orm import sessionmaker

    with sessionmaker(bind=get_engine(settings))() as db:
        transport = httpx.MockTransport(lambda r: httpx.Response(403, json={"message": "Invalid key"}))
        run = sync.sync_ogd(db, s, client=OgdClient(s, transport=transport))
    assert run["status"] == "failed" and "rejected the API key" in run["error"]
    body = client.get(f"{API}/sources").json()
    ogd_src = next(x for x in body["sources"] if x["id"] == "ogd_current")
    assert ogd_src["last_run"]["status"] == "failed" and ogd_src["configured"] is False


def test_manual_sync_without_key_explains(client):
    sync_limiter.reset()
    r = client.post(f"{API}/sources/sync", json={})
    assert r.status_code == 503 and r.json()["error"]["code"] == "source_not_configured"


def test_history_load_uses_source_spelling_and_state_name(client, monkeypatch):
    sync_limiter.reset()
    seen: dict = {}

    def fake_sync(db, settings, **kw):
        seen.update(kw)
        return {"status": "success"}

    monkeypatch.setattr(sync, "sync_ogd", fake_sync)
    r = client.post(
        f"{API}/sources/sync", json={"source": "ogd_variety", "crop_id": "guar_seed", "state_code": "RJ"}
    )
    assert r.status_code == 200
    assert seen["filters"] == {"State": "Rajasthan", "Commodity": "Guar Seed"} and seen["force"] is True
    assert seen["resource"] == "ogd_variety"
    bad = client.post(f"{API}/sources/sync", json={"source": "ogd_variety", "crop_id": "not_a_crop"})
    assert bad.status_code in (400, 422)


# ---- CSV import ---------------------------------------------------------------------------------


AGMARK_CSV = (
    "State,District,Market,Commodity,Variety,Grade,Arrival_Date,Min_Price,Max_Price,Modal_Price,Arrivals (Tonnes)\n"
    "Karnataka,Kolar,Kolar,Tomato,Hybrid,FAQ,01/12/2026,800,1600,1200,55\n"
    "Karnataka,Kolar,Kolar,Tomato,Hybrid,FAQ,02/12/2026,900,1700,1300,60\n"
    "Karnataka,Kolar,Kolar,Tomato,Hybrid,FAQ,02/12/2026,900,1700,1300,60\n"
    "Karnataka,Kolar,Kolar,Rose Flower,Local,FAQ,02/12/2026,900,1700,1300,1\n"
    "Karnataka,Kolar,Kolar,Tomato,Hybrid,FAQ,31/02/2026,900,1700,1300,60\n"
)


def test_csv_import(client):
    r = client.post(
        f"{API}/sources/import",
        files={"file": ("a.csv", AGMARK_CSV.encode())},
        data={"data_kind": "observed", "source_note": "Agmarknet report download"},
    )
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["inserted"] == 3 and j["duplicates"] == 1 and j["rejected"] == 1
    assert j["arrivals_included"] == 4 and j["unmatched_commodities"] == ["Rose Flower"]
    p = client.get(f"{API}/market-data/prices", params={"crop_id": "tomato"}).json()
    assert p["rows"][0]["arrival_qtl"] == 600.0 and p["rows"][0]["data_kind"] == "observed"


def test_csv_import_reports_missing_columns(client):
    r = client.post(
        f"{API}/sources/import",
        files={"file": ("a.csv", b"market,price\nX,1\n")},
        data={"data_kind": "observed", "source_note": "test"},
    )
    assert r.status_code == 422 and r.json()["error"]["code"] == "missing_columns"


# ---- Freshness -----------------------------------------------------------------------------------


def test_freshness_never_calls_old_data_live():
    now = datetime(2026, 12, 12, 6, 0, tzinfo=UTC)  # 11:30 IST
    today = date(2026, 12, 12)
    assert freshness.classify(today, now - timedelta(hours=1), now) == "live"
    assert freshness.classify(today, now - timedelta(hours=5), now) == "today"
    assert freshness.classify(today - timedelta(days=1), now - timedelta(minutes=5), now) == "recent"
    assert freshness.classify(today - timedelta(days=30), None, now) == "historical"
    assert freshness.classify(None) == "unavailable"


# ---- Signals ------------------------------------------------------------------------------------


def _series(days=80, arrival_jump=1.0, price_drop=0.0):
    idx = pd.date_range("2026-09-01", periods=days, freq="D")
    rng = np.random.default_rng(1)
    price = 2000 * np.exp(rng.normal(0, 0.01, days))
    arr = 1000 * (1 + rng.normal(0, 0.03, days))
    arr[-5:] *= arrival_jump
    price[-5:] *= 1 - price_drop
    return pd.DataFrame(
        {
            "modal_price": price,
            "min_price": price * 0.9,
            "max_price": price * 1.1,
            "arrival_qtl": arr,
            "traded_qtl": np.nan,
        },
        index=idx,
    )


def test_signals_detect_oversupply_with_evidence():
    res = hub.analyse_series(_series(arrival_jump=1.8, price_drop=0.25), SignalRules(), shelf_life_days=7)
    types = {a["type"]: a for a in res["alerts"]}
    assert {"excess_arrivals", "oversupply", "wastage_risk", "price_drop"} <= set(types)
    assert types["excess_arrivals"]["basis"] == "observed" and types["oversupply"]["basis"] == "estimated"
    assert res["metrics"]["demand_basis"] == "baseline_median"
    assert res["metrics"]["estimated_surplus_qtl_per_day"] > 0
    assert res["metrics"]["status"] == "surplus"


def test_signals_shortage_and_quiet_market():
    short = hub.analyse_series(_series(arrival_jump=0.2), SignalRules(), 60)
    assert any(a["type"] == "shortage" and a["severity"] == "high" for a in short["alerts"])
    quiet = hub.analyse_series(_series(), SignalRules(), 60)
    assert quiet["alerts"] == [] and quiet["metrics"]["status"] == "balanced"


def test_signals_without_arrivals_do_not_invent_supply():
    s = _series(price_drop=0.3)
    s["arrival_qtl"] = np.nan
    res = hub.analyse_series(s, SignalRules(), 7)
    assert (
        res["metrics"]["supply_qtl_per_day"] is None
        and res["metrics"]["estimated_demand_qtl_per_day"] is None
    )
    assert res["metrics"]["status"] == "unknown"
    types = {a["type"] for a in res["alerts"]}
    assert "price_drop" in types
    assert not types & {"excess_arrivals", "oversupply", "shortage", "wastage_risk"}


def test_rules_validation(client):
    bad = SignalRules().model_dump() | {"high_excess_arrival_ratio": 1.1}
    assert client.put(f"{API}/market-data/rules", json=bad).status_code == 422
    good = SignalRules().model_dump() | {"price_move_pct": 20}
    assert client.put(f"{API}/market-data/rules", json=good).json()["price_move_pct"] == 20


# ---- End-to-end on synthetic test records -------------------------------------------------------


@pytest.fixture
def hub_seeded(client):
    r = client.post(f"{API}/sources/synthetic", json={"days": 120})
    assert r.status_code == 201
    return client


def test_overview_signals_history_forecast(hub_seeded):
    c = hub_seeded
    o = c.get(f"{API}/market-data/overview", params={"state_code": "KA"}).json()
    assert o["has_data"] and o["data_kinds"] == ["synthetic"] and o["states_total"] == 36
    assert o["price_trend"] and o["best_prices"]
    sg = c.get(f"{API}/market-data/signals", params={"crop_id": "tomato"}).json()
    assert sg["markets"] and all(m["crop_id"] == "tomato" for m in sg["markets"])
    for a in sg["alerts"]:
        assert a["basis"] in ("observed", "estimated") and a["evidence"] and a["freshness"]["reported_date"]
    h = c.get(
        f"{API}/market-data/history", params={"crop_id": "onion", "market_keys": ["mh|nashik|lasalgaon"]}
    ).json()
    assert h["series"][0]["available"] and h["series"][0]["data_kinds"] == ["synthetic"]
    f = c.get(
        f"{API}/market-data/forecast",
        params={"crop_id": "onion", "market_key": "mh|nashik|lasalgaon", "horizon": 5},
    )
    assert f.status_code == 200 and len(f.json()["forecast"]) == 5


def test_compare_ranks_by_net_not_gross(hub_seeded):
    c = hub_seeded
    body = {
        "crop_id": "onion",
        "quantity_qtl": 10,
        "markets": [
            {"market_key": "mh|nashik|lasalgaon", "distance_km": 10},
            {"market_key": "dl|delhi|azadpur", "transport_cost_per_qtl": 100000},
            {"market_key": "mh|pune|pune"},
        ],
    }
    j = c.post(f"{API}/market-data/compare", json=body).json()
    assert j["ranking"][0] == "mh|nashik|lasalgaon"  # Azadpur's transport cost wipes out any price advantage
    assert j["missing_transport"] == ["mh|pune|pune"]
    row = next(r for r in j["rows"] if r["market_key"] == "mh|nashik|lasalgaon")
    assert row["net"] == pytest.approx(row["gross"] - row["transport_total"])


def test_simulate_more_arrivals_lowers_price(hub_seeded):
    c = hub_seeded
    body = {
        "crop_id": "onion",
        "market_key": "mh|nashik|lasalgaon",
        "arrival_change_pct": 40,
        "quantity_qtl": 10,
    }
    r = c.post(f"{API}/market-data/simulate", json=body)
    assert r.status_code == 200
    j = r.json()
    assert j["kind"] == "simulated" and j["data_kinds"] == ["synthetic"]
    assert j["flexibility_basis"] in ("estimated_from_history", "assumed")
    assert j["scenario"]["price"] < j["baseline"]["price"]
    assert j["scenario"]["net"] == pytest.approx(j["scenario"]["gross"] - j["scenario"]["costs"])
    less = c.post(f"{API}/market-data/simulate", json={**body, "arrival_change_pct": -30}).json()
    assert less["scenario"]["price"] > less["baseline"]["price"]
    missing = c.post(f"{API}/market-data/simulate", json={**body, "crop_id": "cashew"})
    assert missing.status_code in (404, 422)


def test_search_and_directory(hub_seeded):
    c = hub_seeded
    s = c.get(f"{API}/search", params={"q": "nash"}).json()
    assert s["districts"][0]["name"] == "Nashik" and s["mandis"]
    s2 = c.get(f"{API}/search", params={"q": "ಈರುಳ್ಳಿ"}).json()
    assert s2["crops"][0]["id"] == "onion"
    s3 = c.get(f"{API}/search", params={"q": "Tamil"}).json()
    assert s3["states"][0]["code"] == "TN"
    d = c.get(f"{API}/regions/KA/districts").json()
    assert {x["name"] for x in d["districts"]} >= {"Dharwad", "Kolar"}
    m = c.get(f"{API}/mandis", params={"state_code": "KA"}).json()["mandis"]
    hubli = next(x for x in m if x["district"] == "Dharwad")
    assert hubli["lat"] is not None and hubli["coord_precision"] == "town_centre_approx"
    kolar = next(x for x in m if x["district"] == "Kolar")
    assert kolar["lat"] is None  # never invented
    assert c.get(f"{API}/crops/tomato").json()["varieties"][0]["name"] == "Hybrid"


def test_input_validation(client):
    assert client.get(f"{API}/market-data/prices", params={"crop_id": "DROP TABLE"}).status_code == 422
    assert client.get(f"{API}/market-data/prices", params={"crop_id": "unicorn"}).status_code == 404
    assert client.get(f"{API}/regions/pincode/12ab").status_code == 422


def test_rate_limiter():
    rl = RateLimiter("t", 2)
    rl.check("a")
    rl.check("a")
    with pytest.raises(RateLimitedError):
        rl.check("a")
    rl.check("b")


# ---- Real-data robustness (shapes seen in an actual Agmarknet daily snapshot) ------------------------


def _import(client, csv_text: str):
    r = client.post(
        f"{API}/sources/import",
        files={"file": ("a.csv", csv_text.encode())},
        data={"data_kind": "observed", "source_note": "Agmarknet report download"},
    )
    assert r.status_code == 201, r.text
    return r.json()


SNAPSHOT_CSV = (
    "State,District,Market,Commodity,Variety,Grade,Arrival_Date,Min Price,Max Price,Modal Price\n"
    "Tamil Nadu,Madurai,Chokkikulam,Tomato,Deshi,FAQ,11/12/2026,1800,3600,3000\n"
    "Tamil Nadu,Salem,Thathakapatti,Tomato,Deshi,FAQ,11/12/2026,1500,2200,2000\n"
    "Tamil Nadu,Theni,Theni,Tomato,Deshi,FAQ,11/12/2026,1500,2000,1800\n"
    "Kerala,Kottayam,Pampady,Tomato,Other,FAQ,11/12/2026,2600,4000,3500\n"
    "Kerala,Alappuzha,Harippad,Tomato,Other,FAQ,11/12/2026,2600,3000,2800\n"
    "Kerala,Alappuzha,Kayamkulam,Tomato,Other,FAQ,11/12/2026,290000,310000,300000\n"
    "Tamil Nadu,Madurai,Chokkikulam,Chow Chow,Local,FAQ,11/12/2026,1000,1400,1200\n"
    "Tamil Nadu,Madurai,Chokkikulam,Mashrooms,Local,FAQ,11/12/2026,10000,14000,12000\n"
)


def test_prices_with_unmatched_commodities_flags_and_state_summary(client):
    _import(client, SNAPSHOT_CSV)
    # All crops: an unmatched commodity (crop_id null) must not break the response, and the
    # list is ordered by commodity rather than by highest price.
    r = client.get(f"{API}/market-data/prices")
    assert r.status_code == 200, r.text
    rows = r.json()["rows"]
    assert [x["commodity"] for x in rows][:2] == ["Chow Chow", "Mashrooms"]
    assert rows[0]["crop_id"] is None
    assert rows[1]["crop_id"] == "mushroom"  # Agmarknet spelling now recognised

    t = client.get(f"{API}/market-data/prices", params={"crop_id": "tomato"}).json()
    flagged = [x for x in t["rows"] if x["price_flag"]]
    assert [(x["market"], x["price_flag"]) for x in flagged] == [("Kayamkulam", "unusual_high")]
    assert flagged[0]["modal_price"] == 300000  # shown exactly as reported
    assert t["unusual_prices"] == 1
    by_state = {s["state_code"]: s for s in t["by_state"]}
    assert by_state["KL"] == {
        "state_code": "KL",
        "state": "Kerala",
        "mandis": 2,  # the unusual price is left out of the summary
        "median_price": 3150.0,
        "min_price": 2800.0,
        "max_price": 3500.0,
    }
    assert by_state["TN"]["median_price"] == 2000.0 and by_state["TN"]["mandis"] == 3


def test_seed_aliases_are_added_and_old_records_rematched(db):
    from app.db.models import CropMasterRow, MarketRecord

    row = db.get(CropMasterRow, "mushroom")
    row.aliases = ["mushroom"]  # as stored by an older version
    db.add(
        MarketRecord(
            source="ogd_current",
            state="Tamil Nadu",
            district="Madurai",
            market="Chokkikulam",
            market_key="tn|madurai|chokkikulam",
            commodity="Mashrooms",
            crop_id=None,
            arrival_date=date(2026, 12, 11),
            modal_price=12000,
        )
    )
    db.commit()
    crop_master.invalidate()
    assert crop_master.match(db, "Mashrooms") is None
    crop_master.ensure_seeded(db)
    assert "mashrooms" in db.get(CropMasterRow, "mushroom").aliases
    assert "mushroom" in db.get(CropMasterRow, "mushroom").aliases  # nothing removed
    assert crop_master.rematch_unmatched(db) == 1
    assert crop_master.rematch_unmatched(db) == 0


def test_signals_cache_refreshes_when_records_change(client):
    _import(client, SNAPSHOT_CSV)
    first = client.get(f"{API}/market-data/signals", params={"crop_id": "tomato"}).json()
    again = client.get(f"{API}/market-data/signals", params={"crop_id": "tomato"}).json()
    assert first == again
    _import(
        client,
        "State,District,Market,Commodity,Variety,Grade,Arrival_Date,Min Price,Max Price,Modal Price\n"
        "Punjab,Ludhiana,Ludhiana,Tomato,Local,FAQ,11/12/2026,1000,1400,1200\n",
    )
    after = client.get(f"{API}/market-data/signals", params={"crop_id": "tomato"}).json()
    assert len(after["markets"]) == len(first["markets"]) + 1
