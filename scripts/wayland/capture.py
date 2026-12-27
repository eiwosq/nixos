#!/usr/bin/env python3
"""Sway/Wayland screenshots with one-output region selection and Satty annotation."""

from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

GEOMETRY = re.compile(r"^\s*(-?\d+),(-?\d+)\s+(\d+)x(\d+)\s*$")


def run(*args: str, check: bool = True, timeout: int = 3600) -> subprocess.CompletedProcess:
    result = subprocess.run(args, capture_output=True, text=True, check=False, timeout=timeout)
    if check and result.returncode:
        raise RuntimeError(result.stderr.strip() or f"{args[0]} failed")
    return result


def outputs() -> list[dict[str, Any]]:
    data = json.loads(run("swaymsg", "-t", "get_outputs", "-r").stdout)
    return [item for item in data if item.get("active") and item.get("name")]


def main_output(items: list[dict[str, Any]]) -> dict[str, Any]:
    if not items:
        raise RuntimeError("Sway reports no active displays")
    identity_path = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "workstation/displays.json"
    try:
        wanted = json.loads(identity_path.read_text(encoding="utf-8")).get("main", {})
    except (OSError, ValueError, TypeError):
        wanted = {}
    keys = ("make", "model", "serial")
    if all(str(wanted.get(key, "")).strip() for key in keys):
        matches = [
            item for item in items
            if all(str(item.get(key, "")).strip() == str(wanted[key]).strip() for key in keys)
        ]
        if len(matches) == 1:
            return matches[0]
    return sorted(items, key=lambda item: str(item["name"]))[0]


def region() -> tuple[str, tuple[int, int, int, int]]:
    selected = run(
        "slurp", "-b", "#00000080", "-c", "#61AFEF", "-w", "2",
        "-f", "%x,%y %wx%h", check=False,
    )
    if selected.returncode:
        raise InterruptedError("selection cancelled")
    match = GEOMETRY.fullmatch(selected.stdout.strip())
    if not match:
        raise ValueError("slurp returned an invalid rectangle")
    x, y, width, height = map(int, match.groups())
    if min(width, height) < 2:
        raise ValueError("selected area is too small")
    active = outputs()
    matches = []
    for output in active:
        rect = output.get("rect") or {}
        left, top = int(rect.get("x", 0)), int(rect.get("y", 0))
        right = left + int(rect.get("width", 0))
        bottom = top + int(rect.get("height", 0))
        if x >= left and y >= top and x + width <= right and y + height <= bottom:
            matches.append(output)
    if len(matches) != 1:
        raise ValueError("the selection must stay inside exactly one connected display")
    geometry = f"{x},{y} {width}x{height}"
    return geometry, (x, y, width, height)


def save_path() -> Path:
    directory = Path.home() / "Pictures" / "Screenshots"
    directory.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    target = directory / f"screenshot-{stamp}.png"
    counter = 1
    while target.exists():
        target = directory / f"screenshot-{stamp}-{counter}.png"
        counter += 1
    return target


def notify(title: str, message: str) -> None:
    subprocess.run(
        ["notify-send", title, message],
        check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def annotated_region(geometry: str) -> None:
    target = save_path()
    capture = subprocess.Popen(
        ["grim", "-g", geometry, "-t", "ppm", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    if capture.stdout is None:
        raise RuntimeError("grim did not provide screenshot data")
    try:
        annotation = subprocess.run(
            [
                "satty", "--filename", "-", "--fullscreen",
                "--output-filename", str(target), "--copy-command", "wl-copy",
                "--save-after-copy", "--actions-on-enter", "save-to-clipboard",
                "--actions-on-escape", "exit", "--early-exit", "all",
                "--disable-notifications",
            ],
            stdin=capture.stdout, capture_output=True, text=True,
            check=False, timeout=3600,
        )
    finally:
        capture.stdout.close()
    capture_error = capture.stderr.read().decode(errors="replace") if capture.stderr else ""
    capture_return = capture.wait(timeout=30)
    if capture_return:
        target.unlink(missing_ok=True)
        raise RuntimeError(capture_error.strip() or "grim failed to capture the selected region")
    if annotation.returncode:
        target.unlink(missing_ok=True)
        raise RuntimeError(annotation.stderr.strip() or "satty annotation failed")
    if target.is_file() and target.stat().st_size > 0:
        notify("Screenshot saved", str(target))


def screenshot(mode: str) -> None:
    if mode in {"region", "clipboard"}:
        geometry, _ = region()
        annotated_region(geometry)
        return

    target = save_path()
    if mode == "screen":
        output = main_output(outputs())
        result = run("grim", "-o", str(output["name"]), str(target))
    elif mode == "window":
        tree = json.loads(run("swaymsg", "-t", "get_tree", "-r").stdout)
        focused = next((node for node in walk(tree) if node.get("focused")), None)
        if not focused or not focused.get("rect"):
            raise RuntimeError("no focused window rectangle")
        rect = focused["rect"]
        geometry = f"{rect['x']},{rect['y']} {rect['width']}x{rect['height']}"
        result = run("grim", "-g", geometry, str(target))
    else:
        raise ValueError("unknown screenshot mode")
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "grim failed")
    notify("Screenshot saved", str(target))


def walk(node: dict[str, Any]):
    yield node
    for child in node.get("nodes", []) + node.get("floating_nodes", []):
        if isinstance(child, dict):
            yield from walk(child)


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "region"
    screenshot(mode)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except InterruptedError:
        raise SystemExit(0)
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"workstation-capture: {error}", file=sys.stderr)
        raise SystemExit(1)
