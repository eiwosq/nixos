"""Persistent identity and assignments for the Waybar status notifier tray."""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
from typing import Any


def state_path() -> Path:
    root = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
    return root / "workstation-panel" / "tray.json"


def item_key(properties: dict[str, Any], service_name: str = "") -> str:
    value = properties.get("Id")
    if isinstance(value, str) and value.strip():
        return value.strip()[:256]
    value = properties.get("Title")
    if isinstance(value, str) and value.strip():
        return value.strip()[:256]
    return str(service_name).strip()[:256]


def load_hidden() -> set[str]:
    try:
        data = json.loads(state_path().read_text(encoding="utf-8"))
        if data.get("version") != 1 or not isinstance(data.get("hidden"), list):
            return set()
        return {
            value.strip()[:256]
            for value in data["hidden"]
            if isinstance(value, str) and value.strip()
        }
    except (OSError, ValueError, TypeError, AttributeError):
        return set()


def save_hidden(values: set[str]) -> None:
    path = state_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    payload = {
        "version": 1,
        "hidden": sorted({str(value).strip()[:256] for value in values if str(value).strip()}),
    }
    fd, temporary_name = tempfile.mkstemp(prefix=".tray-", suffix=".tmp", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        os.chmod(path, 0o600)
    finally:
        temporary.unlink(missing_ok=True)
