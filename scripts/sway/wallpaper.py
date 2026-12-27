#!/usr/bin/env python3
"""Mutable wallpaper selection for the Sway session; independent of Stylix."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def state_path() -> Path:
    return Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "workstation-wallpaper" / "selection.json"


def save(value: dict[str, Any]) -> None:
    path = state_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.parent.chmod(0o700)
    temporary = path.with_name(path.name + ".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    os.chmod(path, 0o600)


def load(default_color: str) -> dict[str, str]:
    try:
        value = json.loads(state_path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"kind": "solid", "color": default_color}
    except (OSError, ValueError) as error:
        print(f"wallpaper: cannot read selection: {error}", file=sys.stderr)
        return {"kind": "solid", "color": default_color}
    if not isinstance(value, dict):
        print("wallpaper: invalid saved selection; using default", file=sys.stderr)
        return {"kind": "solid", "color": default_color}
    if (
        value.get("kind") == "solid"
        and isinstance(value.get("color"), str)
        and COLOR_RE.fullmatch(value["color"])
    ):
        return {"kind": "solid", "color": value["color"]}
    if value.get("kind") == "image" and isinstance(value.get("path"), str):
        image = Path(value["path"])
        if image.is_file() and os.access(image, os.R_OK):
            return {"kind": "image", "path": str(image)}
    print("wallpaper: saved image is unavailable; restoring the default One Dark background", file=sys.stderr)
    return {"kind": "solid", "color": default_color}


def restart() -> None:
    result = subprocess.run(
        ["systemctl", "--user", "restart", "workstation-wallpaper.service"],
        capture_output=True, text=True, check=False, timeout=10
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "could not restart wallpaper service")


def start(default_color: str) -> int:
    selected = load(default_color)
    if selected["kind"] == "image":
        command = ["swaybg", "--image", selected["path"], "--mode", "fill"]
    else:
        command = ["swaybg", "--color", selected["color"].lstrip("#")]
    os.execvp(command[0], command)
    return 0


def set_image(value: str) -> int:
    path = Path(value).expanduser().resolve(strict=True)
    if not path.is_file() or not os.access(path, os.R_OK):
        raise ValueError(f"Wallpaper is not a readable image file: {path}")
    save({"kind": "image", "path": str(path)})
    restart()
    print(f"Wallpaper set to {path}")
    return 0


def set_solid(color: str) -> int:
    if not COLOR_RE.fullmatch(color):
        raise ValueError("Color must be #RRGGBB")
    normalized = color.upper()
    save({"kind": "solid", "color": normalized})
    restart()
    print(f"Solid wallpaper set to {normalized}")
    return 0


def reset(default_color: str) -> int:
    save({"kind": "solid", "color": default_color})
    restart()
    print(f"Wallpaper reset to {default_color}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--default-color", default=os.environ.get("WORKSTATION_DEFAULT_WALLPAPER_COLOR", "#282C34"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("start")
    image = commands.add_parser("set")
    image.add_argument("path")
    solid = commands.add_parser("solid")
    solid.add_argument("color")
    commands.add_parser("reset")
    commands.add_parser("current")
    args = parser.parse_args()
    try:
        if args.command == "start":
            return start(args.default_color)
        if args.command == "set":
            return set_image(args.path)
        if args.command == "solid":
            return set_solid(args.color)
        if args.command == "reset":
            return reset(args.default_color)
        print(json.dumps(load(args.default_color), ensure_ascii=False, indent=2))
        return 0
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"workstation-wallpaper: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
