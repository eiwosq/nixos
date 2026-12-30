#!/usr/bin/env python3
"""Run one Waybar instance and retarget it on Sway output hotplug."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from typing import Any

from tray_state import load_hidden, load_order


def sway_outputs() -> list[dict[str, Any]]:
    result = subprocess.run(
        ["swaymsg", "-t", "get_outputs", "-r"],
        capture_output=True, text=True, check=False, timeout=5,
    )
    if result.returncode:
        return []
    try:
        return json.loads(result.stdout)
    except ValueError:
        return []


def config_home() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))


def choose_output(
    outputs: list[dict[str, Any]],
    *,
    prefer_internal: bool = False,
) -> str | None:
    active = [item for item in outputs if item.get("active") and item.get("name")]
    if not active:
        return None

    identity_file = config_home() / "workstation" / "displays.json"
    try:
        config = json.loads(identity_file.read_text(encoding="utf-8"))
    except FileNotFoundError:
        config = {}
    except (OSError, ValueError, TypeError) as error:
        print(f"Waybar: cannot read display identity: {error}", file=sys.stderr)
        return None

    main = config.get("main")
    if isinstance(main, dict) and "kind" not in main:
        keys = ("make", "model", "serial")
        wanted = {key: str(main.get(key, "")).strip() for key in keys}
        if all(wanted.values()):
            matches = [
                item for item in active
                if all(str(item.get(key, "")).strip() == wanted[key] for key in keys)
            ]
            return str(matches[0]["name"]) if len(matches) == 1 else None
        print("Waybar: saved legacy EDID identity is incomplete; refusing fallback", file=sys.stderr)
        return None

    if isinstance(main, dict):
        kind = main.get("kind")
        if kind == "connector":
            matches = [item for item in active if item.get("name") == main.get("connector")]
        elif kind == "edid":
            identity = main.get("identity") or {}
            keys = ("make", "model", "serial")
            wanted = {key: str(identity.get(key, "")).strip() for key in keys}
            if not all(wanted.values()):
                print("Waybar: saved EDID identity is incomplete; refusing fallback", file=sys.stderr)
                return None
            matches = [
                item for item in active
                if all(str(item.get(key, "")).strip() == wanted[key] for key in keys)
            ]
        else:
            print("Waybar: unsupported saved main-output selection", file=sys.stderr)
            return None
        if len(matches) == 1:
            return str(matches[0]["name"])
        print(
            f"Waybar: configured main output is unavailable or ambiguous "
            f"({len(matches)} active matches); keeping the panel off",
            file=sys.stderr,
        )
        return None

    # Bootstrap prefers the built-in laptop panel on its first run. The
    # Workstation profile retains the original deterministic alphabetical
    # fallback unless a main output has been explicitly selected.
    candidates = active
    if prefer_internal:
        internal = [
            item for item in active
            if str(item["name"]).upper().startswith(("EDP", "LVDS", "DSI"))
        ]
        if internal:
            candidates = internal
    return str(sorted(candidates, key=lambda item: str(item["name"]))[0]["name"])


def main() -> int:
    base_config = config_home() / "waybar" / "config"
    style = config_home() / "waybar" / "style.css"
    runtime_root = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    runtime = runtime_root / "workstation-waybar"
    runtime.mkdir(mode=0o700, parents=True, exist_ok=True)
    runtime_config = runtime / "config.json"
    output_state = runtime / "output.json"

    events = subprocess.Popen(
        ["swaymsg", "-m", "-t", "subscribe", '["output"]'],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        text=True, bufsize=1,
    )
    changed = threading.Event()

    def listen() -> None:
        assert events.stdout is not None
        for _line in events.stdout:
            changed.set()
        changed.set()

    threading.Thread(target=listen, daemon=True).start()
    child: subprocess.Popen | None = None
    active_output: str | None = None

    try:
        while True:
            outputs = sway_outputs()
            selected = choose_output(
                outputs,
                prefer_internal=os.environ.get("WORKSTATION_WAYBAR_PREFER_INTERNAL") == "1",
            )
            if selected is None:
                if child is not None and child.poll() is None:
                    child.terminate()
                    child.wait(timeout=5)
                child = None
                active_output = None
                output_state.unlink(missing_ok=True)
                time.sleep(2)
                continue

            if child is None or child.poll() is not None or selected != active_output or changed.is_set():
                changed.clear()
                if child is not None and child.poll() is None:
                    child.terminate()
                    try:
                        child.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait(timeout=2)
                raw = json.loads(base_config.read_text(encoding="utf-8"))
                bars = raw if isinstance(raw, list) else [raw]
                output_info = next(
                    (item for item in outputs if item.get("active") and item.get("name") == selected),
                    {},
                )
                output_rect = output_info.get("rect") or {}
                output_payload = {
                    "name": selected,
                    "rect": {
                        "x": int(output_rect.get("x", 0)),
                        "y": int(output_rect.get("y", 0)),
                        "width": int(output_rect.get("width", 0)),
                        "height": int(output_rect.get("height", 0)),
                    },
                }
                temporary_output = output_state.with_suffix(".tmp")
                temporary_output.write_text(json.dumps(output_payload), encoding="utf-8")
                os.replace(temporary_output, output_state)
                for bar in bars:
                    bar["output"] = selected
                    if (
                        isinstance(bar.get("tray"), dict)
                        and os.environ.get("WORKSTATION_WAYBAR_SKIP_TRAY_STATE") != "1"
                    ):
                        hidden_items = sorted(load_hidden())
                        ordered_items = load_order()
                        orders = {
                            item: -10000 + index
                            for index, item in enumerate(ordered_items)
                            if item
                        }
                        bar["tray"]["ignore-list"] = hidden_items
                        bar["tray"]["orders"] = orders
                temporary = runtime_config.with_suffix(".tmp")
                temporary.write_text(json.dumps(bars, ensure_ascii=False, indent=2), encoding="utf-8")
                os.replace(temporary, runtime_config)
                command = ["waybar", "--config", str(runtime_config)]
                if style.is_file():
                    command.extend(["--style", str(style)])
                child = subprocess.Popen(command)
                active_output = selected
            time.sleep(0.5)
    except KeyboardInterrupt:
        return 0
    finally:
        if child is not None and child.poll() is None:
            child.terminate()
            child.wait(timeout=5)
        events.terminate()
        events.wait(timeout=2)


if __name__ == "__main__":
    raise SystemExit(main())
