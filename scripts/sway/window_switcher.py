#!/usr/bin/env python3
"""Cycle application windows on the output currently under the Wayland pointer."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from typing import Any, Iterable, Iterator

TRANSIENT_TYPES = {
    "dialog", "utility", "toolbar", "splash", "tooltip", "notification",
    "menu", "dropdown_menu", "popup_menu", "combo", "dnd",
}
POSITION_RE = re.compile(r"^\s*(-?\d+)\s+(-?\d+)\s*$")


def run(*args: str, timeout: float = 5.0) -> str:
    result = subprocess.run(args, capture_output=True, text=True, check=False, timeout=timeout)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or f"{args[0]} failed")
    return result.stdout.strip()


def pointer_position() -> tuple[int, int]:
    result = subprocess.run(
        ["wl-find-cursor", "-p"],
        capture_output=True,
        text=True,
        check=False,
        timeout=3,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "wl-find-cursor could not query the pointer")
    match = POSITION_RE.fullmatch(result.stdout)
    if not match:
        raise RuntimeError(f"Unexpected wl-find-cursor output: {result.stdout!r}")
    return int(match.group(1)), int(match.group(2))


def output_at_position(outputs: Iterable[dict[str, Any]], x: int, y: int) -> str:
    matches: list[str] = []
    for output in outputs:
        if not output.get("active") or not output.get("name"):
            continue
        rect = output.get("rect") or {}
        left = int(rect.get("x", 0))
        top = int(rect.get("y", 0))
        width = int(rect.get("width", 0))
        height = int(rect.get("height", 0))
        if width > 0 and height > 0 and left <= x < left + width and top <= y < top + height:
            matches.append(str(output["name"]))
    if not matches:
        raise RuntimeError(f"Pointer at ({x},{y}) is not inside an active output")
    if len(matches) != 1:
        raise RuntimeError(f"Pointer overlaps multiple outputs: {', '.join(matches)}")
    return matches[0]


def walk_focus_order(
    node: dict[str, Any],
    output: str | None = None,
) -> Iterator[tuple[str | None, dict[str, Any]]]:
    if node.get("type") == "output":
        output = node.get("name")
    yield output, node
    children = [
        child for child in node.get("nodes", []) + node.get("floating_nodes", [])
        if isinstance(child, dict)
    ]
    by_id = {child.get("id"): child for child in children}
    seen: set[int] = set()
    for child_id in node.get("focus", []) or []:
        child = by_id.get(child_id)
        if child is not None:
            seen.add(int(child_id))
            yield from walk_focus_order(child, output)
    for child in children:
        child_id = child.get("id")
        if child_id is not None and int(child_id) not in seen:
            yield from walk_focus_order(child, output)


def is_application_window(node: dict[str, Any]) -> bool:
    if node.get("type") != "con" or node.get("id") is None:
        return False
    properties = node.get("window_properties") or {}
    window_type = node.get("window_type") or properties.get("window_type")
    if isinstance(window_type, list):
        types = {str(item).lower() for item in window_type}
    elif window_type:
        types = {str(window_type).lower()}
    else:
        types = set()
    role = str(properties.get("role") or node.get("role") or "").lower()
    transient = (
        bool(types & TRANSIENT_TYPES)
        or bool(properties.get("transient_for") or node.get("transient_for"))
        or any(value in role for value in ("dialog", "popup", "pop-up", "tooltip", "notification"))
    )
    return not transient and bool(node.get("app_id") or properties.get("class"))


def application_windows(
    entries: Iterable[tuple[str | None, dict[str, Any]]],
    output_name: str,
) -> list[dict[str, Any]]:
    return [
        node for output, node in entries
        if output == output_name and is_application_window(node)
    ]


def next_window_id(
    container_ids: Iterable[int],
    current_id: int | None,
    direction: int = 1,
) -> int | None:
    if direction not in (-1, 1):
        raise ValueError("direction must be -1 or 1")
    ids = list(dict.fromkeys(int(item) for item in container_ids))
    if not ids:
        return None
    if current_id not in ids:
        return ids[0]
    if len(ids) < 2:
        return None
    index = ids.index(current_id)
    return ids[(index + direction) % len(ids)]


def switch(direction: int) -> int:
    x, y = pointer_position()
    outputs = json.loads(run("swaymsg", "-t", "get_outputs", "-r"))
    output_name = output_at_position(outputs, x, y)
    tree = json.loads(run("swaymsg", "-t", "get_tree", "-r"))
    entries = list(walk_focus_order(tree))
    candidates = application_windows(entries, output_name)
    ids = list(dict.fromkeys(int(node["id"]) for node in candidates))
    focused = next(
        (
            int(node["id"])
            for output, node in entries
            if output == output_name and node.get("focused") and is_application_window(node)
        ),
        None,
    )
    target = next_window_id(ids, focused, direction)
    if target is None:
        return 0
    run("swaymsg", "-q", f"[con_id={target}] focus")
    return 0


def main() -> int:
    try:
        return switch(-1 if "--backward" in sys.argv[1:] else 1)
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError, subprocess.TimeoutExpired) as error:
        print(f"window switcher: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
