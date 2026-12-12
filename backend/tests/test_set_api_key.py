"""The set-api-key helper: key extraction from pasted text and the .env rewrite."""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "set_api_key.py"
spec = importlib.util.spec_from_file_location("set_api_key", SCRIPT)
set_api_key = importlib.util.module_from_spec(spec)
spec.loader.exec_module(set_api_key)

KEY = "abc123DEF456ghi789JKL012mno345PQR678"


@pytest.mark.parametrize(
    "text",
    [
        KEY,
        f"  {KEY}\r\n",
        f'"{KEY}"',
        f"{KEY[:10]}\n{KEY[10:]}",
        f"https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070?api-key={KEY}&format=json",
        f"DATA_GOV_IN_API_KEY={KEY}",
        f"API Key: {KEY}",
    ],
)
def test_extract_key_accepts_pasted_forms(text):
    assert set_api_key.extract_key(text) == KEY


@pytest.mark.parametrize(
    "text", [None, "", "   ", "short", "not a key at all, just words", "9ef84268-d588-465a"]
)
def test_extract_key_rejects_non_keys(text):
    assert set_api_key.extract_key(text) is None


def test_clipboard_key_is_saved(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("APP_ENV=development\nDATA_GOV_IN_API_KEY=\n", encoding="utf-8")
    monkeypatch.setattr(set_api_key, "read_clipboard", lambda: f"{KEY}\r\n")
    answers = iter(["", "y"])
    monkeypatch.setattr("builtins.input", lambda *_: next(answers))
    key = set_api_key.ask_key()
    assert key == KEY
    set_api_key.save_key(key, env)
    assert env.read_text(encoding="utf-8") == f"APP_ENV=development\nDATA_GOV_IN_API_KEY={KEY}\n"


def test_falls_back_to_typed_key_when_clipboard_empty(monkeypatch, capsys):
    monkeypatch.setattr(set_api_key, "read_clipboard", lambda: "")
    answers = iter(["", f" {KEY} "])
    monkeypatch.setattr("builtins.input", lambda *_: next(answers))
    assert set_api_key.ask_key() == KEY
    out = capsys.readouterr().out
    assert "No API key found in the clipboard" in out
    assert KEY not in out


def test_declining_clipboard_key_asks_again(monkeypatch):
    other = "zzz999yyy888xxx777www666"
    monkeypatch.setattr(set_api_key, "read_clipboard", lambda: KEY)
    answers = iter(["", "n", other])
    monkeypatch.setattr("builtins.input", lambda *_: next(answers))
    assert set_api_key.ask_key() == other


def test_masked_never_shows_the_middle():
    shown = set_api_key.masked(KEY)
    assert KEY[4:-4] not in shown
    assert shown.startswith(KEY[:4]) and KEY[-4:] in shown
