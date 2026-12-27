#!/usr/bin/env python3
"""Cycle application windows on the output containing the focused window.

Sway IPC exposes the focused container's output, but does not expose the
pointer coordinates. This intentionally uses the focused window's output as
the available fallback; it is not a claim that the pointer output is known.
"""

from __future__ import annotations

import json
import subprocess
import sys
from typing import Any, Iterator


def swaymsg(*args: str) -> str:
    result = subprocess.run(
        ["swaymsg", *args], capture_output=True, text=True, check=False, timeout=5
    )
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
    if node.get("app_id"):
        return True
    properties = node.get("window_properties") or {}
    return bool(properties.get("class"))


def switch(direction: int) -> int:
    tree = json.loads(swaymsg("-t", "get_tree", "-r"))
    entries = list(walk(tree))
    focused = next(
        ((output, node) for output, node in entries if node.get("focused") and is_application_window(node)),
        None,
    )
    if focused is None:
        return 0

    output_name, focused_node = focused
    candidates = [
        node for output, node in entries
        if output == output_name and is_application_window(node)
    ]
    ids = list(dict.fromkeys(int(node["id"]) for node in candidates))
    if len(ids) < 2:
        return 0
    current = int(focused_node["id"])
    try:
        index = ids.index(current)
    except ValueError:
        return 0
    target = ids[(index + direction) % len(ids)]
    swaymsg("-q", f"[con_id={target}] focus")
    return 0


def main() -> int:
    try:
        backwards = "--backward" in sys.argv[1:]
        return switch(-1 if backwards else 1)
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as error:
        print(f"window switcher: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
