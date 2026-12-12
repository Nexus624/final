"""SYNTHETIC test records for the market hub (data_kind='synthetic', always labelled in the UI).

Used for demonstrations and automated tests when no official data has been synced. Market
names are real mandis so the directory and map can be exercised, but every price and arrival
value is generated and must never be presented as reported data.
"""

from datetime import UTC, datetime, timedelta

import numpy as np
from sqlalchemy.orm import Session

from app.repositories import records as rec_repo
from app.services.market import crop_master, freshness
from app.services.market.sources import normalise

# (state, district, market)
MARKETS = [
    ("Karnataka", "Dharwad", "Hubli (Amaragol)"),
    ("Karnataka", "Bangalore", "Binny Mill (F&V), Bangalore"),
    ("Karnataka", "Kolar", "Kolar"),
    ("Maharashtra", "Nashik", "Lasalgaon"),
    ("Maharashtra", "Pune", "Pune"),
    ("Delhi", "Delhi", "Azadpur"),
    ("Telangana", "Hyderabad", "Bowenpally"),
    ("Tamil Nadu", "Chennai", "Koyambedu"),
    ("Madhya Pradesh", "Indore", "Indore"),
    ("Uttar Pradesh", "Agra", "Agra"),
]
# commodity -> (base ₹/qtl, base arrivals qtl/day, daily volatility, variety)
CROPS = {
    "Tomato": (1800, 900, 0.06, "Hybrid"),
    "Onion": (2200, 1500, 0.035, "Red"),
    "Potato": (1400, 1200, 0.025, "Local"),
    "Green Chilli": (3200, 250, 0.05, "Green Chilly"),
    "Wheat": (2450, 600, 0.01, "Dara"),
    "Arhar (Tur/Red Gram)(Whole)": (7800, 150, 0.012, "Local"),
}


def generate(db: Session, days: int = 240, seed: int = 7) -> dict:
    rng = np.random.default_rng(seed)
    end = freshness.today_ist() - timedelta(days=1)
    now = datetime.now(UTC)
    rows = []
    for mi, (state, district, market) in enumerate(MARKETS):
        for ci, (commodity, (price, arr, vol, variety)) in enumerate(CROPS.items()):
            if (mi + ci) % 4 == 3:  # not every mandi trades every crop
                continue
            p0 = price * (0.9 + 0.2 * rng.random())
            x = 0.0  # log deviation from the market's level; mean-reverting so prices stay plausible
            a_base = arr * (0.5 + rng.random())
            shock_day = int(rng.integers(5, 25)) if (mi + ci) % 3 == 0 else None
            for k in range(days):
                d = end - timedelta(days=days - 1 - k)
                if d.weekday() == 6 and rng.random() < 0.7:
                    continue  # many mandis are closed on Sundays
                season = 1 + 0.25 * np.sin(2 * np.pi * (d.timetuple().tm_yday / 365.0))
                a = a_base * season * (0.8 + 0.4 * rng.random())
                if shock_day is not None and days - k <= shock_day:
                    a *= 1.7 if (mi + ci) % 2 == 0 else 0.45
                x = 0.92 * x + float(rng.normal(0, vol))
                p = p0 * float(np.exp(x))
                pressure = (a / (a_base * season)) - 1
                modal = max(100.0, p * (1 - 0.35 * pressure))
                rows.append(
                    {
                        "state": state,
                        "district": district,
                        "market": market,
                        "commodity": commodity,
                        "variety": variety,
                        "grade": "FAQ",
                        "arrival_date": d.strftime("%d/%m/%Y"),
                        "min_price": round(modal * 0.85),
                        "max_price": round(modal * 1.12),
                        "modal_price": round(modal),
                        "arrivals_qtl": round(a, 1),
                    }
                )
    recs = []
    for raw in rows:
        r, _ = normalise.to_record(db, raw, source="synthetic", data_kind="synthetic", retrieved_at=now)
        if r:
            recs.append(r)
    ins, upd, dup = rec_repo.upsert(db, recs)
    rec_repo.refresh_mandis(db, {r["market_key"] for r in recs})
    from app.services.market.directory import attach_known_coordinates

    attach_known_coordinates(db)
    crop_master.invalidate()
    return {
        "inserted": ins,
        "updated": upd,
        "unchanged": dup,
        "markets": len(MARKETS),
        "data_kind": "synthetic",
    }
