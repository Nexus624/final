"""Start-up check used by start-windows.bat / start-mac-linux.sh.

Imports every library with compiled code one by one so a failure names the exact package
(for example when Windows Smart App Control blocks a DLL), then imports the app itself.
Run from the backend folder:  python check_install.py
"""

import importlib
import sys

PACKAGES = ["pydantic_core", "numpy", "pandas", "sqlalchemy"]
# Optional: if Windows blocks them, ARIMA / Random Forest are skipped and everything else works.
OPTIONAL = {"statsmodels.tsa.arima.model": "ARIMA", "sklearn.ensemble": "Random Forest"}


def main() -> int:
    failed = []
    for name in PACKAGES:
        try:
            importlib.import_module(name)
            print(f"  ok      {name}")
        except Exception as exc:  # noqa: BLE001 - report every failure, keep going
            failed.append(name)
            print(f"  FAILED  {name}: {exc}")
            if "Application Control" in str(exc) or "blocked" in str(exc).lower():
                print("          Windows security (Smart App Control) blocked a file from this package.")
    for name, model in OPTIONAL.items():
        try:
            importlib.import_module(name)
            print(f"  ok      {name}")
        except Exception as exc:  # noqa: BLE001
            print(f"  skipped {name}: {exc}")
            print(
                f"          The {model} prediction method will be marked as unavailable; the website still works."
            )
    if not failed:
        try:
            importlib.import_module("app.main")
            print("  ok      app")
        except Exception as exc:  # noqa: BLE001
            failed.append("app")
            print(f"  FAILED  app: {exc!r}")
    if failed:
        print("\nThe backend cannot start. Send the lines above to Claude.")
        return 1
    print("Backend check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
