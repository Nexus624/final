"""Save the data.gov.in API key into backend/.env, then test the connection.

    python scripts/set_api_key.py

Pasting into a Windows Command Prompt often fails (Ctrl+V does nothing at a Python
prompt), so the key is read from the clipboard first: copy it on data.gov.in, then
press Enter. If the clipboard holds no key, it can be typed or right-click pasted.
The key is written only to backend/.env, which Git ignores; only its first and last four
characters are printed. Any existing DATA_GOV_IN_API_KEY line is replaced.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ENV = BACKEND / ".env"
EXAMPLE = BACKEND / ".env.example"
LINE = re.compile(r"^\s*#?\s*DATA_GOV_IN_API_KEY\s*=.*$", re.MULTILINE)


def save_key(key: str, env: Path = ENV) -> None:
    if not env.exists():
        env.write_text(EXAMPLE.read_text(encoding="utf-8") if EXAMPLE.exists() else "", encoding="utf-8")
    text = env.read_text(encoding="utf-8-sig")
    new_line = f"DATA_GOV_IN_API_KEY={key}"
    if LINE.search(text):
        # Replace the first occurrence and drop any later duplicates.
        first = True

        def repl(_m: re.Match) -> str:
            nonlocal first
            if first:
                first = False
                return new_line
            return ""

        text = LINE.sub(repl, text)
    else:
        text = text.rstrip("\n") + ("\n" if text else "") + new_line + "\n"
    env.write_text(text, encoding="utf-8")


KEY = re.compile(r"[A-Za-z0-9]{20,100}")


def extract_key(text: str | None) -> str | None:
    """Return the API key found in pasted text, or None.

    Accepts the bare key (with stray spaces, quotes or line breaks) or a whole
    data.gov.in sample URL / line containing ``api-key=<key>``.
    """
    if not text:
        return None
    m = re.search(r"api[-_ ]?key\s*[=:]\s*[\"']?([A-Za-z0-9]+)", text, re.IGNORECASE)
    candidate = m.group(1) if m else re.sub(r"[\s\"']", "", text)
    return candidate if KEY.fullmatch(candidate) else None


def read_clipboard() -> str | None:
    """Clipboard text on Windows (via PowerShell); None elsewhere or on failure."""
    if os.name != "nt":
        return None
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", "Get-Clipboard -Raw"],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout if out.returncode == 0 else None


def masked(key: str) -> str:
    return f"{key[:4]}{'*' * 8}{key[-4:]} ({len(key)} characters)"


def ask_key() -> str | None:
    print("1. On data.gov.in (My Account), select your API key and press Ctrl+C to copy it.")
    print("2. Come back to this window and press Enter.")
    input()
    key = extract_key(read_clipboard())
    if key:
        print(f"Key found in the clipboard: {masked(key)}")
        if input("Save this key? [Y/n] ").strip().lower() in ("", "y", "yes"):
            return key
    else:
        print("No API key found in the clipboard.")
    print("\nType the key here, or RIGHT-CLICK in this window to paste it, then press Enter:")
    return extract_key(input("API key: "))


def main() -> int:
    if len(sys.argv) > 1:
        key = extract_key(sys.argv[1])
    else:
        key = ask_key()
    if not key:
        print("That does not look like a data.gov.in key (20-100 letters and digits). Nothing was changed.")
        return 2
    save_key(key)
    print(f"Saved to {ENV}: {masked(key)}.")
    stray = BACKEND / ".env.txt"
    if stray.exists():
        print(f"Note: {stray} exists — Notepad may have saved your earlier edit there. It is not used.")
    print("\nTesting the connection to data.gov.in ...\n")
    return subprocess.call([sys.executable, str(BACKEND / "scripts" / "check_ogd.py")], cwd=BACKEND)


if __name__ == "__main__":
    raise SystemExit(main())
