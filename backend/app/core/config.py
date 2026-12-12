"""Application settings loaded from environment variables (and backend/.env locally).

All configuration lives here so services never read os.environ directly.
"""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

APP_NAME = "AGRI INTELLIGENCE API"
SERVICE_ID = "agri-intelligence-api"
APP_VERSION = "2.1.0"
API_PREFIX = "/api/v1"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "staging", "production", "test"] = "development"
    log_level: str = "INFO"
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    # One SQLAlchemy URL selects the store. Local default: a SQLite file.
    # Production: the Supabase Postgres connection string, e.g.
    #   postgresql+psycopg://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:6543/postgres
    # It contains the database password -> server-side secret (backend/.env or Render env), never frontend.
    database_url: SecretStr = SecretStr("sqlite:///./data/agri_intelligence.db")

    forecast_horizon_days: int = Field(default=7, ge=1, le=30)
    min_history_days: int = Field(default=45, ge=21)
    # Rolling-origin backtest windows used to score models on held-out dates.
    backtest_windows: int = Field(default=4, ge=1, le=12)

    # ---- Official market data: Open Government Data Platform India (api.data.gov.in) ----
    # Register at https://data.gov.in (My Account -> API key). Server-side secret: never in frontend code.
    data_gov_in_api_key: SecretStr | None = None
    data_gov_in_base_url: str = "https://api.data.gov.in/resource"
    # "Current Daily Price of Various Commodities from Various Markets (Mandi)" (Agmarknet via OGD)
    ogd_current_resource_id: str = "9ef84268-d588-465a-a308-a864a43d0070"
    # "Variety-wise Daily Market Prices Data of Commodity" (historical, filterable by date)
    ogd_variety_resource_id: str = "35985678-0d79-46b4-9ed6-6f13308a1d24"
    # All India Pincode Directory (used only to map a PIN code to its district)
    ogd_pincode_resource_id: str = "5c2f62fe-5afa-4119-a499-fec9d604d5bd"
    # Background sync every N minutes (0 = only manual refresh). The current-price dataset is
    # updated by the source about once a day, so frequent polling is pointless.
    market_sync_interval_minutes: int = Field(default=360, ge=0, le=10080)
    # A new sync is skipped if the last successful one is younger than this (cache), unless forced.
    market_sync_min_age_minutes: int = Field(default=30, ge=1, le=1440)
    ogd_page_size: int = Field(default=1000, ge=10, le=10000)
    ogd_max_pages: int = Field(default=60, ge=1, le=1000)
    ogd_request_interval_seconds: float = Field(default=1.5, ge=0, le=60)  # client-side rate limit
    ogd_timeout_seconds: float = Field(default=45, ge=5, le=300)
    ogd_max_retries: int = Field(default=3, ge=0, le=8)

    # ---- AI assistant (optional). Without a provider the assistant answers from the data directly. ----
    ai_provider: Literal["none", "anthropic", "openai_compatible"] = "none"
    ai_api_key: SecretStr | None = None
    ai_model: str = ""
    ai_base_url: str = ""  # only for openai_compatible
    ai_timeout_seconds: float = Field(default=40, ge=5, le=180)
    # Per-client request limits (per minute) for the chatbot and manual refresh endpoints.
    chat_rate_limit_per_minute: int = Field(default=20, ge=1, le=600)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v: object) -> object:
        if isinstance(v, str):
            return [o.strip().rstrip("/") for o in v.split(",") if o.strip()]
        return v

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalise_db_url(cls, v: object) -> object:
        # Supabase shows "postgresql://..." / "postgres://..."; SQLAlchemy needs the psycopg driver name.
        if isinstance(v, str):
            v = v.strip() or "sqlite:///./data/agri_intelligence.db"
            for prefix in ("postgres://", "postgresql://"):
                if v.startswith(prefix):
                    v = "postgresql+psycopg://" + v[len(prefix) :]
        return v

    @field_validator("data_gov_in_api_key", "ai_api_key", mode="before")
    @classmethod
    def _empty_secret_is_none(cls, v: object) -> object:
        return None if isinstance(v, str) and not v.strip() else v

    @property
    def ogd_configured(self) -> bool:
        return self.data_gov_in_api_key is not None

    @property
    def ai_configured(self) -> bool:
        return self.ai_provider != "none" and self.ai_api_key is not None and bool(self.ai_model)

    @property
    def database_kind(self) -> str:
        return "postgresql" if self.database_url.get_secret_value().startswith("postgresql") else "sqlite"


@lru_cache
def get_settings() -> Settings:
    """Cached settings; override in tests via FastAPI dependency_overrides or cache_clear()."""
    return Settings()
