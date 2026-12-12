"""Checks the official data.gov.in (Agmarknet) source from YOUR computer, with YOUR key.

Run from the backend folder:   .venv\\Scripts\\python.exe check_sources.py     (Windows)
                               .venv/bin/python check_sources.py               (macOS / Linux)

It reads DATA_GOV_IN_API_KEY from backend/.env (never printed), fetches ONE small page from
each price dataset and prints what came back. It does not write anything to the database.
"""

import sys

from app.core.config import get_settings
from app.services.market.sources.ogd import OgdClient, SourceError


def main() -> int:
    s = get_settings()
    if not s.ogd_configured:
        print("DATA_GOV_IN_API_KEY is not set in backend/.env")
        print("  1. Sign up at https://data.gov.in and copy the API key from 'My Account'.")
        print("  2. Open backend/.env in Notepad and add:  DATA_GOV_IN_API_KEY=your-key")
        return 1
    print("Key found (not shown). Contacting", s.data_gov_in_base_url)
    client = OgdClient(s)
    ok = True
    try:
        for label, rid in (
            ("Current daily prices", s.ogd_current_resource_id),
            ("Variety-wise daily prices", s.ogd_variety_resource_id),
        ):
            print(f"\n== {label} ({rid})")
            try:
                page = client.fetch_page(rid, offset=0, limit=5)
            except SourceError as exc:
                ok = False
                print("  FAILED:", exc)
                continue
            print(f"  ok: {page.total} records available, source updated {page.updated_at}")
            for r in page.records[:5]:
                print("   ", {k: r.get(k) for k in list(r)[:10]})
    finally:
        client.close()
    print(
        "\nAll good - press 'Refresh now' on the Data Sources page."
        if ok
        else "\nSend this output to Claude."
    )
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
