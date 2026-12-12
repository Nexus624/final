"""Database tables. The same schema runs on SQLite (local) and Supabase Postgres (production)."""

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Dataset(Base):
    """One imported CSV (or generated synthetic dataset). Immutable after import; delete to replace."""

    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200))
    # 'observed' = real market records supplied by the user (e.g. an Agmarknet export);
    # 'synthetic' = generated demonstration data. Never mixed, always shown in the UI.
    source_type: Mapped[str] = mapped_column(String(20))
    source_note: Mapped[str] = mapped_column(Text, default="")
    original_filename: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    date_min: Mapped[date | None] = mapped_column(Date, nullable=True)
    date_max: Mapped[date | None] = mapped_column(Date, nullable=True)
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    rejected_count: Mapped[int] = mapped_column(Integer, default=0)
    commodities: Mapped[list[str]] = mapped_column(JSON, default=list)
    markets: Mapped[list[str]] = mapped_column(JSON, default=list)
    report: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    observations: Mapped[list["Observation"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan", passive_deletes=True
    )


class Observation(Base):
    """One cleaned daily record: modal price in ₹/quintal, arrivals in quintals."""

    __tablename__ = "observations"
    __table_args__ = (
        UniqueConstraint("dataset_id", "commodity", "market", "date", name="uq_obs_key"),
        Index("ix_obs_series", "dataset_id", "commodity", "market", "date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"))
    commodity: Mapped[str] = mapped_column(String(40))
    market: Mapped[str] = mapped_column(String(40))
    date: Mapped[date] = mapped_column(Date)
    modal_price: Mapped[float] = mapped_column(Float)
    min_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    arrival_qtl: Mapped[float | None] = mapped_column(Float, nullable=True)
    # True only when the user chose interpolation for a missing value; shown as "filled" in the UI.
    price_imputed: Mapped[bool] = mapped_column(Boolean, default=False)
    arrival_imputed: Mapped[bool] = mapped_column(Boolean, default=False)

    dataset: Mapped[Dataset] = relationship(back_populates="observations")


class AppSetting(Base):
    """Configurable assumptions and detection rules, stored as JSON per section."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict[str, Any]] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# ---------------------------------------------------------------------------------------------
# Pan-India market data hub (Phase 2). Independent of the dataset workspace above.
# ---------------------------------------------------------------------------------------------


class CropMasterRow(Base):
    """Central crop catalogue. Seeded from app/data/crops.json; new crops can be inserted directly."""

    __tablename__ = "crops"

    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    category: Mapped[str] = mapped_column(String(30), index=True)
    names: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)  # language code -> name
    aliases: Mapped[list[str]] = mapped_column(JSON, default=list)  # names used by Agmarknet / mandis
    seasons: Mapped[list[str]] = mapped_column(JSON, default=list)
    shelf_life_days: Mapped[int] = mapped_column(Integer, default=30)
    price_unit: Mapped[str] = mapped_column(String(20), default="quintal")
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class MarketRecord(Base):
    """One reported mandi price row (official source or an uploaded Agmarknet export).

    Prices are stored in ₹/quintal only when the reported unit was known to be per quintal or
    was explicitly converted; the reported unit is kept alongside.
    """

    __tablename__ = "market_records"
    __table_args__ = (
        UniqueConstraint(
            "data_kind",
            "market_key",
            "commodity",
            "variety",
            "grade",
            "arrival_date",
            name="uq_market_record",
        ),
        Index("ix_mr_crop_date", "crop_id", "arrival_date"),
        Index("ix_mr_market_crop_date", "market_key", "crop_id", "arrival_date"),
        Index("ix_mr_state_date", "state_code", "arrival_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(40))  # ogd_current | ogd_variety | csv_upload
    data_kind: Mapped[str] = mapped_column(String(12), default="observed")  # observed | synthetic
    state_code: Mapped[str | None] = mapped_column(String(4), nullable=True)
    state: Mapped[str] = mapped_column(String(80))
    district: Mapped[str] = mapped_column(String(80))
    market: Mapped[str] = mapped_column(String(120))
    market_key: Mapped[str] = mapped_column(String(200), index=True)
    commodity: Mapped[str] = mapped_column(String(120))  # name exactly as reported
    crop_id: Mapped[str | None] = mapped_column(String(60), nullable=True)
    variety: Mapped[str] = mapped_column(String(120), default="")
    grade: Mapped[str] = mapped_column(String(60), default="")
    arrival_date: Mapped[date] = mapped_column(Date)
    min_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    modal_price: Mapped[float] = mapped_column(Float)
    price_unit_reported: Mapped[str] = mapped_column(String(30), default="Rs/Quintal")
    arrival_qtl: Mapped[float | None] = mapped_column(Float, nullable=True)
    arrival_unit_reported: Mapped[str | None] = mapped_column(String(30), nullable=True)
    traded_qtl: Mapped[float | None] = mapped_column(Float, nullable=True)
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Mandi(Base):
    """Market directory, built from the markets that actually appear in records."""

    __tablename__ = "mandis"

    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    state_code: Mapped[str | None] = mapped_column(String(4), nullable=True, index=True)
    state: Mapped[str] = mapped_column(String(80))
    district: Mapped[str] = mapped_column(String(80), index=True)
    name: Mapped[str] = mapped_column(String(120))
    # Only set from a verified source; never estimated.
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    # How the coordinates were obtained, e.g. "town_centre_approx"; null when there are none.
    coord_precision: Mapped[str | None] = mapped_column(String(30), nullable=True)
    first_reported: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_reported: Mapped[date | None] = mapped_column(Date, nullable=True)
    record_count: Mapped[int] = mapped_column(Integer, default=0)


class SyncRun(Base):
    """Audit log of every synchronisation attempt with an external source."""

    __tablename__ = "sync_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(40), index=True)
    trigger: Mapped[str] = mapped_column(String(20))  # scheduled | manual | import
    status: Mapped[str] = mapped_column(String(20))  # running | success | partial | failed | skipped
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    requests_made: Mapped[int] = mapped_column(Integer, default=0)
    fetched: Mapped[int] = mapped_column(Integer, default=0)
    inserted: Mapped[int] = mapped_column(Integer, default=0)
    updated: Mapped[int] = mapped_column(Integer, default=0)
    duplicates: Mapped[int] = mapped_column(Integer, default=0)
    rejected: Mapped[int] = mapped_column(Integer, default=0)
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    params: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class DistrictCentre(Base):
    """Approximate centre of a district, from the post offices listed for it in the official
    India Pincode Directory (median of their latitude/longitude). Used only for estimated distances."""

    __tablename__ = "district_centres"

    key: Mapped[str] = mapped_column(String(200), primary_key=True)  # "STATE|district", lower case
    state: Mapped[str] = mapped_column(String(80))
    district: Mapped[str] = mapped_column(String(80))
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    offices: Mapped[int] = mapped_column(Integer, default=0)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
