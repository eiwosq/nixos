#!/usr/bin/env python3
"""Per-device hardware brightness status and controls for Wayland outputs."""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
import subprocess
import sys
from typing import Any


def run(*args: str, timeout: float = 4.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, check=False, timeout=timeout)


def clamp_percent(value: float) -> int:
    if not math.isfinite(value):
        raise ValueError("brightness must be finite")
    return max(1, min(100, round(value)))


def backlights() -> list[dict[str, Any]]:
    devices = []
    for path in sorted(Path("/sys/class/backlight").glob("*")):
        try:
            current = int((path / "brightness").read_text(encoding="ascii").strip())
            maximum = int((path / "max_brightness").read_text(encoding="ascii").strip())
            if maximum <= 0:
                continue
            devices.append({
                "kind": "backlight", "key": path.name, "label": path.name,
                "percent": clamp_percent(100 * current / maximum),
            })
        except (OSError, ValueError, ZeroDivisionError):
            continue
    return devices


def ddc_displays() -> list[dict[str, Any]]:
    try:
        detected = run("ddcutil", "detect", "--brief", timeout=6)
    except (OSError, subprocess.TimeoutExpired):
        return []
    if detected.returncode:
        return []
    numbers = []
    for line in detected.stdout.splitlines():
        match = re.match(r"^\s*Display\s+(\d+)\b", line)
        if match:
            numbers.append(int(match.group(1)))
    displays = []
    for number in numbers:
        try:
            result = run("ddcutil", "--display", str(number), "getvcp", "10", "--brief")
        except (OSError, subprocess.TimeoutExpired):
            continue
        match = re.search(r"\bVCP\s+10\s+C\s+(\d+)\s+(\d+)", result.stdout)
        if result.returncode != 0 or not match:
            continue
        current, maximum = map(int, match.groups())
        if maximum <= 0 or current < 0:
            continue
        displays.append({
            "kind": "ddc", "key": str(number), "label": f"DDC display {number}",
            "percent": clamp_percent(100 * current / maximum),
        })
    return displays


def devices() -> list[dict[str, Any]]:
    # Built-in laptop backlights and external DDC/CI monitors are separate controls.
    return backlights() + ddc_displays()


def apply(device: dict[str, Any], percent: int) -> bool:
    percent = clamp_percent(percent)
    if device["kind"] == "backlight":
        try:
            result = run("brightnessctl", "--device", device["key"], "set", f"{percent}%")
        except (OSError, subprocess.TimeoutExpired):
            return False
        return result.returncode == 0
    try:
        result = run("ddcutil", "--display", device["key"], "setvcp", "10", str(percent))
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def status() -> None:
    found = devices()
    if not found:
        emit = {"text": "", "tooltip": "No accessible hardware brightness controls"}
    else:
        first = found[0]
        percent = first["percent"]
        icon = "󰃞" if percent < 34 else "󰃟" if percent < 67 else "󰃠"
        label = f"{icon} {percent}%"
        tooltip = "; ".join(f"{item['label']}: {item['percent']}%" for item in found)
        emit = {"text": label, "tooltip": tooltip, "class": "normal"}
    print(json.dumps(emit, ensure_ascii=False))


def adjust(direction: str) -> None:
    found = devices()
    if not found:
        return
    if len(found) != 1:
        menu()
        return
    current = found[0]
    target = current["percent"] + (5 if direction == "up" else -5)
    if not apply(current, clamp_percent(target)):
        subprocess.run(
            ["notify-send", "Brightness", f"Could not adjust {current['label']}"],
            check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )


def menu() -> None:
    found = devices()
    if not found:
        subprocess.run(
            ["notify-send", "Brightness", "No accessible hardware brightness controls"],
            check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        return
    args = ["yad", "--form", "--title=Display brightness", "--separator=|"]
    for item in found:
        args.extend([
            "--field=" + item["label"] + ":SCL",
            f"{item['percent']}!0!100!5",
        ])
    args.extend(["--button=Apply:0", "--button=Cancel:1"])
    result = subprocess.run(args, capture_output=True, text=True, check=False, timeout=3600)
    if result.returncode != 0:
        return
    values = result.stdout.strip().split("|")
    latest = { (item["kind"], item["key"]): item for item in devices() }
    for item, raw in zip(found, values):
        try:
            percent = clamp_percent(float(raw))
        except (ValueError, OverflowError):
            continue
        current = latest.get((item["kind"], item["key"]))
        if current is not None and not apply(current, percent):
            subprocess.run(
                ["notify-send", "Brightness", f"Could not set {current['label']}"],
                check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["status", "menu", "up", "down"])
    args = parser.parse_args()
    if args.action == "status":
        status()
    elif args.action == "menu":
        menu()
    else:
        adjust(args.action)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
        print(f"workstation-brightness: {error}", file=sys.stderr)
        raise SystemExit(1)
