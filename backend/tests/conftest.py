import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app
from app.services import datasets


@pytest.fixture
def settings(tmp_path) -> Settings:
    # _env_file=None: tests never depend on a developer's local .env; each test gets its own SQLite file.
    return Settings(
        _env_file=None,
        app_env="test",
        cors_origins="http://localhost:5173",
        database_url=f"sqlite:///{tmp_path}/test.db",
        backtest_windows=3,
    )


@pytest.fixture
def client(settings: Settings) -> TestClient:
    datasets.invalidate()
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def seeded(client: TestClient) -> TestClient:
    r = client.post("/api/v1/datasets/synthetic", json={"days": 300})
    assert r.status_code == 201, r.text
    return client
