"""States and Union Territories, and normalisation of the state names used by sources."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.services.market.crop_master import norm

REGIONS_FILE = Path(__file__).resolve().parents[2] / "data" / "regions.json"


@lru_cache
def regions() -> list[dict[str, Any]]:
    return json.loads(REGIONS_FILE.read_text(encoding="utf-8"))["regions"]


@lru_cache
def _aliases() -> dict[str, str]:
    out: dict[str, str] = {}
    for r in regions():
        for n in (r["name"], r["code"], *r["aliases"]):
            out[norm(n)] = r["code"]
    return out


def state_code(raw: object) -> str | None:
    return _aliases().get(norm(raw)) if raw is not None else None


def region(code: str) -> dict[str, Any] | None:
    return next((r for r in regions() if r["code"] == code), None)


def state_name(code: str | None, fallback: str = "") -> str:
    r = region(code) if code else None
    return r["name"] if r else fallback
