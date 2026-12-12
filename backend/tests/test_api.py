import pytest

API = "/api/v1"
CSV = (
    "Commodity,Market,Date,Modal Price,Arrival Quantity\n"
    "Tomato,Hubballi,2025-03-01,1200,50\n"
    "Tomato,Hubballi,2025-03-02,1250,\n"
    "Tomato,Mysuru,2025-03-02,1250,40\n"
)


def upload(client, path, **form):
    data = {"name": "test", "source_type": "observed", "source_note": "unit test file", **form}
    return client.post(API + path, files={"file": ("prices.csv", CSV.encode(), "text/csv")}, data=data)


def test_no_dataset_gives_clear_error(client):
    r = client.get(API + "/markets/prices")
    assert r.status_code == 422 and r.json()["error"]["code"] == "no_dataset"


def test_preview_saves_nothing_and_import_saves(client):
    r = upload(client, "/datasets/preview")
    assert r.status_code == 200
    body = r.json()
    assert body["report"]["accepted_rows"] == 2 and body["report"]["rejected_rows"] == 1
    assert len(body["preview"]) == 2
    assert client.get(API + "/datasets").json()["datasets"] == []
    r = upload(client, "/datasets")
    assert r.status_code == 201
    ds = r.json()
    assert ds["source_type"] == "observed" and ds["is_active"] and ds["row_count"] == 2
    csv_text = client.get(f"{API}/datasets/{ds['id']}/cleaned.csv").text
    assert csv_text.splitlines()[0].startswith("commodity,market,date,modal_price_rs_per_qtl")
    assert len(csv_text.strip().splitlines()) == 3


def test_import_requires_source_and_rejects_non_csv(client):
    r = client.post(API + "/datasets", files={"file": ("x.csv", CSV.encode())}, data={"name": "x"})
    assert r.status_code == 422
    r = client.post(API + "/datasets/preview", files={"file": ("x.xlsx", b"abc")})
    assert r.json()["error"]["code"] == "not_csv"


def test_dataset_history_activate_and_delete(seeded):
    upload(seeded, "/datasets")
    listing = seeded.get(API + "/datasets").json()
    assert len(listing["datasets"]) == 2
    synth = next(d for d in listing["datasets"] if d["source_type"] == "synthetic")
    assert "SYNTHETIC" in synth["source_note"]
    assert seeded.post(f"{API}/datasets/{synth['id']}/activate").status_code == 200
    assert seeded.get(API + "/datasets").json()["active_id"] == synth["id"]
    assert seeded.delete(f"{API}/datasets/{synth['id']}").status_code == 204
    assert seeded.get(f"{API}/datasets/{synth['id']}").status_code == 404


def test_prices_forecast_and_compare(seeded):
    prices = seeded.get(API + "/markets/prices?commodity=tomato").json()
    assert prices["dataset"]["source_type"] == "synthetic"
    assert {p["market"] for p in prices["prices"]} == {"hubballi", "bengaluru", "belagavi"}
    fc = seeded.get(API + "/forecasts?commodity=tomato&market=hubballi&horizon=5").json()
    assert len(fc["forecast"]) == 5 and fc["baseline_model"] == "naive"
    cmp_ = seeded.get(API + "/forecasts/compare?commodity=onion").json()
    assert len(cmp_["markets"]) == 3 and all("baseline_mae" in m for m in cmp_["markets"])
    assert seeded.get(API + "/forecasts?commodity=rice&market=hubballi").status_code == 422


def test_intelligence_detects_the_demo_glut_and_shortage(seeded):
    body = seeded.get(API + "/intelligence").json()
    status = {(r["commodity"], r["market"]): r["status"] for r in body["rows"]}
    assert status[("tomato", "hubballi")] == "surplus"
    assert status[("onion", "belagavi")] == "shortage"
    assert all(a["severity"] in {"high", "medium", "low"} and a["rule"] for a in body["alerts"])


def test_recommendation_ranks_by_net_revenue(seeded):
    r = seeded.post(
        API + "/recommendations",
        json={"commodity": "tomato", "quantity_qtl": 40, "origin": "dharwad", "sell_in_days": 2},
    )
    assert r.status_code == 200
    body = r.json()
    nets = [m["net_revenue"] for m in body["markets"]]
    assert nets == sorted(nets, reverse=True)
    for m in body["markets"]:
        assert m["net_revenue"] == pytest.approx(
            m["expected_price"]["price"] * 40 - m["transport_cost_per_qtl"] * 40, abs=0.05
        )
        assert m["expected_price"]["source"] == "forecast"
    assert body["explanation"]["recommended"] == body["markets"][0]["market"]
    bad = seeded.post(
        API + "/recommendations", json={"commodity": "tomato", "quantity_qtl": 0, "origin": "x"}
    )
    assert bad.status_code == 422


@pytest.mark.parametrize(("field", "sign"), [("arrival_change_pct", -1), ("demand_change_pct", 1)])
def test_required_simulation_scenarios(seeded, field, sign):
    value = 30 if field == "arrival_change_pct" else 20
    body = seeded.post(
        API + "/simulations",
        json={"commodity": "tomato", field: value, "quantity_qtl": 20, "origin": "hubballi"},
    ).json()
    assert body["label"] == "simulated"
    for m in body["markets"]:
        assert m["simulated"]["expected_price"]["source"] == "simulated"
        assert (m["price_change_pct"] > 0) == (sign > 0)
        flex = m["price_flexibility"]["value"]
        expected = ((1.3**flex) if field == "arrival_change_pct" else (1 / 1.2) ** flex) - 1
        assert m["price_change_pct"] == pytest.approx(expected * 100, abs=0.01)
    assert "changed" in body["recommendation"]


def test_settings_roundtrip_and_validation(client):
    s = client.get(API + "/settings").json()
    s["transport"]["rate_per_qtl_per_km"] = 0.9
    assert client.put(API + "/settings", json=s).json()["transport"]["rate_per_qtl_per_km"] == 0.9
    s["detection"]["high_surplus_ratio"] = 1.1
    assert client.put(API + "/settings", json=s).status_code == 422
    assert client.delete(API + "/settings").json()["transport"]["rate_per_qtl_per_km"] == 0.45


def test_reports_and_analytics(seeded):
    rep = seeded.get(API + "/reports/summary?commodity=onion").json()
    assert rep["dataset"]["source_type"] == "synthetic" and rep["forecasts"]
    text = seeded.get(API + "/reports/summary.csv?commodity=onion").text
    assert "SYNTHETIC DEMO DATA" in text
    an = seeded.get(API + "/analytics?commodity=tomato").json()
    assert all(m["price_arrival_correlation"] is not None for m in an["markets"])
