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


def overflow_count_path() -> Path:
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    return runtime / "workstation-waybar" / "overflow-count"


def load_overflow_count() -> int:
    try:
        value = int(overflow_count_path().read_text(encoding="ascii").strip())
        return max(0, value)
    except (OSError, ValueError):
        return 0


def save_overflow_count(count: int) -> None:
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise ValueError("overflow count must be a non-negative integer")

    path = overflow_count_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    fd, temporary_name = tempfile.mkstemp(
        prefix=".overflow-count-", suffix=".tmp", dir=path.parent
    )
    temporary = Path(temporary_name)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as stream:
            stream.write(f"{count}\\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
