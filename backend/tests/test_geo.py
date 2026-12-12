"""Estimated distances: district centres from the India Pincode Directory, origin choices, limits."""

import httpx
import pytest
from pydantic import SecretStr

from app.core.ratelimit import sync_limiter
from app.db.models import DistrictCentre, Mandi
from app.db.session import get_engine
from app.services.market import crop_master, geo, sync
from app.services.market.sources.ogd import OgdClient

API = "/api/v1"


@pytest.fixture
def db(settings):
    from sqlalchemy.orm import sessionmaker

    crop_master.invalidate()
    with sessionmaker(bind=get_engine(settings), expire_on_commit=False)() as s:
        crop_master.ensure_seeded(s)
        yield s


def _offices(lat, lon, n=5, bad=()):
    recs = [
        {"officename": f"PO {i}", "latitude": str(lat + i * 0.01), "longitude": str(lon - i * 0.01)}
        for i in range(n)
    ]
    return recs + [{"officename": "x", "latitude": a, "longitude": b} for a, b in bad]


def test_centre_ignores_missing_and_far_away_coordinates():
    recs = _offices(15.40, 75.10, bad=[("NA", "NA"), ("0", "0"), ("28.6", "77.2"), ("", "75")])
    lat, lon, n = geo.centre_of(recs)
    assert n == 5 and abs(lat - 15.42) < 0.001 and abs(lon - 75.08) < 0.001
    assert geo.centre_of(_offices(15.4, 75.1, n=2)) is None  # too few offices to trust


def test_haversine_known_distance():
    # Hubballi to Dharwad (town centres) is about 16 km in a straight line.
    assert 15.5 < geo.haversine_km((15.3647, 75.1240), (15.4589, 75.0078)) < 17


def _pincode_transport(table, calls):
    def handler(request: httpx.Request):
        calls.append(dict(request.url.params))
        key = (request.url.params.get("filters[statename]"), request.url.params.get("filters[district]"))
        recs = table.get(key, [])
        return httpx.Response(200, json={"total": len(recs), "count": len(recs), "records": recs})

    return httpx.MockTransport(handler)


def test_district_centre_is_looked_up_once_and_cached(db, settings):
    s = settings.model_copy(update={"data_gov_in_api_key": SecretStr("k"), "ogd_request_interval_seconds": 0})
    calls: list = []
    table = {("KARNATAKA", "DHARWAD"): _offices(15.45, 75.01)}
    c = OgdClient(s, transport=_pincode_transport(table, calls))
    assert geo.district_centre(db, s, "Karnataka", "Dharwad", client=c) is not None
    assert len(calls) == 1 and calls[0]["filters[statename]"] == "KARNATAKA"
    assert geo.district_centre(db, s, "Karnataka", "Dharwad", client=c) is not None
    assert len(calls) == 1  # cached in the database
    # Not found: every spelling tried once, then remembered for a while (no repeated requests).
    assert geo.district_centre(db, s, "Karnataka", "Nowhere", client=c) is None
    n = len(calls)
    assert geo.district_centre(db, s, "Karnataka", "Nowhere", client=c) is None
    assert len(calls) == n
    assert db.get(DistrictCentre, "karnataka|nowhere").lat is None


def test_distances_from_device_location_and_limits(db, settings):
    s = settings.model_copy(update={"data_gov_in_api_key": SecretStr("k"), "ogd_request_interval_seconds": 0})
    db.add_all(
        [
            Mandi(
                key="ka|dharwad|hubli",
                state_code="KA",
                state="Karnataka",
                district="Dharwad",
                name="Hubli",
                lat=15.3647,
                lon=75.1240,
                coord_precision="town_centre_approx",
            ),
            Mandi(
                key="ka|belgaum|belgaum",
                state_code="KA",
                state="Karnataka",
                district="Belgaum",
                name="Belgaum",
            ),
            Mandi(
                key="ka|dharwad|kalghatgi",
                state_code="KA",
                state="Karnataka",
                district="Dharwad",
                name="Kalghatgi",
            ),
            Mandi(key="xx|nowhere|m", state_code="KA", state="Karnataka", district="Nowhere", name="M"),
        ]
    )
    db.commit()
    table = {
        ("KARNATAKA", "BELGAUM"): _offices(15.85, 74.50),
        ("KARNATAKA", "DHARWAD"): _offices(15.45, 75.01),
    }
    c = OgdClient(s, transport=_pincode_transport(table, []))
    keys = ["ka|dharwad|hubli", "ka|belgaum|belgaum", "xx|nowhere|m", "missing"]
    out = geo.distances(db, s, market_keys=keys, origin_lat=15.3647, origin_lon=75.1240, client=c)
    by = {r["market_key"]: r for r in out["markets"]}
    assert out["origin_basis"] == "device" and out["road_factor"] == 1.3
    assert by["ka|dharwad|hubli"]["straight_km"] == 0.0 and by["ka|dharwad|hubli"]["basis"] == "mandi"
    belgaum = by["ka|belgaum|belgaum"]
    assert belgaum["basis"] == "district_centre" and 70 < belgaum["straight_km"] < 90
    assert belgaum["road_km_estimate"] == round(belgaum["straight_km"] * 1.3)
    assert by["xx|nowhere|m"] == {
        "market_key": "xx|nowhere|m",
        "available": False,
        "reason": "no_coordinates",
    }
    assert by["missing"]["reason"] == "unknown_mandi"
    # Origin = a mandi in the same district as another mandi known only by its district centre:
    # the distance cannot be estimated, so it is left to the farmer.
    same = geo.distances(
        db, s, market_keys=["ka|dharwad|kalghatgi"], origin_market_key="ka|dharwad|hubli", client=c
    )
    assert same["markets"][0]["reason"] == "same_district"
    # No origin at all.
    none = geo.distances(db, s, market_keys=["ka|dharwad|hubli"])
    assert none["origin_found"] is False and none["markets"][0]["reason"] == "no_origin"


def test_distances_endpoint_validates(client):
    assert client.post(f"{API}/market-data/distances", json={"market_keys": []}).status_code == 422
    r = client.post(
        f"{API}/market-data/distances",
        json={"market_keys": ["a|b|c"], "origin_lat": 15.0, "origin_lon": 75.0},
    )
    assert r.status_code == 200 and r.json()["markets"][0]["reason"] == "unknown_mandi"


def test_history_load_tries_one_mandi_first_then_wider(client, db, monkeypatch):
    sync_limiter.reset()
    db.add(
        Mandi(key="ka|dharwad|hubli", state_code="KA", state="Karnataka", district="Dharwad", name="Hubli")
    )
    db.commit()
    seen: list = []

    def fake_sync(db, settings, **kw):
        seen.append(kw["filters"])
        return {"status": "success", "fetched": 0 if len(seen) < 2 else 40}

    monkeypatch.setattr(sync, "sync_ogd", fake_sync)
    body = {
        "source": "ogd_variety",
        "crop_id": "groundnut",
        "state_code": "KA",
        "market_key": "ka|dharwad|hubli",
    }
    r = client.post(f"{API}/sources/sync", json=body)
    assert r.status_code == 200 and r.json()["scope"] == "district"
    assert seen[0] == {
        "State": "Karnataka",
        "Commodity": "Groundnut",
        "District": "Dharwad",
        "Market": "Hubli",
    }
    assert seen[1] == {"State": "Karnataka", "Commodity": "Groundnut", "District": "Dharwad"}
    assert len(seen) == 2  # stopped once records were found
    bad = client.post(f"{API}/sources/sync", json={"market_key": "ka|dharwad|hubli"})
    assert bad.status_code in (400, 422)
