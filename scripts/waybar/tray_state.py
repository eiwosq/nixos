"""Persistent identity, visibility and order for the Waybar status notifier tray."""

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


def _clean_strings(values: Any) -> list[str]:
    if not isinstance(values, list):
        return []
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        if not isinstance(value, str):
            continue
        item = value.strip()[:256]
        if item and item not in seen:
            seen.add(item)
            result.append(item)
    return result


def load_state() -> dict[str, Any]:
    try:
        data = json.loads(state_path().read_text(encoding="utf-8"))
        version = data.get("version")
        if version == 1:
            return {"version": 2, "hidden": _clean_strings(data.get("hidden")), "order": []}
        if version == 2:
            return {
                "version": 2,
                "hidden": _clean_strings(data.get("hidden")),
                "order": _clean_strings(data.get("order")),
            }
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return {"version": 2, "hidden": [], "order": []}


def save_state(hidden: set[str] | list[str], order: list[str]) -> None:
    path = state_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    payload = {
        "version": 2,
        "hidden": sorted(set(_clean_strings(list(hidden)))),
        "order": _clean_strings(order),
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


def load_hidden() -> set[str]:
    return set(load_state()["hidden"])


def load_order() -> list[str]:
    return list(load_state()["order"])


def save_hidden(values: set[str]) -> None:
    state = load_state()
    save_state(values, state["order"])


def set_visibility(key: str, visible: bool) -> None:
    normalized = str(key).strip()[:256]
    if not normalized:
        raise ValueError("tray item identity cannot be empty")
    state = load_state()
    hidden = set(state["hidden"])
    if visible:
        hidden.discard(normalized)
    else:
        hidden.add(normalized)
    save_state(hidden, state["order"])


def move_in_order(key: str, before: str | None = None) -> None:
    normalized = str(key).strip()[:256]
    if not normalized:
        raise ValueError("tray item identity cannot be empty")
    state = load_state()
    order = [item for item in state["order"] if item != normalized]
    if before is None:
        order.append(normalized)
    else:
        anchor = str(before).strip()[:256]
        if not anchor or anchor == normalized:
            return
        if anchor not in order:
            order.append(anchor)
        order.insert(order.index(anchor), normalized)
    save_state(set(state["hidden"]), order)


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
            stream.write(f"{count}\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def auto_hidden_path() -> Path:
    """Runtime file containing automatically overflowed IDs per Waybar output."""
    return overflow_count_path().with_name("auto-hidden.json")


def load_auto_hidden(output_name: str = "") -> set[str]:
    """Return automatic overflow IDs for one output, or the union for all outputs."""
    try:
        data = json.loads(auto_hidden_path().read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return set()
    if not isinstance(data, dict) or data.get("version") != 1:
        return set()
    outputs = data.get("outputs")
    if not isinstance(outputs, dict):
        return set()
    if output_name:
        return set(_clean_strings(outputs.get(output_name)))
    result: set[str] = set()
    for values in outputs.values():
        result.update(_clean_strings(values))
    return result
