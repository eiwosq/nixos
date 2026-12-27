#!/usr/bin/env python3
"""Sway/Wayland screenshots, clipboard capture, Save As and local OCR."""

from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any

GEOMETRY = re.compile(r"^\s*(-?\d+),(-?\d+)\s+(\d+)x(\d+)\s*$")


def run(*args: str, check: bool = True, timeout: int = 3600) -> subprocess.CompletedProcess:
    result = subprocess.run(args, capture_output=True, text=True, check=False, timeout=timeout)
    if check and result.returncode:
        raise RuntimeError(result.stderr.strip() or f"{args[0]} failed")
    return result


def parse_geometry(value: str) -> tuple[int, int, int, int]:
    match = GEOMETRY.fullmatch(value.strip())
    if not match:
        raise ValueError("slurp returned invalid rectangle geometry")
    x, y, width, height = map(int, match.groups())
    if width < 2 or height < 2:
        raise ValueError("selected area is too small")
    return x, y, width, height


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
    x, y, width, height = parse_geometry(selected.stdout)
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


def screenshots_directory() -> Path:
    return Path.home() / "Pictures" / "Screenshots"


def save_directory_state_path() -> Path:
    state_home = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
    return state_home / "workstation-capture" / "last-save-directory"


def last_save_directory() -> Path:
    fallback = screenshots_directory()
    try:
        stored = Path(save_directory_state_path().read_text(encoding="utf-8").strip()).expanduser()
        if stored.is_dir() and os.access(stored, os.W_OK | os.X_OK):
            return stored
    except (OSError, ValueError):
        pass
    return fallback


def remember_save_directory(directory: Path) -> None:
    target = directory.expanduser().resolve()
    if not target.is_dir():
        raise NotADirectoryError(target)
    state_file = save_directory_state_path()
    state_file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = state_file.with_name(state_file.name + ".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        stream.write(str(target) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, state_file)
    os.chmod(state_file, 0o600)


def unique_save_path(directory: Path | None = None) -> Path:
    directory = directory or screenshots_directory()
    directory.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    target = directory / f"screenshot-{stamp}.png"
    counter = 1
    while target.exists():
        target = directory / f"screenshot-{stamp}-{counter}.png"
        counter += 1
    return target


def normalize_png_path(value: str | Path) -> Path:
    target = Path(value).expanduser()
    if target.suffix.lower() != ".png":
        target = target.with_suffix(".png") if target.suffix else target.with_name(target.name + ".png")
    return target


def ocr_command(image: Path) -> list[str]:
    return ["tesseract", str(image), "stdout", "-l", "eng+rus", "--psm", "3"]


def notify(title: str, message: str) -> None:
    subprocess.run(
        ["notify-send", title, message],
        check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def temporary_capture(geometry: str) -> Path:
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", tempfile.gettempdir()))
    runtime.mkdir(parents=True, exist_ok=True)
    descriptor, filename = tempfile.mkstemp(prefix="workstation-capture-", suffix=".png", dir=runtime)
    os.close(descriptor)
    target = Path(filename)
    try:
        run("grim", "-g", geometry, str(target), timeout=30)
        if not target.is_file() or target.stat().st_size == 0:
            raise RuntimeError("grim produced an empty screenshot")
        return target
    except Exception:
        target.unlink(missing_ok=True)
        raise


def copy_image(image: Path) -> None:
    result = subprocess.run(
        ["wl-copy", "--type", "image/png"],
        input=image.read_bytes(), capture_output=True, check=False, timeout=15,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace").strip() or "wl-copy failed")


def choose_save_path() -> Path | None:
    default = unique_save_path(last_save_directory())
    dialog = subprocess.run(
        [
            "yad", "--file", "--save", "--confirm-overwrite",
            "--title=Save screenshot",
            f"--filename={default}",
            "--file-filter=PNG image | *.png",
        ],
        capture_output=True, text=True, check=False, timeout=3600,
    )
    if dialog.returncode:
        return None
    value = dialog.stdout.strip()
    if not value:
        return None
    return normalize_png_path(value)


def save_capture_as(image: Path) -> Path | None:
    target = choose_save_path()
    if target is None:
        return None
    target.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".workstation-screenshot-", suffix=".png", dir=target.parent
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        shutil.copyfile(image, temporary)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    remember_save_directory(target.parent)
    return target


def save_as_region(geometry: str) -> None:
    image = temporary_capture(geometry)
    try:
        target = save_capture_as(image)
    finally:
        image.unlink(missing_ok=True)
    if target is not None:
        notify("Screenshot saved", str(target))


def copy_region_to_clipboard(geometry: str) -> None:
    image = temporary_capture(geometry)
    try:
        copy_image(image)
    finally:
        image.unlink(missing_ok=True)
    notify("Screenshot copied", "Selected image is on the clipboard")


def ocr_region_to_clipboard(geometry: str) -> None:
    image = temporary_capture(geometry)
    try:
        recognized = run(*ocr_command(image), timeout=180).stdout.replace("\f", "").strip()
        if not recognized:
            notify("OCR", "No text was recognized in the selected area")
            return
        copied = subprocess.run(
            ["wl-copy", "--type", "text/plain;charset=utf-8"],
            input=recognized, text=True, capture_output=True, check=False, timeout=15,
        )
        if copied.returncode:
            raise RuntimeError(copied.stderr.strip() or "wl-copy failed")
    finally:
        image.unlink(missing_ok=True)
    preview = recognized.replace("\n", " ")[:180]
    notify("OCR text copied", preview)


def annotate_region(geometry: str) -> None:
    target = unique_save_path()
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


def save_full_or_window(mode: str) -> None:
    target = unique_save_path()
    if mode == "screen":
        output = main_output(outputs())
        run("grim", "-o", str(output["name"]), str(target))
    elif mode == "window":
        tree = json.loads(run("swaymsg", "-t", "get_tree", "-r").stdout)
        focused = next((node for node in walk(tree) if node.get("focused")), None)
        if not focused or not focused.get("rect"):
            raise RuntimeError("no focused window rectangle")
        rect = focused["rect"]
        geometry = f"{rect['x']},{rect['y']} {rect['width']}x{rect['height']}"
        run("grim", "-g", geometry, str(target))
    else:
        raise ValueError("unknown screenshot mode")
    if not target.is_file() or target.stat().st_size == 0:
        raise RuntimeError("grim produced an empty screenshot")
    notify("Screenshot saved", str(target))


def screenshot(mode: str) -> None:
    if mode in {"region", "clipboard"}:
        geometry, _ = region()
        copy_region_to_clipboard(geometry)
    elif mode == "save":
        geometry, _ = region()
        save_as_region(geometry)
    elif mode == "ocr":
        geometry, _ = region()
        ocr_region_to_clipboard(geometry)
    elif mode == "annotate":
        geometry, _ = region()
        annotate_region(geometry)
    elif mode in {"screen", "window"}:
        save_full_or_window(mode)
    else:
        raise ValueError("unknown screenshot mode")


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
