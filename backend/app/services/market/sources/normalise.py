"""Turns raw source rows (any field-name style) into MarketRecord dicts. Shared by all sources."""

import re
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.services.market import crop_master, regions

# Unit -> multiplier to quintals. Anything else is reported but not converted.
QTY_TO_QTL = {"quintal": 1.0, "qtl": 1.0, "tonne": 10.0, "tonnes": 10.0, "ton": 10.0, "mt": 10.0, "kg": 0.01}
PRICE_TO_PER_QTL = {"quintal": 1.0, "qtl": 1.0, "kg": 100.0, "tonne": 0.1}


def slug(text: object) -> str:
    return re.sub(r"[^\w]+", "-", crop_master.norm(text)).strip("-")


def market_key(state_code: str | None, state: str, district: str, market: str) -> str:
    return f"{(state_code or slug(state)).lower()}|{slug(district)}|{slug(market)}"


def flat(row: dict[str, Any]) -> dict[str, Any]:
    """'Arrival_Date' / 'arrival_date' / 'Arrival Date' -> 'arrivaldate'."""
    return {re.sub(r"[^a-z0-9]", "", str(k).lower()): v for k, v in row.items()}


def parse_date(raw: object) -> date | None:
    if raw is None:
        return None
    s = str(raw).strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d-%b-%Y", "%d %b %Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s[:11].strip(), fmt).date()
        except ValueError:
            continue
    return None


def parse_number(raw: object) -> float | None:
    if raw is None:
        return None
    s = str(raw).replace(",", "").strip()
    if s in ("", "-", "NA", "N/A", "nan", "None"):
        return None
    try:
        v = float(s)
    except ValueError:
        return None
    return v if v == v else None  # NaN -> None


def _qty_field(f: dict[str, Any]) -> tuple[float | None, str | None]:
    """Find an arrival-quantity column and its unit from the column name. Unknown unit -> not used."""
    for k, v in f.items():
        if "arrival" in k and "date" not in k:
            unit = next((u for u in ("tonnes", "tonne", "qtl", "quintal", "kg", "mt") if u in k), None)
            qty = parse_number(v)
            if qty is None:
                return None, unit
            if unit is None:
                return None, "unknown"
            return round(qty * QTY_TO_QTL[unit], 3), unit
    return None, None


def to_record(
    db: Session,
    row: dict[str, Any],
    *,
    source: str,
    data_kind: str = "observed",
    price_unit: str = "quintal",
    retrieved_at: datetime | None = None,
    source_updated_at: datetime | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Returns (record, None) or (None, rejection reason). Never guesses a value."""
    f = flat(row)
    state, district, market = (str(f.get(k) or "").strip() for k in ("state", "district", "market"))
    commodity = str(f.get("commodity") or "").strip()
    if not (state and market and commodity):
        return None, "missing_location_or_commodity"
    d = parse_date(f.get("arrivaldate") or f.get("date") or f.get("pricedate") or f.get("reporteddate"))
    if d is None:
        return None, "bad_date"
    if d > datetime.now(UTC).date():
        return None, "future_date"
    if price_unit not in PRICE_TO_PER_QTL:
        return None, "unknown_price_unit"
    factor = PRICE_TO_PER_QTL[price_unit]
    modal, lo, hi = (parse_number(f.get(k)) for k in ("modalprice", "minprice", "maxprice"))
    if modal is None or modal <= 0:
        return None, "bad_modal_price"
    modal, lo, hi = (None if v is None else round(v * factor, 2) for v in (modal, lo, hi))
    if lo is not None and hi is not None and lo > hi:
        return None, "min_above_max"
    qty, qty_unit = _qty_field(f)
    traded = parse_number(f.get("tradedquantityqtl") or f.get("tradedqtl"))
    code = regions.state_code(state)
    return {
        "source": source,
        "data_kind": data_kind,
        "state_code": code,
        "state": regions.state_name(code, state),
        "district": district or "—",
        "market": market,
        "market_key": market_key(code, state, district or "-", market),
        "commodity": commodity,
        "crop_id": crop_master.match(db, commodity),
        "variety": str(f.get("variety") or "").strip(),
        "grade": str(f.get("grade") or "").strip(),
        "arrival_date": d,
        "min_price": lo,
        "max_price": hi,
        "modal_price": modal,
        "price_unit_reported": f"Rs/{price_unit}",
        "arrival_qtl": qty,
        "arrival_unit_reported": qty_unit,
        "traded_qtl": traded,
        "source_updated_at": source_updated_at,
        "retrieved_at": retrieved_at or datetime.now(UTC),
    }, None
