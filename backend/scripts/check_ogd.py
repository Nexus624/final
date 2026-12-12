"""Test the official data.gov.in (Agmarknet) connection. Reads only; saves nothing.

Run from the backend folder (with the virtual environment active):
    python scripts/check_ogd.py
    python scripts/check_ogd.py --resource 35985678-0d79-46b4-9ed6-6f13308a1d24 --limit 5

It uses DATA_GOV_IN_API_KEY from backend/.env and prints the real HTTP status, the
API's own error message if there is one, the fields the resource returns, a few records,
and how each record maps to the fields this app stores. The key itself is never printed.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402

from app.core.config import get_settings  # noqa: E402

REQUIRED = (
    "commodity",
    "variety",
    "state",
    "district",
    "market",
    "arrivaldate",
    "minprice",
    "maxprice",
    "modalprice",
)


def main() -> int:
    s = get_settings()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--resource", default=s.ogd_current_resource_id, help="data.gov.in resource id")
    ap.add_argument("--limit", type=int, default=10, help="records to request (1-100)")
    ap.add_argument("--offset", type=int, default=0)
    args = ap.parse_args()

    if s.data_gov_in_api_key is None:
        print("NOT CONFIGURED: DATA_GOV_IN_API_KEY is empty. Put it in backend/.env and run again.")
        return 2
    key = s.data_gov_in_api_key.get_secret_value().strip()
    print(f"API key     : configured ({len(key)} characters, ends ...{key[-4:]})")
    url = f"{s.data_gov_in_base_url.rstrip('/')}/{args.resource}"
    print(f"Endpoint    : {url}")
    params = {"api-key": key, "format": "json", "offset": args.offset, "limit": max(1, min(args.limit, 100))}
    print(f"Parameters  : format=json offset={params['offset']} limit={params['limit']}")

    try:
        resp = httpx.get(url, params=params, timeout=s.ogd_timeout_seconds, follow_redirects=True)
    except httpx.HTTPError as exc:
        print(f"RESULT      : NETWORK ERROR — {type(exc).__name__}: {exc}")
        print(
            "              The request did not reach data.gov.in (no internet, firewall, or the site is down)."
        )
        return 1

    print(f"HTTP status : {resp.status_code}")
    print(f"Content type: {resp.headers.get('content-type', '-')}")
    try:
        body = resp.json()
    except ValueError:
        print("RESULT      : the response is not JSON. First 500 characters:")
        print(resp.text[:500])
        return 1

    if not isinstance(body, dict):
        print(f"RESULT      : unexpected JSON ({type(body).__name__}).")
        return 1
    meta = {k: v for k, v in body.items() if k not in ("records", "field")}
    print("Response    :", json.dumps(meta, ensure_ascii=False, default=str)[:800])
    records = body.get("records")
    if resp.status_code >= 400 or not isinstance(records, list):
        print(
            "RESULT      : FAILED — data.gov.in returned an error (exact message above). Nothing was saved."
        )
        return 1

    fields = [f.get("id") or f.get("name") for f in body.get("field", []) if isinstance(f, dict)]
    print(f"Fields      : {fields}")
    print(f"Total rows  : {body.get('total')}  (this page: {len(records)})")
    if not records:
        print("RESULT      : CONNECTED, but the resource returned 0 records for this request.")
        return 0

    from app.services.market.sources.normalise import flat

    present = set(flat(records[0]))
    missing = [k for k in REQUIRED if k not in present]
    print(f"Field check : {'all 9 required fields present' if not missing else 'MISSING ' + str(missing)}")

    mapped, rejected = _map(records)
    for i, r in enumerate(records[:3], 1):
        print(f"\nRecord {i} (as returned):")
        print("  " + json.dumps(r, ensure_ascii=False))
    if mapped:
        print("\nMapped to the app's fields (first record):")
        for k in (
            "commodity",
            "crop_id",
            "variety",
            "state",
            "state_code",
            "district",
            "market",
            "arrival_date",
            "min_price",
            "max_price",
            "modal_price",
        ):
            print(f"  {k:13}: {mapped[0].get(k)}")
    if mapped or rejected:
        print(f"\nMapping     : {len(mapped)} usable, {len(rejected)} rejected {sorted(set(rejected)) or ''}")
    print("\nRESULT      : CONNECTED — real records received. Nothing was saved by this check.")
    print("              Start the app and press 'Refresh now' on Data Sources to store them.")
    return 0


def _map(records: list[dict]) -> tuple[list[dict], list[str]]:
    """Run the app's own normaliser inside a transaction that is rolled back."""
    try:
        from sqlalchemy.orm import sessionmaker

        from app.core.config import get_settings as gs
        from app.db.session import get_engine
        from app.services.market import crop_master
        from app.services.market.sources.normalise import to_record

        with sessionmaker(bind=get_engine(gs()))() as db:
            crop_master.ensure_seeded(db)
            out, bad = [], []
            for row in records:
                rec, why = to_record(db, row, source="ogd_current")
                (out.append(rec) if rec else bad.append(why or "unknown"))
            db.rollback()
            return out, bad
    except Exception as exc:  # the connection test still stands without the database
        print(f"(Field mapping skipped: {type(exc).__name__}: {exc})")
        return [], []


if __name__ == "__main__":
    raise SystemExit(main())
