from datetime import date
from typing import Any

import pandas as pd
from sqlalchemy import func, select, tuple_
from sqlalchemy.orm import Session

from app.db.models import Mandi, MarketRecord

KEY_FIELDS = ("data_kind", "market_key", "commodity", "variety", "grade", "arrival_date")
RECORD_COLUMNS = (
    "id", "source", "data_kind", "state_code", "state", "district", "market", "market_key", "commodity",
    "crop_id", "variety", "grade", "arrival_date", "min_price", "max_price", "modal_price",
    "price_unit_reported", "arrival_qtl", "arrival_unit_reported", "traded_qtl", "source_updated_at",
    "retrieved_at",
)  # fmt: skip


def record_key(r: dict[str, Any]) -> tuple:
    return tuple(r[k] for k in KEY_FIELDS)


def upsert(db: Session, rows: list[dict[str, Any]]) -> tuple[int, int, int]:
    """Insert new rows; update a stored row only when a value changed. Returns (inserted, updated, unchanged)."""
    if not rows:
        return 0, 0, 0
    # Duplicates inside the batch: keep the last occurrence.
    batch: dict[tuple, dict[str, Any]] = {record_key(r): r for r in rows}
    existing: dict[tuple, MarketRecord] = {}
    keys = list(batch)
    cols = [getattr(MarketRecord, k) for k in KEY_FIELDS]
    for i in range(0, len(keys), 400):
        chunk = keys[i : i + 400]
        for rec in db.scalars(select(MarketRecord).where(tuple_(*cols).in_(chunk))):
            existing[tuple(getattr(rec, k) for k in KEY_FIELDS)] = rec
    inserted = updated = unchanged = 0
    watched = ("min_price", "max_price", "modal_price", "arrival_qtl", "traded_qtl", "crop_id")
    for key, r in batch.items():
        rec = existing.get(key)
        if rec is None:
            db.add(MarketRecord(**r))
            inserted += 1
        elif any(getattr(rec, f) != r.get(f) for f in watched):
            for f, v in r.items():
                setattr(rec, f, v)
            updated += 1
        else:
            rec.retrieved_at = r["retrieved_at"]
            unchanged += 1
    db.commit()
    return inserted, updated, unchanged + (len(rows) - len(batch))


def refresh_mandis(db: Session, market_keys: set[str] | None = None) -> None:
    """Rebuild directory rows (dates, counts) from records. Coordinates are never touched here."""
    q = select(
        MarketRecord.market_key,
        func.max(MarketRecord.state_code),
        func.max(MarketRecord.state),
        func.max(MarketRecord.district),
        func.max(MarketRecord.market),
        func.min(MarketRecord.arrival_date),
        func.max(MarketRecord.arrival_date),
        func.count(),
    ).group_by(MarketRecord.market_key)
    if market_keys:
        q = q.where(MarketRecord.market_key.in_(market_keys))
    for key, code, state, district, name, first, last, n in db.execute(q):
        m = db.get(Mandi, key)
        if m is None:
            m = Mandi(key=key, state_code=code, state=state, district=district, name=name)
            db.add(m)
        m.first_reported, m.last_reported, m.record_count = first, last, n
    db.commit()


def frame(
    db: Session,
    *,
    crop_id: str | None = None,
    commodity: str | None = None,
    state_code: str | None = None,
    district: str | None = None,
    market_keys: list[str] | None = None,
    variety: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = 200_000,
) -> pd.DataFrame:
    q = select(*[getattr(MarketRecord, c) for c in RECORD_COLUMNS])
    if crop_id:
        q = q.where(MarketRecord.crop_id == crop_id)
    if commodity:
        q = q.where(MarketRecord.commodity == commodity)
    if state_code:
        q = q.where(MarketRecord.state_code == state_code)
    if district:
        q = q.where(func.lower(MarketRecord.district) == district.lower())
    if market_keys:
        q = q.where(MarketRecord.market_key.in_(market_keys))
    if variety:
        q = q.where(MarketRecord.variety == variety)
    if date_from:
        q = q.where(MarketRecord.arrival_date >= date_from)
    if date_to:
        q = q.where(MarketRecord.arrival_date <= date_to)
    rows = db.execute(q.order_by(MarketRecord.arrival_date).limit(limit)).all()
    return pd.DataFrame(rows, columns=list(RECORD_COLUMNS))


def latest_date(db: Session, **filters: Any) -> date | None:
    q = select(func.max(MarketRecord.arrival_date))
    for k, v in filters.items():
        if v is not None:
            q = q.where(getattr(MarketRecord, k) == v)
    return db.scalar(q)


def fingerprint(db: Session) -> tuple:
    """Changes whenever records are added, updated or removed (used as a cache key)."""
    return tuple(
        db.execute(select(func.count(), func.max(MarketRecord.id), func.max(MarketRecord.retrieved_at))).one()
    )


def count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(MarketRecord)) or 0


def mandis(
    db: Session,
    *,
    state_code: str | None = None,
    district: str | None = None,
    q: str | None = None,
    limit: int = 500,
) -> list[Mandi]:
    stmt = select(Mandi)
    if state_code:
        stmt = stmt.where(Mandi.state_code == state_code)
    if district:
        stmt = stmt.where(func.lower(Mandi.district) == district.lower())
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(func.lower(Mandi.name).like(like) | func.lower(Mandi.district).like(like))
    return list(db.scalars(stmt.order_by(Mandi.state, Mandi.district, Mandi.name).limit(limit)))


def mandi(db: Session, key: str) -> Mandi | None:
    return db.get(Mandi, key)


def districts(db: Session, state_code: str | None = None) -> list[tuple[str | None, str, int]]:
    stmt = select(Mandi.state_code, Mandi.district, func.count()).group_by(Mandi.state_code, Mandi.district)
    if state_code:
        stmt = stmt.where(Mandi.state_code == state_code)
    return [(c, d, n) for c, d, n in db.execute(stmt.order_by(Mandi.district))]


def state_activity(db: Session, on: date | None) -> list[tuple[str | None, int, int, int]]:
    """(state_code, markets, commodities, records) reported on one date."""
    if on is None:
        return []
    stmt = (
        select(
            MarketRecord.state_code,
            func.count(func.distinct(MarketRecord.market_key)),
            func.count(func.distinct(MarketRecord.commodity)),
            func.count(),
        )
        .where(MarketRecord.arrival_date == on)
        .group_by(MarketRecord.state_code)
    )
    return [tuple(r) for r in db.execute(stmt)]


def varieties(db: Session, crop_id: str) -> list[tuple[str, int]]:
    stmt = (
        select(MarketRecord.variety, func.count())
        .where(MarketRecord.crop_id == crop_id)
        .group_by(MarketRecord.variety)
        .order_by(func.count().desc())
    )
    return [(v, n) for v, n in db.execute(stmt)]


def commodity_names(db: Session, crop_id: str, data_kind: str = "observed") -> list[str]:
    """Commodity spellings the source used for this crop, most frequent first."""
    stmt = (
        select(MarketRecord.commodity, func.count())
        .where(MarketRecord.crop_id == crop_id, MarketRecord.data_kind == data_kind)
        .group_by(MarketRecord.commodity)
        .order_by(func.count().desc())
    )
    return [c for c, _ in db.execute(stmt)]


def crop_coverage(db: Session) -> dict[str, tuple[int, date | None]]:
    stmt = select(
        MarketRecord.crop_id,
        func.count(func.distinct(MarketRecord.market_key)),
        func.max(MarketRecord.arrival_date),
    )
    stmt = stmt.where(MarketRecord.crop_id.is_not(None)).group_by(MarketRecord.crop_id)
    return {c: (n, d) for c, n, d in db.execute(stmt)}


def unmatched_commodities(db: Session, limit: int = 50) -> list[tuple[str, int]]:
    stmt = (
        select(MarketRecord.commodity, func.count())
        .where(MarketRecord.crop_id.is_(None))
        .group_by(MarketRecord.commodity)
        .order_by(func.count().desc())
        .limit(limit)
    )
    return [(c, n) for c, n in db.execute(stmt)]


def data_kinds(db: Session) -> list[str]:
    return list(db.scalars(select(MarketRecord.data_kind).distinct()))


def delete_kind(db: Session, data_kind: str) -> int:
    from sqlalchemy import delete

    n = db.execute(delete(MarketRecord).where(MarketRecord.data_kind == data_kind)).rowcount
    db.execute(delete(Mandi).where(~Mandi.key.in_(select(MarketRecord.market_key).distinct())))
    db.commit()
    return n or 0
