"""API error handling: every failure uses the {"error": {code, message}} envelope."""

from fastapi import APIRouter, Query
from fastapi.testclient import TestClient

from app.core.errors import InsufficientDataError, NotFoundError
from app.main import create_app


def _client_with_test_routes(settings) -> TestClient:
    app = create_app(settings)
    r = APIRouter()

    @r.get("/_t/not-found")
    def nf():
        raise NotFoundError("Market 'X' not found", details={"market": "X"})

    @r.get("/_t/insufficient")
    def ins():
        raise InsufficientDataError("Only 5 observations; at least 30 required.")

    @r.get("/_t/boom")
    def boom():
        raise RuntimeError("secret internal detail")

    @r.get("/_t/qty")
    def qty(quantity: float = Query(gt=0)):
        return {"quantity": quantity}

    app.include_router(r)
    return TestClient(app, raise_server_exceptions=False)


def test_unknown_route_returns_envelope(client):
    res = client.get("/api/v1/nope")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "not_found"


def test_method_not_allowed(client):
    res = client.post("/api/v1/health")
    assert res.status_code == 405
    assert res.json()["error"]["code"] == "method_not_allowed"


def test_app_errors_map_to_status_and_code(settings):
    c = _client_with_test_routes(settings)
    res = c.get("/_t/not-found")
    assert res.status_code == 404
    assert res.json() == {
        "error": {"code": "not_found", "message": "Market 'X' not found", "details": {"market": "X"}}
    }
    res = c.get("/_t/insufficient")
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "insufficient_data"


def test_unhandled_exception_does_not_leak_internals(settings):
    res = _client_with_test_routes(settings).get("/_t/boom")
    assert res.status_code == 500
    assert res.json()["error"]["code"] == "internal_error"
    assert "secret" not in res.text


def test_request_validation_error_lists_fields(settings):
    res = _client_with_test_routes(settings).get("/_t/qty", params={"quantity": 0})
    assert res.status_code == 422
    body = res.json()["error"]
    assert body["code"] == "request_validation_error"
    assert body["details"][0]["field"] == "query.quantity"


# --- Real-data robustness: a crash must still reach the browser as a readable JSON error. ---


def _app_with_routes(settings):
    from fastapi.testclient import TestClient

    from app.core.config import get_settings
    from app.main import create_app

    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings

    @app.get("/api/v1/_boom")
    def boom():
        raise RuntimeError("unexpected")

    @app.get("/api/v1/_nan")
    def nan():
        return {"price": float("nan"), "rows": [{"v": float("inf")}, {"v": 1.5}], "name": "x"}

    return TestClient(app, raise_server_exceptions=False)


def test_unexpected_error_keeps_cors_headers(settings):
    c = _app_with_routes(settings)
    r = c.get("/api/v1/_boom", headers={"Origin": "http://localhost:5173"})
    assert r.status_code == 500
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
    body = r.json()["error"]
    assert body["code"] == "internal_error"
    assert body["details"]["error_type"] == "RuntimeError"


def test_nan_and_infinity_are_sent_as_null(settings):
    c = _app_with_routes(settings)
    r = c.get("/api/v1/_nan")
    assert r.status_code == 200
    assert r.json() == {"price": None, "rows": [{"v": None}, {"v": 1.5}], "name": "x"}
