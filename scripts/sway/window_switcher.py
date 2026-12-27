#!/usr/bin/env python3
"""Cycle application windows on the output containing the focused window.

Sway IPC does not expose pointer coordinates in GET_SEATS or GET_TREE. Until a
separate, compositor-supported pointer-position source is selected, this uses
the focused application's output as an explicit fallback.
"""

from __future__ import annotations

import json
import subprocess
import sys
from typing import Any, Iterable, Iterator

TRANSIENT_TYPES = {
    "dialog", "utility", "toolbar", "splash", "tooltip", "notification",
    "menu", "dropdown_menu", "popup_menu", "combo", "dnd",
}


def swaymsg(*args: str) -> str:
    result = subprocess.run(["swaymsg", *args], capture_output=True, text=True, check=False, timeout=5)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "swaymsg failed")
    return result.stdout.strip()


def walk(node: dict[str, Any], output: str | None = None) -> Iterator[tuple[str | None, dict[str, Any]]]:
    if node.get("type") == "output":
        output = node.get("name")
    yield output, node
    for child in node.get("nodes", []) + node.get("floating_nodes", []):
        if isinstance(child, dict):
            yield from walk(child, output)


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


def application_windows(entries: Iterable[tuple[str | None, dict[str, Any]]], output_name: str) -> list[dict[str, Any]]:
    return [node for output, node in entries if output == output_name and is_application_window(node)]


def next_window_id(container_ids: Iterable[int], current_id: int, direction: int = 1) -> int | None:
    if direction not in (-1, 1):
        raise ValueError("direction must be -1 or 1")
    ids = list(dict.fromkeys(int(item) for item in container_ids))
    if current_id not in ids or len(ids) < 2:
        return None
    index = ids.index(current_id)
    return ids[(index + direction) % len(ids)]


def switch(direction: int) -> int:
    tree = json.loads(swaymsg("-t", "get_tree", "-r"))
    entries = list(walk(tree))
    focused = next(
        ((output, node) for output, node in entries
         if node.get("focused") and is_application_window(node)),
        None,
    )
    if focused is None:
        return 0
    output_name, focused_node = focused
    candidates = application_windows(entries, str(output_name))
    ids = list(dict.fromkeys(int(node["id"]) for node in candidates))
    target = next_window_id(ids, int(focused_node["id"]), direction)
    if target is None:
        return 0
    swaymsg("-q", f"[con_id={target}] focus")
    return 0


def main() -> int:
    try:
        return switch(-1 if "--backward" in sys.argv[1:] else 1)
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as error:
        print(f"window switcher: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
