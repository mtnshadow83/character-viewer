"""Tavola dock integration — file-based IPC for Compendium suite."""

import json
from pathlib import Path

STATE_DIR = Path.home() / "dev" / "tavola" / "state"


def report_state(app_id: str, display_name: str, state: str, hwnd: int):
    """Write app state JSON for Tavola dock to read."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    state_file = STATE_DIR / f"{app_id}.json"
    data = {
        "app_id": app_id,
        "display_name": display_name,
        "state": state,
        "hwnd": hwnd,
    }
    state_file.write_text(json.dumps(data), encoding="utf-8")


def clear_state(app_id: str):
    """Remove app state file on close."""
    state_file = STATE_DIR / f"{app_id}.json"
    if state_file.exists():
        state_file.unlink()
