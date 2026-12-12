"""Request/response models and configurable rules for the pan-India market hub."""

from pydantic import BaseModel, Field, model_validator


class SignalRules(BaseModel):
    """Every threshold the market-signal engine uses. Editable in Settings."""

    recent_days: int = Field(7, ge=2, le=30, description="Recent window, days before the last report")
    baseline_days: int = Field(60, ge=14, le=365, description="Comparison window before the recent window")
    min_baseline_points: int = Field(8, ge=3, le=120)
    excess_arrival_ratio: float = Field(1.3, gt=1, le=10)
    high_excess_arrival_ratio: float = Field(1.6, gt=1, le=20)
    shortage_arrival_ratio: float = Field(0.7, gt=0, lt=1)
    severe_shortage_arrival_ratio: float = Field(0.5, gt=0, lt=1)
    price_move_pct: float = Field(
        15.0, gt=0, le=90, description="Recent vs baseline price change that is unusual"
    )
    zscore_threshold: float = Field(2.5, ge=1, le=6, description="Day-to-day change in standard deviations")
    volatility_cv_pct: float = Field(12.0, gt=0, le=100, description="14-day coefficient of variation")
    perishable_shelf_days: int = Field(10, ge=1, le=60)
    max_data_age_days: int = Field(21, ge=1, le=365, description="Ignore series whose last report is older")

    @model_validator(mode="after")
    def _ordered(self) -> "SignalRules":
        if self.high_excess_arrival_ratio < self.excess_arrival_ratio:
            raise ValueError("high_excess_arrival_ratio must be ≥ excess_arrival_ratio")
        if self.severe_shortage_arrival_ratio > self.shortage_arrival_ratio:
            raise ValueError("severe_shortage_arrival_ratio must be ≤ shortage_arrival_ratio")
        return self


class CompareMarket(BaseModel):
    market_key: str = Field(min_length=3, max_length=200)
    distance_km: float | None = Field(None, ge=0, le=5000)
    transport_cost_per_qtl: float | None = Field(None, ge=0, le=100_000)


class CompareRequest(BaseModel):
    crop_id: str = Field(min_length=2, max_length=60, pattern=r"^[a-z0-9_]+$")
    variety: str | None = Field(None, max_length=120)
    quantity_qtl: float = Field(gt=0, le=100_000)
    markets: list[CompareMarket] = Field(min_length=1, max_length=12)
    transport_rate_per_qtl_per_km: float = Field(0.45, ge=0, le=100)
    other_expenses_per_qtl: float = Field(
        0.0, ge=0, le=100_000, description="Loading, commission, market fee"
    )
    max_price_age_days: int = Field(7, ge=0, le=365)


class SimulateRequest(BaseModel):
    """What-if: how might the price in one mandi move if arrivals change? Output is SIMULATED."""

    crop_id: str = Field(min_length=2, max_length=60, pattern=r"^[a-z0-9_]+$")
    market_key: str = Field(min_length=3, max_length=200)
    variety: str | None = Field(None, max_length=120)
    arrival_change_pct: float = Field(ge=-90, le=300, description="Change in arrivals, e.g. 30 = 30% more")
    quantity_qtl: float = Field(10, gt=0, le=100_000)
    transport_cost_per_qtl: float = Field(0, ge=0, le=100_000)
    other_expenses_per_qtl: float = Field(0, ge=0, le=100_000)
    assumed_flexibility: float = Field(
        0.5,
        ge=0,
        le=3,
        description="Used only when the data cannot support an estimate: % price fall per 1% more arrivals",
    )


class DistanceRequest(BaseModel):
    """Estimated road distances from the farmer to mandis. Give a device location, a mandi, or a district."""

    market_keys: list[str] = Field(min_length=1, max_length=40)
    origin_lat: float | None = Field(None, ge=6, le=38)
    origin_lon: float | None = Field(None, ge=68, le=98)
    origin_market_key: str | None = Field(None, max_length=200)
    origin_state_code: str | None = Field(None, max_length=3, pattern=r"^[A-Z]{2,3}$")
    origin_district: str | None = Field(None, max_length=80)
