#!/usr/bin/env python3
"""Inspect and configure physical outputs in a running Sway session."""

from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any

VERSION = 1
IDENTITY_KEYS = ("make", "model", "serial")
UNKNOWN = {"", "unknown", "none", "null", "n/a", "0", "0x00000000"}
MODE_RE = re.compile(r"^(\d+)x(\d+)(?:@(\d+(?:\.\d+)?)(?:Hz)?)?$")
POSITION_RE = re.compile(r"^(-?\d+),(-?\d+)$")


def config_home() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))


def state_path() -> Path:
    return config_home() / "workstation" / "displays.json"


def output_config_path() -> Path:
    return config_home() / "sway" / "outputs.conf"


def atomic_write(path: Path, content: str, mode: int = 0o600) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.parent.chmod(0o700)
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
        os.chmod(path, mode)
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def load_state() -> dict[str, Any]:
    try:
        value = json.loads(state_path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"version": VERSION, "main": None, "outputs": []}
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Cannot read {state_path()}: {error}") from error
    if not isinstance(value, dict) or value.get("version") != VERSION:
        raise RuntimeError(f"Unsupported display settings format in {state_path()}")
    if not isinstance(value.get("outputs", []), list):
        raise RuntimeError("Display settings 'outputs' must be a list")
    return {
        "version": VERSION,
        "main": value.get("main"),
        "outputs": value.get("outputs", []),
    }


def save_state(state: dict[str, Any]) -> None:
    value = {
        "version": VERSION,
        "main": state.get("main"),
        "outputs": state.get("outputs", []),
    }
    atomic_write(state_path(), json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def swaymsg(*args: str) -> str:
    result = subprocess.run(
        ["swaymsg", *args], capture_output=True, text=True, check=False, timeout=8
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "swaymsg failed")
    return result.stdout.strip()


def get_outputs() -> list[dict[str, Any]]:
    value = json.loads(swaymsg("-t", "get_outputs", "-r"))
    if not isinstance(value, list):
        raise RuntimeError("Sway returned an unexpected output list")
    return [item for item in value if isinstance(item, dict)]


def stable_identity(output: dict[str, Any]) -> dict[str, str] | None:
    values = {key: str(output.get(key, "")).strip() for key in IDENTITY_KEYS}
    if any(value.lower() in UNKNOWN for value in values.values()):
        return None
    return values


def identity_selector(identity: dict[str, str]) -> str:
    return " ".join(identity[key] for key in IDENTITY_KEYS)


def identity_matches(output: dict[str, Any], identity: dict[str, Any]) -> bool:
    return all(str(output.get(key, "")).strip() == str(identity.get(key, "")).strip() for key in IDENTITY_KEYS)


def get_active_output(name: str, outputs: list[dict[str, Any]]) -> dict[str, Any]:
    matches = [
        item for item in outputs
        if item.get("active") and str(item.get("name", "")) == name
    ]
    if len(matches) != 1:
        raise ValueError(f"Expected one active output named {name!r}; found {len(matches)}")
    return matches[0]


def make_selector(output: dict[str, Any], allow_connector: bool) -> dict[str, Any]:
    identity = stable_identity(output)
    if identity is not None:
        return {
            "kind": "edid",
            "selector": identity_selector(identity),
            "identity": identity,
            "connector": str(output["name"]),
        }
    if not allow_connector:
        raise ValueError(
            f"{output.get('name')} has no complete stable make/model/serial identity. "
            "Use --allow-connector-fallback only if connector-bound behavior is acceptable."
        )
    return {
        "kind": "connector",
        "selector": str(output["name"]),
        "identity": None,
        "connector": str(output["name"]),
    }


def rate_text(refresh_millihz: int | float) -> str:
    return f"{float(refresh_millihz) / 1000:.3f}".rstrip("0").rstrip(".")


def validate_mode(value: str, output: dict[str, Any]) -> str:
    match = MODE_RE.fullmatch(value.strip())
    if not match:
        raise ValueError("Mode must be WIDTHxHEIGHT or WIDTHxHEIGHT@RATE, e.g. 2560x1440@144")
    width, height = int(match.group(1)), int(match.group(2))
    rate = float(match.group(3)) if match.group(3) else None
    candidates = [
        item for item in output.get("modes", [])
        if int(item.get("width", 0)) == width and int(item.get("height", 0)) == height
    ]
    if rate is not None:
        candidates = [
            item for item in candidates
            if abs(float(item.get("refresh", 0)) / 1000 - rate) <= 0.5
        ]
    if not candidates:
        available = ", ".join(
            f"{item.get('width')}x{item.get('height')}@{rate_text(item.get('refresh', 0))}Hz"
            for item in output.get("modes", [])
        )
        raise ValueError(f"Mode {value!r} is not supported by {output.get('name')}; available: {available or 'none reported'}")
    if rate is None:
        return f"{width}x{height}"
    selected = min(candidates, key=lambda item: abs(float(item.get("refresh", 0)) / 1000 - rate))
    return f"{width}x{height}@{rate_text(selected.get('refresh', 0))}Hz"


def validate_scale(value: float) -> float:
    if not math.isfinite(value) or not 0.5 <= value <= 4.0:
        raise ValueError("Scale must be finite and between 0.5 and 4.0")
    return round(value, 3)


def parse_position(value: str) -> tuple[int, int]:
    match = POSITION_RE.fullmatch(value.strip())
    if not match:
        raise ValueError("Position must be X,Y in logical coordinates, e.g. 0,0 or -1920,0")
    return int(match.group(1)), int(match.group(2))


def render_output_config(entries: list[dict[str, Any]]) -> str:
    lines = [
        "# Generated by workstation-display. Change through workstation-display, not by hand.",
        "# Positions use Sway logical coordinates. No monitor values are assumed.",
        "",
    ]
    seen: set[str] = set()
    for entry in entries:
        selector = str(entry.get("selector", "")).strip()
        if not selector or selector in seen:
            raise ValueError(f"Missing or duplicate output selector: {selector!r}")
        seen.add(selector)
        parts: list[str] = []
        if entry.get("mode"):
            parts.extend(["mode", str(entry["mode"])])
        position = entry.get("position")
        if position is not None:
            parts.extend(["pos", str(int(position["x"])), str(int(position["y"]))])
        if entry.get("scale") is not None:
            parts.extend(["scale", f"{validate_scale(float(entry['scale'])):g}"])
        if parts:
            lines.append(f"output {json.dumps(selector, ensure_ascii=False)} " + " ".join(parts))
    return "\n".join(lines).rstrip() + "\n"


def apply_config(state: dict[str, Any]) -> None:
    path = output_config_path()
    previous = path.read_text(encoding="utf-8") if path.exists() else ""
    atomic_write(path, render_output_config(state.get("outputs", [])))
    try:
        swaymsg("reload")
    except Exception:
        atomic_write(path, previous)
        try:
            swaymsg("reload")
        except Exception:
            pass
        raise
    subprocess.run(
        ["systemctl", "--user", "try-restart", "workstation-waybar.service"],
        capture_output=True, text=True, check=False, timeout=8,
    )


def cmd_list(args: argparse.Namespace) -> int:
    outputs = get_outputs()
    state = load_state()
    main = state.get("main") or {}
    saved = {item.get("selector") for item in state.get("outputs", [])}
    for output in outputs:
        identity = stable_identity(output)
        identity_text = identity_selector(identity) if identity else "no stable EDID identity"
        mark = ""
        if main.get("kind") == "edid" and identity and identity == main.get("identity"):
            mark += " [MAIN]"
        elif main.get("kind") == "connector" and output.get("name") == main.get("connector"):
            mark += " [MAIN: connector-bound]"
        if identity_text in saved or str(output.get("name")) in saved:
            mark += " [CONFIGURED]"
        mode = output.get("current_mode") or {}
        print(
            f"{output.get('name')} | {identity_text} | "
            f"{mode.get('width', '?')}x{mode.get('height', '?')}@"
            f"{rate_text(mode.get('refresh', 0))}Hz | scale {output.get('scale', '?')} | "
            f"{'active' if output.get('active') else 'inactive'}{mark}"
        )
        if args.modes and output.get("active"):
            for item in output.get("modes", []):
                print(
                    f"    {item.get('width')}x{item.get('height')}@"
                    f"{rate_text(item.get('refresh', 0))}Hz"
                )
    return 0


def cmd_main(args: argparse.Namespace) -> int:
    outputs = get_outputs()
    output = get_active_output(args.output, outputs)
    selector = make_selector(output, args.allow_connector_fallback)
    state = load_state()
    if selector["kind"] == "edid":
        matches = [
            item for item in outputs
            if item.get("active") and identity_matches(item, selector["identity"])
        ]
        if len(matches) != 1:
            raise ValueError("The selected EDID identity is not unique among active outputs")
        state["main"] = {"kind": "edid", "identity": selector["identity"]}
    else:
        state["main"] = {"kind": "connector", "connector": selector["connector"]}
    save_state(state)
    subprocess.run(
        ["systemctl", "--user", "try-restart", "workstation-waybar.service"],
        capture_output=True, text=True, check=False, timeout=8,
    )
    print(f"Main Waybar output selected: {selector['selector']} ({selector['kind']})")
    return 0


def cmd_set(args: argparse.Namespace) -> int:
    outputs = get_outputs()
    output = get_active_output(args.output, outputs)
    selector = make_selector(output, args.allow_connector_fallback)
    if args.mode is None and args.scale is None and args.position is None:
        raise ValueError("Specify at least one of --mode, --scale or --position")
    state = load_state()
    entries = list(state.get("outputs", []))
    entry = next((item for item in entries if item.get("selector") == selector["selector"]), None)
    if entry is None:
        entry = {
            "selector": selector["selector"],
            "kind": selector["kind"],
            "identity": selector["identity"],
            "connector": selector["connector"],
            "mode": None,
            "scale": None,
            "position": None,
        }
        entries.append(entry)
    if args.mode is not None:
        entry["mode"] = validate_mode(args.mode, output)
    if args.scale is not None:
        entry["scale"] = validate_scale(args.scale)
    if args.position is not None:
        x, y = parse_position(args.position)
        entry["position"] = {"x": x, "y": y}
    state["outputs"] = entries
    render_output_config(entries)
    previous = load_state()
    save_state(state)
    try:
        apply_config(state)
    except Exception:
        save_state(previous)
        raise
    print(f"Saved output settings for {selector['selector']}")
    return 0


def cmd_remove(args: argparse.Namespace) -> int:
    outputs = get_outputs()
    output = get_active_output(args.output, outputs)
    selector = make_selector(output, args.allow_connector_fallback)
    state = load_state()
    before = len(state["outputs"])
    state["outputs"] = [item for item in state["outputs"] if item.get("selector") != selector["selector"]]
    if len(state["outputs"]) == before:
        print(f"No saved output settings for {selector['selector']}")
        return 0
    previous = load_state()
    save_state(state)
    try:
        apply_config(state)
    except Exception:
        save_state(previous)
        raise
    print(f"Removed output settings for {selector['selector']}")
    return 0


def cmd_show(_: argparse.Namespace) -> int:
    print(json.dumps(load_state(), ensure_ascii=False, indent=2))
    return 0


def cmd_apply(_: argparse.Namespace) -> int:
    apply_config(load_state())
    print(f"Applied saved output settings from {output_config_path()}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="List connected outputs")
    listing.add_argument("--modes", action="store_true")
    listing.set_defaults(function=cmd_list)
    choose = commands.add_parser("select-main", help="Select the physical output hosting Waybar")
    choose.add_argument("output")
    choose.add_argument("--allow-connector-fallback", action="store_true")
    choose.set_defaults(function=cmd_main)
    configure = commands.add_parser("set", help="Set one display mode, position and/or scale")
    configure.add_argument("output")
    configure.add_argument("--mode")
    configure.add_argument("--scale", type=float)
    configure.add_argument("--position")
    configure.add_argument("--allow-connector-fallback", action="store_true")
    configure.set_defaults(function=cmd_set)
    remove = commands.add_parser("remove", help="Remove saved settings for an active output")
    remove.add_argument("output")
    remove.add_argument("--allow-connector-fallback", action="store_true")
    remove.set_defaults(function=cmd_remove)
    commands.add_parser("show").set_defaults(function=cmd_show)
    commands.add_parser("apply").set_defaults(function=cmd_apply)
    args = parser.parse_args()
    try:
        return args.function(args)
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError, subprocess.TimeoutExpired) as error:
        print(f"workstation-display: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
