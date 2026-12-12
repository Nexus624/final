"""Estimated road distances between the farmer and mandis.

Coordinates come only from real sources:
- a mandi's own coordinates when the market catalogue has them (approximate town centre), or
- the centre of the mandi's district: the median latitude/longitude of the post offices listed for
  that district in the official India Pincode Directory (data.gov.in), or
- the farmer's device location (browser GPS), sent by the farmer.
Nothing is guessed: when no coordinates are found the distance is left for the farmer to enter.

Road distance is ESTIMATED as straight-line distance x ROAD_FACTOR and is always labelled so.
"""

import logging
import math
from datetime import UTC, datetime, timedelta
from statistics import median
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import DistrictCentre, Mandi
from app.repositories import records as rec_repo
from app.services.market import regions
from app.services.market.sources.normalise import flat
from app.services.market.sources.ogd import OgdClient, SourceError

logger = logging.getLogger(__name__)

ROAD_FACTOR = 1.3  # typical ratio of road to straight-line distance; shown to the user
_MIN_OFFICES = 3
_OUTLIER_KM = 120.0  # post offices this far from the district median are treated as data errors
_RETRY_NOT_FOUND = timedelta(days=7)
# India's bounding box, to drop missing/garbled coordinates in the directory.
_LAT, _LON = (6.0, 37.6), (68.0, 97.6)


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    (lat1, lon1), (lat2, lon2) = a, b
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def _num(v: Any) -> float | None:
    try:
        x = float(str(v).strip())
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def centre_of(records: list[dict[str, Any]]) -> tuple[float, float, int] | None:
    """Robust centre of post-office coordinates: median, then drop far-away points, then median again."""
    pts = []
    for r in records:
        lat = _num(r.get("latitude") or r.get("lat"))
        lon = _num(r.get("longitude") or r.get("long") or r.get("lon"))
        if lat is not None and lon is not None and _LAT[0] <= lat <= _LAT[1] and _LON[0] <= lon <= _LON[1]:
            pts.append((lat, lon))
    if len(pts) < _MIN_OFFICES:
        return None
    m = (median(p[0] for p in pts), median(p[1] for p in pts))
    near = [p for p in pts if haversine_km(p, m) <= _OUTLIER_KM]
    if len(near) < _MIN_OFFICES:
        return None
    return median(p[0] for p in near), median(p[1] for p in near), len(near)


def _key(state: str, district: str) -> str:
    return f"{state.strip().lower()}|{district.strip().lower()}"


def district_centre(
    db: Session, settings: Settings, state: str, district: str, *, client: OgdClient | None = None
) -> tuple[float, float] | None:
    key = _key(state, district)
    row = db.get(DistrictCentre, key)
    now = datetime.now(UTC)
    if row is not None:
        fetched = row.fetched_at if row.fetched_at.tzinfo else row.fetched_at.replace(tzinfo=UTC)
        if row.lat is not None or now - fetched < _RETRY_NOT_FOUND:
            return (row.lat, row.lon) if row.lat is not None else None
    if client is None and not settings.ogd_configured:
        return None
    own = client is None
    c = client or OgdClient(settings)
    found: tuple[float, float, int] | None = None
    try:
        tried: set[tuple[str, str]] = set()
        for st, dist in (
            (state.upper(), district.upper()),
            (state.title(), district.title()),
            (state, district),
        ):
            if (st, dist) in tried:
                continue
            tried.add((st, dist))
            page = c.fetch_page(
                settings.ogd_pincode_resource_id,
                offset=0,
                limit=1000,
                filters={"statename": st, "district": dist},
            )
            found = centre_of([flat(r) for r in page.records])
            if found:
                break
    except SourceError as exc:  # network / quota problem: do not remember as "not found"
        logger.warning("district centre lookup failed for %s: %s", key, exc)
        return None
    finally:
        if own:
            c.close()
    if row is None:
        row = DistrictCentre(key=key, state=state, district=district)
        db.add(row)
    row.lat, row.lon = (found[0], found[1]) if found else (None, None)
    row.offices = found[2] if found else 0
    row.fetched_at = now
    db.commit()
    return (row.lat, row.lon) if found else None


def mandi_point(db: Session, settings: Settings, m: Mandi, client: OgdClient | None = None):
    if m.lat is not None and m.lon is not None:
        return (m.lat, m.lon), "mandi"
    state = m.state or (regions.state_name(m.state_code) if m.state_code else "")
    if state and m.district:
        c = district_centre(db, settings, state, m.district, client=client)
        if c:
            return c, "district_centre"
    return None, None


def distances(
    db: Session,
    settings: Settings,
    *,
    market_keys: list[str],
    origin_lat: float | None = None,
    origin_lon: float | None = None,
    origin_market_key: str | None = None,
    origin_state_code: str | None = None,
    origin_district: str | None = None,
    client: OgdClient | None = None,
) -> dict[str, Any]:
    origin: tuple[float, float] | None = None
    origin_basis: str | None = None
    origin_district_key: str | None = None
    if origin_lat is not None and origin_lon is not None:
        origin, origin_basis = (origin_lat, origin_lon), "device"
    elif origin_market_key:
        m = rec_repo.mandi(db, origin_market_key)
        if m is not None:
            origin, origin_basis = mandi_point(db, settings, m, client)
            origin_district_key = _key(m.state or "", m.district or "")
    if origin is None and origin_district and origin_state_code:
        name = regions.state_name(origin_state_code)
        if name:
            c = district_centre(db, settings, name, origin_district, client=client)
            if c:
                origin, origin_basis = c, "district_centre"
                origin_district_key = _key(name, origin_district)
    rows = []
    for key in market_keys:
        m = rec_repo.mandi(db, key)
        if origin is None or m is None:
            reason = "no_origin" if origin is None else "unknown_mandi"
            rows.append({"market_key": key, "available": False, "reason": reason})
            continue
        p, basis = mandi_point(db, settings, m, client)
        if p is None:
            rows.append({"market_key": key, "available": False, "reason": "no_coordinates"})
            continue
        straight = haversine_km(origin, p)
        same = origin_district_key == _key(m.state or "", m.district or "")
        if same and "district_centre" in (basis, origin_basis):
            # Both ends inside one district: a district centre cannot tell these apart.
            rows.append({"market_key": key, "available": False, "reason": "same_district"})
            continue
        rows.append(
            {
                "market_key": key,
                "available": True,
                "straight_km": round(straight, 1),
                "road_km_estimate": round(straight * ROAD_FACTOR),
                "basis": basis,
            }
        )
    return {
        "origin_found": origin is not None,
        "origin_basis": origin_basis,
        "road_factor": ROAD_FACTOR,
        "pincode_directory_configured": settings.ogd_configured,
        "markets": rows,
    }
