"""Market directory helpers: known coordinates and PIN-code lookup."""

from typing import Any

from sqlalchemy.orm import Session

from app.core import catalog
from app.core.config import Settings
from app.core.errors import NotFoundError
from app.db.models import Mandi
from app.repositories import records as rec_repo
from app.services.market.sources.ogd import OgdClient, SourceError
from app.services.market.sync import SourceNotConfiguredError

_pin_cache: dict[str, dict[str, Any]] = {}


def attach_known_coordinates(db: Session) -> int:
    """Only markets whose location is already in the catalogue (approximate town centre) get coordinates."""
    n = 0
    for m in rec_repo.mandis(db, state_code="KA", limit=5000):
        if m.lat is not None:
            continue
        mid = catalog.match_market(m.name)
        if mid:
            loc = catalog.location(mid)
            m.lat, m.lon, m.coord_precision = loc.lat, loc.lon, "town_centre_approx"
            n += 1
    if n:
        db.commit()
    return n


def mandi_out(m: Mandi) -> dict[str, Any]:
    return {
        "key": m.key,
        "name": m.name,
        "district": m.district,
        "state": m.state,
        "state_code": m.state_code,
        "lat": m.lat,
        "lon": m.lon,
        "coord_precision": m.coord_precision,
        "first_reported": m.first_reported.isoformat() if m.first_reported else None,
        "last_reported": m.last_reported.isoformat() if m.last_reported else None,
        "record_count": m.record_count,
    }


def pincode_lookup(settings: Settings, pin: str) -> dict[str, Any]:
    if pin in _pin_cache:
        return _pin_cache[pin]
    if not settings.ogd_configured:
        raise SourceNotConfiguredError(
            "PIN code search needs DATA_GOV_IN_API_KEY (India Pincode Directory on data.gov.in)."
        )
    client = OgdClient(settings)
    try:
        page = client.fetch_page(
            settings.ogd_pincode_resource_id, offset=0, limit=50, filters={"pincode": pin}
        )
    except SourceError as exc:
        raise SourceNotConfiguredError(f"PIN code lookup failed: {exc}") from exc
    finally:
        client.close()
    from app.services.market.regions import state_code
    from app.services.market.sources.normalise import flat

    hits = [flat(r) for r in page.records]
    if not hits:
        raise NotFoundError("PIN code not found in the India Pincode Directory.", code="pincode_not_found")
    h = hits[0]
    district = str(h.get("district") or h.get("districtname") or "").strip()
    state = str(h.get("statename") or h.get("state") or "").strip()
    out = {
        "pincode": pin,
        "district": district.title(),
        "state": state.title(),
        "state_code": state_code(state),
        "offices": sorted({str(x.get("officename") or "").strip() for x in hits if x.get("officename")})[:10],
    }
    _pin_cache[pin] = out
    return out
