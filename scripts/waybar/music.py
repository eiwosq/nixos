#!/usr/bin/env python3
"""Persistent Waybar music widget with an explicit no-track state."""

from __future__ import annotations

import json
import subprocess
import unicodedata


PLAYING_ICON = "󰏤"
PAUSED_ICON = "Ⅱ"
EMPTY_ICON = "󰝚"


def run_player(*args: str, timeout: float = 1.5) -> str:
    result = subprocess.run(
        ["playerctl", *args],
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def cell_width(character: str) -> int:
    if unicodedata.combining(character):
        return 0
    return 2 if unicodedata.east_asian_width(character) in {"F", "W"} else 1


def truncate_cells(value: str, width: int) -> str:
    if width <= 0:
        return ""
    measured = 0
    result: list[str] = []
    for character in value:
        size = cell_width(character)
        if measured + size > width:
            while result and measured + 1 > width:
                removed = result.pop()
                measured -= cell_width(removed)
            result.append("…")
            break
        result.append(character)
        measured += size
    return "".join(result)


def choose_player(records: list[dict[str, str]]) -> dict[str, str] | None:
    valid = [
        item for item in records
        if item.get("status", "").lower() in {"playing", "paused"}
        and item.get("title", "").strip()
    ]
    if not valid:
        return None
    return next(
        (item for item in valid if item.get("status", "").lower() == "playing"),
        valid[0],
    )


def read_players() -> list[dict[str, str]]:
    names = [item for item in run_player("--list-all").splitlines() if item.strip()]
    records: list[dict[str, str]] = []
    for name in names:
        status = run_player("--player", name, "status").lower()
        if status not in {"playing", "paused", "stopped"}:
            continue
        records.append({
            "player": name,
            "status": status,
            "title": run_player("--player", name, "metadata", "--format", "{{title}}"),
            "artist": run_player("--player", name, "metadata", "--format", "{{artist}}"),
            "album": run_player("--player", name, "metadata", "--format", "{{album}}"),
        })
    return records


def payload(records: list[dict[str, str]]) -> dict[str, str]:
    current = choose_player(records)
    if current is None:
        return {
            "text": f"{EMPTY_ICON} No track",
            "tooltip": "No active MPRIS track",
            "class": "stopped",
        }

    status = current["status"].lower()
    icon = PLAYING_ICON if status == "playing" else PAUSED_ICON
    title = current["title"].strip()
    artist = current["artist"].strip()
    album = current["album"].strip()
    details = [part for part in (artist, title, album) if part]
    tooltip = f"{current['player']} ({status}): " + " — ".join(details)
    return {
        "text": f"{icon} {truncate_cells(title, 12)}",
        "tooltip": tooltip,
        "class": status,
    }


def main() -> int:
    try:
        result = payload(read_players())
    except (OSError, subprocess.TimeoutExpired):
        result = {
            "text": f"{EMPTY_ICON} No track",
            "tooltip": "MPRIS status is unavailable",
            "class": "stopped",
        }
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
