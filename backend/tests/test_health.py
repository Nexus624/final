from app.core.config import Settings
from app.services.health_service import build_health, check_database


def test_health_endpoint_ok(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["service"] == "agri-intelligence-api"
    assert body["environment"] == "test"
    names = {d["name"]: d for d in body["dependencies"]}
    assert names["analytics_stack"]["status"] == "ok"
    assert "statsmodels" in names["analytics_stack"]["detail"]
    assert names["database"]["status"] == "ok"
    assert "SQLite" in names["database"]["detail"]


def test_root_points_to_docs(client):
    body = client.get("/").json()
    assert body["docs"] == "/docs"
    assert body["health"] == "/api/v1/health"


def test_openapi_documents_health(client):
    spec = client.get("/openapi.json").json()
    assert "/api/v1/health" in spec["paths"]
    assert client.get("/docs").status_code == 200


def test_database_url_defaults_and_supabase_url_normalised():
    assert Settings(_env_file=None, database_url="  ").database_kind == "sqlite"
    s = Settings(_env_file=None, database_url="postgresql://u:p@db.example.com:5432/postgres")
    assert s.database_url.get_secret_value().startswith("postgresql+psycopg://")
    assert s.database_kind == "postgresql"
    assert "p@db" not in repr(s)  # the password never appears in logs


def test_unreachable_database_reported_as_error():
    s = Settings(_env_file=None, database_url="postgresql://u:p@127.0.0.1:1/none")
    res = check_database(s)
    assert res.status == "error" and "p@" not in res.detail


def test_health_degraded_when_lib_missing(monkeypatch, settings):
    import app.services.health_service as hs

    monkeypatch.setattr(hs, "_REQUIRED_LIBS", ("pandas", "definitely_not_installed_lib"))
    h = build_health(settings)
    assert h.status == "degraded"
    assert any(d.status == "error" for d in h.dependencies)


def test_cors_allows_configured_origin(client):
    res = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"
    res = client.get("/api/v1/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in res.headers


def test_cors_origins_parsed_from_csv_string():
    s = Settings(_env_file=None, cors_origins="http://a.com/, http://b.com")
    assert s.cors_origins == ["http://a.com", "http://b.com"]
