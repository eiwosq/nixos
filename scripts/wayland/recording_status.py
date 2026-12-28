#!/usr/bin/env python3
"""Waybar status reporting for the Sway screen recorder."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import time
from typing import Any

UNIT = "workstation-screen-record"


def format_duration(seconds: float) -> str:
    value = max(0, int(seconds))
    if value >= 360000:
        return "100h+"
    if value < 6000:
        return f"{value // 60:02}:{value % 60:02}"
    return f"{value // 3600:02}h{value // 60 % 60:02}"


def status_payload(active: bool, data: dict[str, Any] | None) -> dict[str, str]:
    if not active:
        return {
            "text": "● REC",
            "tooltip": "Click to start recording a region",
            "class": "idle",
        }
    if data is None:
        return {
            "text": "● …",
            "tooltip": "Preparing the recording session or selecting a region",
            "class": "starting",
        }

    countdown = data.get("countdown")
    if isinstance(countdown, int) and not isinstance(countdown, bool) and 1 <= countdown <= 3:
        return {
            "text": str(countdown),
            "tooltip": f"Recording starts in {countdown} second(s)",
            "class": "countdown",
        }

    try:
        elapsed = max(0.0, float(data.get("elapsed", 0)))
    except (TypeError, ValueError):
        elapsed = 0.0
    started = data.get("started")
    paused = bool(data.get("paused"))
    saving = bool(data.get("saving"))
    if started is not None and not paused and not saving:
        try:
            elapsed += max(0.0, time.monotonic() - float(started))
        except (TypeError, ValueError):
            pass

    display = format_duration(elapsed)
    if saving:
        return {
            "text": f"… {display}",
            "tooltip": "Finalizing and saving the recording",
            "class": "saving",
        }
    if paused:
        return {
            "text": f"Ⅱ {display}",
            "tooltip": "Recording paused; left-click to resume, right-click to save",
            "class": "paused",
        }
    return {
        "text": f"● {display}",
        "tooltip": "Recording; left-click to pause, right-click to save",
        "class": "recording",
    }


def main() -> int:
    try:
        result = subprocess.run(
            ["systemctl", "--user", "show", "--property=ActiveState", "--value", UNIT + ".service"],
            capture_output=True, text=True, check=False, timeout=3,
        )
        active = result.returncode == 0 and result.stdout.strip() in {
            "activating", "active", "deactivating"
        }
    except (OSError, subprocess.TimeoutExpired):
        active = False

    data = None
    if active:
        runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
        try:
            value = json.loads((runtime / f"{UNIT}.json").read_text(encoding="utf-8"))
            data = value if isinstance(value, dict) else None
        except (OSError, ValueError, TypeError):
            data = None
    print(json.dumps(status_payload(active, data), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
