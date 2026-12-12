"""Central crop master: seeding, lookup and name matching in all supported languages."""

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import CropMasterRow
from app.repositories import crops as crop_repo

SEED_FILE = Path(__file__).resolve().parents[2] / "data" / "crops.json"
LANGUAGES = ("en", "kn", "hi", "mr", "te", "ta", "ml")

_lock = Lock()
_cache: dict[str, Any] = {}


@lru_cache
def seed_data() -> dict[str, Any]:
    return json.loads(SEED_FILE.read_text(encoding="utf-8"))


def ensure_seeded(db: Session) -> int:
    """Insert seed crops that are not in the table yet, and add seed aliases (Agmarknet spellings)
    that an existing crop lacks. Never removes or changes anything edited in the database."""
    have = crop_repo.existing_ids(db)
    seed = {c["id"]: c for c in seed_data()["crops"]}
    added_alias = False
    for row in crop_repo.all_crops(db, active_only=False):
        extra = [a for a in seed.get(row.id, {}).get("aliases", []) if a not in (row.aliases or [])]
        if extra:
            row.aliases = [*(row.aliases or []), *extra]
            added_alias = True
    if added_alias:
        db.commit()
    new = [
        CropMasterRow(
            id=c["id"],
            category=c["category"],
            names=c["names"],
            aliases=c["aliases"],
            seasons=c["seasons"],
            shelf_life_days=c["shelf_life_days"],
            price_unit=c.get("price_unit", "quintal"),
        )
        for c in seed_data()["crops"]
        if c["id"] not in have
    ]
    if new:
        crop_repo.add_all(db, new)
    invalidate()
    return len(new)


def rematch_unmatched(db: Session) -> int:
    """Give stored records whose commodity was not recognised a crop, if it is recognised now
    (after new crops or aliases). Returns how many records were updated."""
    from sqlalchemy import select, update

    from app.db.models import MarketRecord

    names = db.scalars(select(MarketRecord.commodity).where(MarketRecord.crop_id.is_(None)).distinct()).all()
    changed = 0
    for name in names:
        cid = match(db, name)
        if cid:
            res = db.execute(
                update(MarketRecord)
                .where(MarketRecord.crop_id.is_(None), MarketRecord.commodity == name)
                .values(crop_id=cid)
            )
            changed += res.rowcount or 0
    if changed:
        db.commit()
    return changed


def invalidate() -> None:
    with _lock:
        _cache.clear()


def norm(text: object) -> str:
    """Case/spacing/punctuation-insensitive form; keeps Indic letters and combining marks."""
    t = unicodedata.normalize("NFC", str(text)).lower()
    t = re.sub(r"[()\[\]/,.\-_&+]", " ", t)
    return " ".join(t.split())


def _load(db: Session) -> dict[str, Any]:
    with _lock:
        if _cache:
            return _cache
    rows = crop_repo.all_crops(db)
    if not rows:
        ensure_seeded(db)
        rows = crop_repo.all_crops(db)
    crops = [
        {
            "id": r.id,
            "category": r.category,
            "names": dict(r.names or {}),
            "aliases": list(r.aliases or []),
            "seasons": list(r.seasons or []),
            "shelf_life_days": r.shelf_life_days,
            "price_unit": r.price_unit,
        }
        for r in rows
    ]
    exact: dict[str, str] = {}
    for c in crops:
        for n in (c["id"].replace("_", " "), *c["names"].values(), *c["aliases"]):
            exact.setdefault(norm(n), c["id"])
    # Longest aliases first so "green gram" wins over "gram".
    ordered = sorted(exact.items(), key=lambda kv: -len(kv[0]))
    data = {"crops": crops, "by_id": {c["id"]: c for c in crops}, "exact": exact, "ordered": ordered}
    with _lock:
        _cache.update(data)
    return data


def all_crops(db: Session) -> list[dict[str, Any]]:
    return _load(db)["crops"]


def get(db: Session, crop_id: str) -> dict[str, Any] | None:
    return _load(db)["by_id"].get(crop_id)


def match(db: Session, raw: object) -> str | None:
    """Map a reported commodity name (any supported language / Agmarknet spelling) to a crop id."""
    if raw is None:
        return None
    data = _load(db)
    key = norm(raw)
    if not key:
        return None
    if key in data["exact"]:
        return data["exact"][key]
    padded = f" {key} "
    for alias, cid in data["ordered"]:
        if len(alias) >= 3 and f" {alias} " in padded:
            return cid
    return None


def display_name(db: Session, crop_id: str, lang: str = "en") -> str:
    c = get(db, crop_id)
    if not c:
        return crop_id
    return c["names"].get(lang) or c["names"].get("en") or crop_id


def search(db: Session, q: str, limit: int = 8) -> list[dict[str, Any]]:
    """Prefix matches first, then substring matches, across every language and alias."""
    key = norm(q)
    if not key:
        return []
    scored: list[tuple[int, str, str]] = []
    for c in _load(db)["crops"]:
        best: tuple[int, str] | None = None
        for _lang, name in [*c["names"].items(), *(("alias", a) for a in c["aliases"])]:
            n = norm(name)
            score = 0 if n == key else 1 if n.startswith(key) else 2 if key in n else None
            if score is not None and (best is None or score < best[0]):
                best = (score, name)
        if best:
            scored.append((best[0], best[1], c["id"]))
    scored.sort(key=lambda s: (s[0], s[2]))
    by_id = _load(db)["by_id"]
    return [{**by_id[cid], "matched": matched} for _, matched, cid in scored[:limit]]
