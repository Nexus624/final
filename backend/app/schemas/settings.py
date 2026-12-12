"""Configurable assumptions. Every number used by the analytics rules lives here and is editable."""

from pydantic import BaseModel, Field, model_validator

from app.core.catalog import CROPS, MARKETS


class TransportAssumptions(BaseModel):
    rate_per_qtl_per_km: float = Field(
        0.45, ge=0, le=20, description="Freight cost, ₹ per quintal per road-km"
    )
    handling_per_qtl: float = Field(25.0, ge=0, le=1000, description="Loading + unloading, ₹ per quintal")
    road_factor: float = Field(1.25, ge=1, le=2.5, description="Road km = straight-line km × this factor")


class MarketAssumptions(BaseModel):
    storage_capacity_qtl: float = Field(ge=0, le=10_000_000)


class CropAssumptions(BaseModel):
    shelf_life_days: int = Field(ge=1, le=365)


class DetectionRules(BaseModel):
    recent_window_days: int = Field(7, ge=3, le=30)
    baseline_window_days: int = Field(90, ge=14, le=730)
    surplus_ratio: float = Field(1.2, gt=1, le=5)
    high_surplus_ratio: float = Field(1.5, gt=1, le=10)
    shortage_ratio: float = Field(0.8, gt=0, lt=1)
    severe_shortage_ratio: float = Field(0.6, gt=0, lt=1)
    crash_drop_pct: float = Field(10.0, gt=0, le=90)
    wastage_storage_share: float = Field(0.5, gt=0, le=1)

    @model_validator(mode="after")
    def _ordered(self) -> "DetectionRules":
        if self.high_surplus_ratio < self.surplus_ratio:
            raise ValueError("high_surplus_ratio must be ≥ surplus_ratio")
        if self.severe_shortage_ratio > self.shortage_ratio:
            raise ValueError("severe_shortage_ratio must be ≤ shortage_ratio")
        return self


class SimulationAssumptions(BaseModel):
    # Used when the data cannot support an estimate: % price change per +1 % supply/demand ratio.
    default_price_flexibility: float = Field(-0.5, ge=-3, le=-0.01)


class Assumptions(BaseModel):
    transport: TransportAssumptions = Field(default_factory=TransportAssumptions)
    markets: dict[str, MarketAssumptions] = Field(
        default_factory=lambda: {
            m.id: MarketAssumptions(storage_capacity_qtl=m.default_storage_capacity_qtl) for m in MARKETS
        }
    )
    crops: dict[str, CropAssumptions] = Field(
        default_factory=lambda: {
            c.id: CropAssumptions(shelf_life_days=c.default_shelf_life_days) for c in CROPS
        }
    )
    # Expected buyer demand, quintals/day, keyed "crop:market". null -> use normal (median) arrivals as a proxy.
    demand_qtl_per_day: dict[str, float | None] = Field(
        default_factory=lambda: {f"{c.id}:{m.id}": None for c in CROPS for m in MARKETS}
    )
    detection: DetectionRules = Field(default_factory=DetectionRules)
    simulation: SimulationAssumptions = Field(default_factory=SimulationAssumptions)

    @model_validator(mode="after")
    def _complete(self) -> "Assumptions":
        for m in MARKETS:
            self.markets.setdefault(
                m.id, MarketAssumptions(storage_capacity_qtl=m.default_storage_capacity_qtl)
            )
        for c in CROPS:
            self.crops.setdefault(c.id, CropAssumptions(shelf_life_days=c.default_shelf_life_days))
            for m in MARKETS:
                self.demand_qtl_per_day.setdefault(f"{c.id}:{m.id}", None)
        unknown = set(self.markets) - {m.id for m in MARKETS}
        unknown |= set(self.crops) - {c.id for c in CROPS}
        unknown |= set(self.demand_qtl_per_day) - {f"{c.id}:{m.id}" for c in CROPS for m in MARKETS}
        if unknown:
            raise ValueError(f"Unknown keys: {sorted(unknown)}")
        for k, v in self.demand_qtl_per_day.items():
            if v is not None and not (0 < v <= 10_000_000):
                raise ValueError(f"demand for {k} must be > 0")
        return self
