"""CSV ingestion: column mapping, validation, unit normalisation, duplicates, missing values.

Principles
* Invalid values are never "fixed": the row is rejected and reported with its line number and reason.
* Missing values are handled only in the way the user chose (reject / keep empty / interpolate),
  and every filled value is flagged as imputed.
* Unit conversions are explicit (from the column header, a unit column, or the user's choice)
  and listed in the report.
"""

import io
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

import numpy as np
import pandas as pd

from app.core.catalog import match_crop, match_market
from app.core.errors import ValidationFailedError

PriceUnit = Literal["auto", "quintal", "kg", "tonne"]
ArrivalUnit = Literal["auto", "quintal", "kg", "tonne"]
MissingPolicy = Literal["reject", "interpolate"]
MissingArrivalPolicy = Literal["keep_empty", "interpolate", "reject"]
DuplicatePolicy = Literal["reject", "keep_first"]

MAX_FILE_BYTES = 15 * 1024 * 1024
MAX_ROWS = 300_000
MAX_INTERPOLATION_GAP_DAYS = 7
ISSUE_LIST_LIMIT = 300

# Multipliers converting a value in <unit> into the canonical unit.
# Prices -> ₹ per quintal.  Quantities -> quintals.  (1 quintal = 100 kg, 1 tonne = 10 quintals)
PRICE_TO_PER_QTL = {"quintal": 1.0, "kg": 100.0, "tonne": 0.1}
QTY_TO_QTL = {"quintal": 1.0, "kg": 0.01, "tonne": 10.0}

FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "commodity": ("commodity", "crop", "commodity name", "item", "product"),
    "market": ("market", "market name", "mandi", "apmc", "market center", "market centre", "yard"),
    "date": ("date", "price date", "arrival date", "reported date", "day"),
    "modal_price": (
        "modal price",
        "modal",
        "modal price (rs./quintal)",
        "price",
        "modal_price",
        "modal rate",
    ),
    "min_price": ("min price", "minimum price", "min", "min_price", "minimum"),
    "max_price": ("max price", "maximum price", "max", "max_price", "maximum"),
    "arrival": (
        "arrival",
        "arrivals",
        "arrival quantity",
        "arrival qty",
        "quantity",
        "arrivals quantity",
        "arrival_quantity",
        "arrival_qtl",
    ),
    "price_unit": ("price unit", "price_unit"),
    "arrival_unit": ("arrival unit", "unit", "arrival_unit", "quantity unit"),
}
REQUIRED_FIELDS = ("commodity", "market", "date", "modal_price", "arrival")


@dataclass
class ImportOptions:
    price_unit: PriceUnit = "auto"
    arrival_unit: ArrivalUnit = "auto"
    missing_price: MissingPolicy = "reject"
    missing_arrival: MissingArrivalPolicy = "keep_empty"
    duplicates: DuplicatePolicy = "reject"


@dataclass
class Issue:
    line: int | None  # line number in the uploaded file (header = line 1); None for file-level issues
    field: str | None
    code: str
    value: str | None = None
    severity: Literal["error", "warning"] = "error"

    def as_dict(self) -> dict[str, Any]:
        return {
            "line": self.line,
            "field": self.field,
            "code": self.code,
            "value": self.value,
            "severity": self.severity,
        }


@dataclass
class IngestResult:
    cleaned: pd.DataFrame
    report: dict[str, Any]
    issues: list[Issue] = field(default_factory=list)


def _norm_header(h: str) -> str:
    return " ".join(str(h).strip().lower().replace("_", " ").split())


def _strip_units(h: str) -> str:
    return re.sub(r"\(.*?\)|\[.*?\]", "", h).strip()


def map_columns(columns: list[str]) -> tuple[dict[str, str], list[str]]:
    """Return {canonical_field: source_column} and the list of unused source columns."""
    mapping: dict[str, str] = {}
    for col in columns:
        n = _norm_header(col)
        bare = _strip_units(n)
        for fld, aliases in FIELD_ALIASES.items():
            if fld in mapping:
                continue
            if n in aliases or bare in aliases:
                mapping[fld] = col
                break
    unused = [c for c in columns if c not in mapping.values()]
    return mapping, unused


def unit_from_header(header: str, kind: Literal["price", "qty"]) -> str | None:
    h = _norm_header(header)
    if kind == "price":
        if re.search(r"(rs\.?|₹|inr)?\s*/\s*(quintal|qtl)|per\s*(quintal|qtl)", h):
            return "quintal"
        if re.search(r"/\s*kg|per\s*kg", h):
            return "kg"
        if re.search(r"/\s*(tonne|ton|mt)|per\s*(tonne|ton)", h):
            return "tonne"
        return None
    if re.search(r"\((tonnes?|tons?|mt)\)|in\s*(tonnes?|tons?)", h):
        return "tonne"
    if re.search(r"\((quintals?|qtl)\)|in\s*(quintals?|qtl)", h):
        return "quintal"
    if re.search(r"\(kgs?\)|in\s*kgs?", h):
        return "kg"
    return None


_UNIT_WORDS = {
    "quintal": "quintal",
    "quintals": "quintal",
    "qtl": "quintal",
    "q": "quintal",
    "kg": "kg",
    "kgs": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "tonne": "tonne",
    "tonnes": "tonne",
    "ton": "tonne",
    "tons": "tonne",
    "mt": "tonne",
    "t": "tonne",
}


def _row_unit(raw: object) -> str | None:
    if raw is None or (isinstance(raw, float) and np.isnan(raw)):
        return None
    word = str(raw).strip().lower()
    for prefix in ("rs/", "rs./", "₹/", "inr/", "per "):
        word = word.removeprefix(prefix)
    return _UNIT_WORDS.get(word.strip())


def _to_number(raw: object) -> tuple[float | None, bool]:
    """(value, was_present). Accepts '1,250', '₹ 1250', '1250.0'. Returns (None, True) if unparsable."""
    if raw is None:
        return None, False
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return (None, False) if np.isnan(raw) else (float(raw), True)
    text = str(raw).strip()
    if text == "" or text.lower() in {"na", "n/a", "nan", "null", "none", "-", "--"}:
        return None, False
    text = text.replace(",", "").replace("₹", "").replace("rs.", "").replace("rs", "").strip()
    try:
        return float(text), True
    except ValueError:
        return None, True


_DATE_FORMATS = (
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d.%m.%Y",
    "%d %b %Y",
    "%d-%b-%Y",
    "%d %B %Y",
    "%Y/%m/%d",
)


def _to_date(raw: object) -> date | None:
    if raw is None or (isinstance(raw, float) and np.isnan(raw)):
        return None
    text = str(raw).strip()
    if not text:
        return None
    for fmt in _DATE_FORMATS:
        try:
            return pd.to_datetime(text, format=fmt).date()
        except (ValueError, TypeError):
            continue
    return None


def read_csv_bytes(content: bytes) -> pd.DataFrame:
    if not content.strip():
        raise ValidationFailedError("The file is empty.", code="empty_file")
    if len(content) > MAX_FILE_BYTES:
        raise ValidationFailedError("The file is larger than 15 MB.", code="file_too_large")
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = content.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    try:
        df = pd.read_csv(
            io.StringIO(text),
            dtype=str,
            keep_default_na=False,
            skip_blank_lines=True,
            sep=None,
            engine="python",
        )
    except Exception as exc:  # pandas raises many parser error types
        raise ValidationFailedError(
            "The file could not be read as CSV.", code="unreadable_csv", details={"reason": str(exc)[:200]}
        ) from exc
    if df.empty:
        raise ValidationFailedError("The file has a header but no data rows.", code="no_rows")
    if len(df) > MAX_ROWS:
        raise ValidationFailedError(f"The file has more than {MAX_ROWS} rows.", code="too_many_rows")
    return df


def ingest(content: bytes, options: ImportOptions | None = None) -> IngestResult:
    options = options or ImportOptions()
    raw = read_csv_bytes(content)
    mapping, unused = map_columns(list(raw.columns))
    missing = [f for f in REQUIRED_FIELDS if f not in mapping]
    if missing:
        raise ValidationFailedError(
            "Required columns are missing.",
            code="missing_columns",
            details={"missing": missing, "found": list(raw.columns)},
        )

    issues: list[Issue] = []
    conversions: list[dict[str, Any]] = []

    # ---- units -------------------------------------------------------------------------------
    header_price_unit = unit_from_header(mapping["modal_price"], "price")
    header_qty_unit = unit_from_header(mapping["arrival"], "qty")
    price_unit_default = (
        options.price_unit if options.price_unit != "auto" else (header_price_unit or "quintal")
    )
    qty_unit_default = (
        options.arrival_unit if options.arrival_unit != "auto" else (header_qty_unit or "quintal")
    )
    price_unit_source = (
        "option" if options.price_unit != "auto" else ("header" if header_price_unit else "assumed")
    )
    qty_unit_source = (
        "option" if options.arrival_unit != "auto" else ("header" if header_qty_unit else "assumed")
    )

    records: list[dict[str, Any]] = []
    unit_counts: Counter[tuple[str, str]] = Counter()
    today = date.today()

    for idx, row in raw.iterrows():
        line = int(idx) + 2  # header is line 1
        row_issues: list[Issue] = []

        commodity = match_crop(row[mapping["commodity"]])
        if not str(row[mapping["commodity"]]).strip():
            row_issues.append(Issue(line, "commodity", "missing_value"))
        elif commodity is None:
            row_issues.append(
                Issue(line, "commodity", "unsupported_commodity", str(row[mapping["commodity"]])[:60])
            )

        market = match_market(row[mapping["market"]])
        if not str(row[mapping["market"]]).strip():
            row_issues.append(Issue(line, "market", "missing_value"))
        elif market is None:
            row_issues.append(Issue(line, "market", "unsupported_market", str(row[mapping["market"]])[:60]))

        raw_date = row[mapping["date"]]
        d = _to_date(raw_date)
        if not str(raw_date).strip():
            row_issues.append(Issue(line, "date", "missing_value"))
        elif d is None:
            row_issues.append(Issue(line, "date", "invalid_date", str(raw_date)[:40]))
        elif d > today:
            row_issues.append(Issue(line, "date", "future_date", str(raw_date)[:40]))

        p_unit = price_unit_default
        if "price_unit" in mapping:
            ru = _row_unit(row[mapping["price_unit"]])
            if str(row[mapping["price_unit"]]).strip() and ru is None:
                row_issues.append(
                    Issue(line, "price_unit", "unknown_unit", str(row[mapping["price_unit"]])[:20])
                )
            p_unit = ru or p_unit
        q_unit = qty_unit_default
        if "arrival_unit" in mapping:
            ru = _row_unit(row[mapping["arrival_unit"]])
            if str(row[mapping["arrival_unit"]]).strip() and ru is None:
                row_issues.append(
                    Issue(line, "arrival_unit", "unknown_unit", str(row[mapping["arrival_unit"]])[:20])
                )
            q_unit = ru or q_unit

        def price(fieldname: str, row=row, row_issues=row_issues, p_unit=p_unit, line=line) -> float | None:
            if fieldname not in mapping:
                return None
            val, present = _to_number(row[mapping[fieldname]])
            if present and val is None:
                row_issues.append(Issue(line, fieldname, "not_a_number", str(row[mapping[fieldname]])[:30]))
                return None
            if val is not None and val <= 0:
                row_issues.append(Issue(line, fieldname, "non_positive", str(row[mapping[fieldname]])[:30]))
                return None
            return None if val is None else val * PRICE_TO_PER_QTL[p_unit]

        _, modal_present = _to_number(row[mapping["modal_price"]])
        modal_missing = not modal_present
        modal = price("modal_price")
        if modal_missing and options.missing_price == "reject":
            row_issues.append(Issue(line, "modal_price", "missing_value"))
        min_p, max_p = price("min_price"), price("max_price")
        if min_p is not None and max_p is not None and min_p > max_p:
            row_issues.append(Issue(line, "min_price", "min_above_max", f"{min_p:g} > {max_p:g}"))

        arr_raw = row[mapping["arrival"]]
        arr_val, arr_present = _to_number(arr_raw)
        arrival: float | None = None
        if arr_present and arr_val is None:
            row_issues.append(Issue(line, "arrival", "not_a_number", str(arr_raw)[:30]))
        elif arr_val is not None and arr_val < 0:
            row_issues.append(Issue(line, "arrival", "negative_value", str(arr_raw)[:30]))
        elif arr_val is not None:
            arrival = arr_val * QTY_TO_QTL[q_unit]
        arrival_missing = not arr_present
        if arrival_missing and options.missing_arrival == "reject":
            row_issues.append(Issue(line, "arrival", "missing_value"))

        if any(i.severity == "error" for i in row_issues):
            issues.extend(row_issues)
            continue
        if modal is not None and min_p is not None and max_p is not None and not (min_p <= modal <= max_p):
            issues.append(Issue(line, "modal_price", "modal_outside_range", f"{modal:g}", "warning"))
        if p_unit != "quintal" and modal is not None:
            unit_counts[("price", p_unit)] += 1
        if q_unit != "quintal" and arrival is not None:
            unit_counts[("arrival", q_unit)] += 1
        records.append(
            {
                "line": line,
                "commodity": commodity,
                "market": market,
                "date": d,
                "modal_price": modal,
                "min_price": min_p,
                "max_price": max_p,
                "arrival_qtl": arrival,
                "price_imputed": False,
                "arrival_imputed": False,
                "_modal_missing": modal_missing,
                "_arrival_missing": arrival_missing,
            }
        )

    for (kind, unit), n in sorted(unit_counts.items()):
        factor = PRICE_TO_PER_QTL[unit] if kind == "price" else QTY_TO_QTL[unit]
        conversions.append(
            {"field": kind, "from_unit": unit, "to_unit": "quintal", "factor": factor, "rows": n}
        )

    df = (
        pd.DataFrame.from_records(records)
        if records
        else pd.DataFrame(
            columns=[
                "line",
                "commodity",
                "market",
                "date",
                "modal_price",
                "min_price",
                "max_price",
                "arrival_qtl",
                "price_imputed",
                "arrival_imputed",
                "_modal_missing",
                "_arrival_missing",
            ]
        )
    )

    # ---- duplicates --------------------------------------------------------------------------
    exact_dupes = conflicting_rows = 0
    if not df.empty:
        value_cols = ["modal_price", "min_price", "max_price", "arrival_qtl"]
        exact_mask = df.duplicated(subset=["commodity", "market", "date", *value_cols], keep="first")
        for line in df.loc[exact_mask, "line"]:
            issues.append(Issue(int(line), None, "exact_duplicate", None, "warning"))
        exact_dupes = int(exact_mask.sum())
        df = df.loc[~exact_mask]
        key_dupe = df.duplicated(subset=["commodity", "market", "date"], keep=False)
        if key_dupe.any():
            if options.duplicates == "reject":
                for line in df.loc[key_dupe, "line"]:
                    issues.append(Issue(int(line), None, "conflicting_duplicate"))
                conflicting_rows = int(key_dupe.sum())
                df = df.loc[~key_dupe]
            else:
                drop = df.duplicated(subset=["commodity", "market", "date"], keep="first")
                for line in df.loc[drop, "line"]:
                    issues.append(Issue(int(line), None, "conflicting_duplicate_dropped", None, "warning"))
                conflicting_rows = int(drop.sum())
                df = df.loc[~drop]

    # ---- missing values (interpolation only when chosen, only between close neighbours) --------
    imputed_prices = imputed_arrivals = 0
    if not df.empty:
        df = df.sort_values(["commodity", "market", "date"]).reset_index(drop=True)
        parts = []
        for _, g in df.groupby(["commodity", "market"], sort=False):
            g = g.copy()
            if options.missing_price == "interpolate" and g["_modal_missing"].any():
                filled, ok = _interpolate(g, "modal_price")
                newly = g["_modal_missing"] & ok
                g.loc[newly, "modal_price"] = filled[newly]
                g.loc[newly, "price_imputed"] = True
                imputed_prices += int(newly.sum())
                for line in g.loc[g["_modal_missing"] & ~ok, "line"]:
                    issues.append(Issue(int(line), "modal_price", "cannot_interpolate"))
                g = g.loc[~(g["_modal_missing"] & ~ok)]
            if options.missing_arrival == "interpolate" and g["_arrival_missing"].any():
                filled, ok = _interpolate(g, "arrival_qtl")
                newly = g["_arrival_missing"] & ok
                g.loc[newly, "arrival_qtl"] = filled[newly]
                g.loc[newly, "arrival_imputed"] = True
                imputed_arrivals += int(newly.sum())
            parts.append(g)
        df = pd.concat(parts, ignore_index=True) if parts else df

    # ---- outlier warnings (never modified) -----------------------------------------------------
    if not df.empty:
        for _, g in df.groupby(["commodity", "market"]):
            med = g["modal_price"].median()
            if med and med > 0:
                odd = g[(g["modal_price"] > med * 5) | (g["modal_price"] < med / 5)]
                for _, r in odd.iterrows():
                    issues.append(
                        Issue(
                            int(r["line"]),
                            "modal_price",
                            "possible_outlier",
                            f"{r['modal_price']:g}",
                            "warning",
                        )
                    )

    missing_arrivals = int(df["arrival_qtl"].isna().sum()) if not df.empty else 0
    errors = [i for i in issues if i.severity == "error"]
    rejected_lines = {i.line for i in errors if i.line is not None}
    by_code = Counter(i.code for i in issues)
    cleaned = df.drop(columns=["_modal_missing", "_arrival_missing"], errors="ignore")

    report: dict[str, Any] = {
        "total_rows": int(len(raw)),
        "accepted_rows": int(len(cleaned)),
        "rejected_rows": len(rejected_lines),
        "exact_duplicates_removed": exact_dupes,
        "conflicting_duplicates": conflicting_rows,
        "imputed_prices": imputed_prices,
        "imputed_arrivals": imputed_arrivals,
        "missing_arrivals": missing_arrivals,
        "warnings": sum(1 for i in issues if i.severity == "warning"),
        "column_mapping": mapping,
        "ignored_columns": unused,
        "units": {
            "price": {"unit": price_unit_default, "source": price_unit_source},
            "arrival": {"unit": qty_unit_default, "source": qty_unit_source},
        },
        "conversions": conversions,
        "issue_counts": dict(by_code),
        "issues": [i.as_dict() for i in sorted(issues, key=lambda i: i.line or 0)[:ISSUE_LIST_LIMIT]],
        "issues_truncated": len(issues) > ISSUE_LIST_LIMIT,
        "options": options.__dict__,
        "commodities": sorted(cleaned["commodity"].unique().tolist()) if not cleaned.empty else [],
        "markets": sorted(cleaned["market"].unique().tolist()) if not cleaned.empty else [],
        "date_min": cleaned["date"].min().isoformat() if not cleaned.empty else None,
        "date_max": cleaned["date"].max().isoformat() if not cleaned.empty else None,
    }
    return IngestResult(cleaned=cleaned, report=report, issues=issues)


def _interpolate(g: pd.DataFrame, col: str) -> tuple[pd.Series, pd.Series]:
    """Time-based linear interpolation; a value is fillable only if both neighbours are ≤7 days away."""
    s = pd.Series(g[col].to_numpy(dtype=float), index=pd.to_datetime(g["date"]))
    filled = s.interpolate(method="time", limit_area="inside")
    known = s.notna()
    dates = pd.Series(s.index, index=s.index)
    prev_known = dates.where(known).ffill()
    next_known = dates.where(known).bfill()
    gap = (next_known - prev_known).dt.days
    ok = (
        filled.notna()
        & (gap <= MAX_INTERPOLATION_GAP_DAYS * 2)
        & ((dates - prev_known).dt.days <= MAX_INTERPOLATION_GAP_DAYS)
        & ((next_known - dates).dt.days <= MAX_INTERPOLATION_GAP_DAYS)
    )
    return pd.Series(filled.to_numpy(), index=g.index), pd.Series(ok.to_numpy(), index=g.index)


def cleaned_to_csv(df: pd.DataFrame) -> str:
    cols = [
        "commodity",
        "market",
        "date",
        "modal_price",
        "min_price",
        "max_price",
        "arrival_qtl",
        "price_imputed",
        "arrival_imputed",
    ]
    out = df[cols].rename(
        columns={
            "modal_price": "modal_price_rs_per_qtl",
            "min_price": "min_price_rs_per_qtl",
            "max_price": "max_price_rs_per_qtl",
            "arrival_qtl": "arrival_quantity_qtl",
        }
    )
    return out.to_csv(index=False, float_format="%.2f")
