"""Crops, markets and farmer locations the platform understands.

Ids are stable, lowercase identifiers used in the database, the API and the frontend translation files.
Aliases let the CSV importer recognise names as they appear in Agmarknet / eNAM exports.
Coordinates are approximate town centres (used only for straight-line distance estimates).
"""

from dataclasses import dataclass, field
from math import asin, cos, radians, sin, sqrt


@dataclass(frozen=True)
class Crop:
    id: str
    name: str
    aliases: tuple[str, ...]
    # Days a harvested lot can wait before losing quality — used for wastage-risk rules (configurable).
    default_shelf_life_days: int


@dataclass(frozen=True)
class Location:
    id: str
    name: str
    lat: float
    lon: float
    is_market: bool = False
    aliases: tuple[str, ...] = field(default_factory=tuple)
    # Default cold/dry storage available at the market yard, in quintals (assumption, configurable).
    default_storage_capacity_qtl: float = 0.0


CROPS: tuple[Crop, ...] = (
    Crop("tomato", "Tomato", ("tomato", "tomatoes", "tamatar", "tomato hybrid", "tomato local"), 7),
    Crop("onion", "Onion", ("onion", "onions", "big onion", "onion red", "red onion", "pyaz"), 60),
)

LOCATIONS: tuple[Location, ...] = (
    Location(
        "hubballi",
        "Hubballi",
        15.3647,
        75.1240,
        True,
        (
            "hubballi",
            "hubli",
            "hubli (amaragol)",
            "hubballi (amaragol)",
            "amaragol",
            "hubli apmc",
            "hubballi apmc",
        ),
        3000.0,
    ),
    Location(
        "bengaluru",
        "Bengaluru",
        12.9716,
        77.5946,
        True,
        (
            "bengaluru",
            "bangalore",
            "binny mill (f&v), bangalore",
            "binny mill",
            "kr market",
            "k.r. market",
            "bangalore apmc",
            "bengaluru apmc",
            "yeshwanthpur",
        ),
        8000.0,
    ),
    Location(
        "belagavi",
        "Belagavi",
        15.8497,
        74.4977,
        True,
        ("belagavi", "belgaum", "belgaum apmc", "belagavi apmc"),
        2500.0,
    ),
    Location("dharwad", "Dharwad", 15.4589, 75.0078),
    Location("haveri", "Haveri", 14.7951, 75.3991),
    Location("gadag", "Gadag", 15.4315, 75.6355),
    Location("davanagere", "Davanagere", 14.4644, 75.9218),
    Location("tumakuru", "Tumakuru", 13.3379, 77.1173),
    Location("kolar", "Kolar", 13.1362, 78.1292),
    Location("chikkaballapur", "Chikkaballapur", 13.4355, 77.7315),
)

CROP_IDS = tuple(c.id for c in CROPS)
MARKETS = tuple(loc for loc in LOCATIONS if loc.is_market)
MARKET_IDS = tuple(m.id for m in MARKETS)
LOCATION_IDS = tuple(loc.id for loc in LOCATIONS)

_CROP_BY_ID = {c.id: c for c in CROPS}
_LOC_BY_ID = {loc.id: loc for loc in LOCATIONS}


def _norm(text: str) -> str:
    return " ".join(str(text).strip().lower().replace("_", " ").split())


_CROP_ALIASES = {_norm(a): c.id for c in CROPS for a in (c.id, c.name, *c.aliases)}
_MARKET_ALIASES = {_norm(a): m.id for m in MARKETS for a in (m.id, m.name, *m.aliases)}


def match_crop(raw: object) -> str | None:
    if raw is None:
        return None
    key = _norm(str(raw))
    if key in _CROP_ALIASES:
        return _CROP_ALIASES[key]
    # "Tomato (Hybrid)", "Onion - Red": match on the first word.
    first = key.replace("(", " ").replace("-", " ").split()
    return _CROP_ALIASES.get(first[0]) if first else None


def match_market(raw: object) -> str | None:
    if raw is None:
        return None
    key = _norm(str(raw))
    if key in _MARKET_ALIASES:
        return _MARKET_ALIASES[key]
    for alias, market_id in _MARKET_ALIASES.items():
        if len(alias) >= 5 and alias in key:
            return market_id
    return None


def crop(crop_id: str) -> Crop:
    return _CROP_BY_ID[crop_id]


def location(location_id: str) -> Location:
    return _LOC_BY_ID[location_id]


def straight_line_km(a: str, b: str) -> float:
    """Great-circle distance between two catalogue locations, in km."""
    la, lb = location(a), location(b)
    p1, p2 = radians(la.lat), radians(lb.lat)
    dlat, dlon = p2 - p1, radians(lb.lon - la.lon)
    h = sin(dlat / 2) ** 2 + cos(p1) * cos(p2) * sin(dlon / 2) ** 2
    return 2 * 6371.0 * asin(sqrt(h))
