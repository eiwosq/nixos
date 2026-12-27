#!/usr/bin/env python3
"""Wayland screen recorder with pause/resume segments and safe recovery."""

from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time
from typing import Any

UNIT = "workstation-screen-record"
RUNTIME = Path(os.environ["XDG_RUNTIME_DIR"])
STAMP = RUNTIME / (UNIT + ".json")
STOP = False
PAUSE_TOGGLE = False
GEOMETRY = re.compile(r"^\s*(-?\d+),(-?\d+)\s+(\d+)x(\d+)\s*$")


def run(*args: str, check: bool = True, timeout: int = 8) -> subprocess.CompletedProcess:
    result = subprocess.run(args, capture_output=True, text=True, check=False, timeout=timeout)
    if check and result.returncode:
        raise RuntimeError(result.stderr.strip() or f"{args[0]} exited {result.returncode}")
    return result


def outputs() -> list[dict[str, Any]]:
    data = json.loads(run("swaymsg", "-t", "get_outputs", "-r").stdout)
    return [item for item in data if item.get("active") and item.get("name")]


def choose_main_output(items: list[dict[str, Any]]) -> dict[str, Any]:
    identity_path = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "workstation/displays.json"
    try:
        wanted = json.loads(identity_path.read_text()).get("main", {})
    except (OSError, ValueError, TypeError):
        wanted = {}
    fields = ("make", "model", "serial")
    if all(str(wanted.get(key, "")).strip() for key in fields):
        matches = [
            item for item in items
            if all(str(item.get(key, "")).strip() == str(wanted[key]).strip() for key in fields)
        ]
        if len(matches) == 1:
            return matches[0]
    return sorted(items, key=lambda item: str(item["name"]))[0]


def parse_slurp(value: str) -> tuple[int, int, int, int]:
    match = GEOMETRY.fullmatch(value)
    if not match:
        raise ValueError("slurp returned an invalid rectangle")
    x, y, width, height = map(int, match.groups())
    if width < 2 or height < 2:
        raise ValueError("selected rectangle is too small")
    width -= width % 2
    height -= height % 2
    return x, y, width, height


def validate_single_output(rectangle: tuple[int, int, int, int], items: list[dict[str, Any]]) -> None:
    x, y, width, height = rectangle
    matches = []
    for item in items:
        rect = item.get("rect") or {}
        left = int(rect.get("x", 0))
        top = int(rect.get("y", 0))
        right = left + int(rect.get("width", 0))
        bottom = top + int(rect.get("height", 0))
        if x >= left and y >= top and x + width <= right and y + height <= bottom:
            matches.append(item)
    if len(matches) != 1:
        raise ValueError("selection must be fully contained by exactly one connected output")


def select_region() -> tuple[int, int, int, int]:
    selected = run(
        "slurp", "-c", "#61AFEF", "-w", "2", "-f", "%x,%y %wx%h",
        check=False, timeout=3600,
    )
    if selected.returncode:
        raise InterruptedError("region selection cancelled")
    rectangle = parse_slurp(selected.stdout.strip())
    validate_single_output(rectangle, outputs())
    return rectangle


def notify(message: str) -> None:
    subprocess.run(
        ["notify-send", "Screen recording", message],
        check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def is_active() -> bool:
    return subprocess.run(
        ["systemctl", "--user", "is-active", "--quiet", UNIT + ".service"],
        check=False,
    ).returncode == 0


def start(mode: str) -> None:
    if is_active():
        raise RuntimeError("A screen recording is already active")
    geometry = ""
    if mode == "region":
        rectangle = select_region()
        x, y, width, height = rectangle
        geometry = f"{x},{y} {width}x{height}"
    command = [
        "systemd-run", "--user", "--collect", "--unit=" + UNIT,
        "--property=KillSignal=SIGINT",
        "--property=KillMode=mixed",
        "--property=TimeoutStopSec=120",
        "--setenv=PATH=" + os.environ.get("PATH", ""),
        "--setenv=HOME=" + str(Path.home()),
        "--setenv=WAYLAND_DISPLAY=" + os.environ["WAYLAND_DISPLAY"],
        "--setenv=SWAYSOCK=" + os.environ["SWAYSOCK"],
        "--setenv=XDG_RUNTIME_DIR=" + os.environ["XDG_RUNTIME_DIR"],
        sys.executable, str(Path(__file__).resolve()), "worker", mode, geometry,
    ]
    run(*command, timeout=10)


def toggle_pause() -> None:
    if not is_active():
        menu()
        return
    run("systemctl", "--user", "kill", "--kill-whom=main", "--signal=SIGUSR1", UNIT + ".service", check=False)


def stop() -> None:
    if is_active():
        run("systemctl", "--user", "stop", UNIT + ".service", check=False, timeout=130)


def publish(elapsed: float, started: float | None, paused: bool, saving: bool = False) -> None:
    data = {
        "elapsed": elapsed,
        "started": started,
        "paused": paused,
        "saving": saving,
        "updated": time.time(),
    }
    temporary = STAMP.with_suffix(".tmp")
    temporary.write_text(json.dumps(data), encoding="utf-8")
    os.replace(temporary, STAMP)


def start_segment(mode: str, work: Path, index: int, geometry: str = "") -> subprocess.Popen:
    part = work / f"{index:06d}.mkv"
    command = ["wf-recorder", "-f", str(part)]
    if mode == "screen":
        output = choose_main_output(outputs())
        command.extend(["-o", str(output["name"])])
    elif mode == "region":
        if not geometry:
            raise ValueError("the original region geometry is missing")
        command.extend(["-g", geometry])
    else:
        raise ValueError("unknown recording mode")
    return subprocess.Popen(command, stdin=subprocess.DEVNULL, close_fds=True)


def record_worker(mode: str, geometry: str = "") -> int:
    global STOP, PAUSE_TOGGLE
    STOP = False
    PAUSE_TOGGLE = False
    signal.signal(signal.SIGUSR1, lambda *_: toggle_signal())
    signal.signal(signal.SIGINT, lambda *_: stop_signal())
    signal.signal(signal.SIGTERM, lambda *_: stop_signal())

    directory = Path.home() / "Videos" / "Recordings"
    directory.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=".recording-", dir=directory))
    output = directory / (
        dt.datetime.now().strftime("%Y%m%d-%H%M%S-") + work.name[-8:] + ".mkv"
    )
    segments: list[Path] = []
    process: subprocess.Popen | None = None
    desired = True
    started: float | None = None
    elapsed = 0.0
    error = ""

    def close_segment() -> None:
        nonlocal process, started, elapsed
        if process is None:
            return
        if started is not None:
            elapsed += max(0, time.monotonic() - started)
        started = None
        if process.poll() is None:
            process.send_signal(signal.SIGINT)
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        process = None

    try:
        while not STOP:
            if PAUSE_TOGGLE:
                desired = not desired
                PAUSE_TOGGLE = False
                if not desired:
                    close_segment()
                    publish(elapsed, None, True)
                else:
                    publish(elapsed, None, False)

            if desired and process is None:
                try:
                    process = start_segment(mode, work, len(segments), geometry)
                    segments.append(work / f"{len(segments):06d}.mkv")
                    started = time.monotonic()
                except (OSError, RuntimeError, ValueError, InterruptedError) as failure:
                    error = str(failure)
                    STOP = True
            if process is not None and process.poll() is not None:
                close_segment()
                error = "Recorder process exited unexpectedly"
                STOP = True
            publish(elapsed, started, not desired)
            time.sleep(0.1)

        close_segment()
        publish(elapsed, None, not desired, saving=True)
        valid = [part for part in segments if part.exists() and part.stat().st_size > 0]
        if not valid:
            if error:
                notify(error)
            else:
                notify("No frames were recorded")
            return 1

        manifest = work / "segments.txt"
        manifest.write_text(
            "".join("file '" + part.name.replace("'", "'\\''") + "'\n" for part in valid),
            encoding="utf-8",
        )
        merged = run(
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "1", "-i", str(manifest), "-c", "copy", str(output),
            check=False, timeout=180,
        )
        if merged.returncode == 0 and output.is_file() and output.stat().st_size > 0:
            for part in valid:
                part.unlink(missing_ok=True)
            manifest.unlink(missing_ok=True)
            for part in work.iterdir():
                if part.is_file():
                    part.unlink(missing_ok=True)
            work.rmdir()
            notify(f"Saved: {output}")
            return 0

        notify(f"Merge failed; source segments were retained in {work}")
        return 1
    finally:
        STAMP.unlink(missing_ok=True)


def toggle_signal() -> None:
    global PAUSE_TOGGLE
    PAUSE_TOGGLE = True


def stop_signal() -> None:
    global STOP
    STOP = True


def status() -> None:
    try:
        if not is_active():
            raise ValueError
        data = json.loads(STAMP.read_text())
        elapsed = float(data.get("elapsed", 0))
        if data.get("started") is not None and not data.get("paused"):
            elapsed += max(0, time.monotonic() - float(data["started"]))
        seconds = int(elapsed)
        label = f"{seconds // 60:02}:{seconds % 60:02}" if seconds < 6000 else f"{seconds // 3600:02}h{seconds // 60 % 60:02}"
        if data.get("saving"):
            label = "Saving " + label
            cls = "saving"
        elif data.get("paused"):
            label = "Ⅱ " + label
            cls = "paused"
        else:
            label = "REC " + label
            cls = "recording"
        print(json.dumps({"text": label, "tooltip": "Wayland screen recording", "class": cls}))
    except (OSError, ValueError, TypeError):
        print(json.dumps({"text": "", "tooltip": "No active screen recording", "class": "idle"}))


def menu() -> None:
    if is_active():
        actions = ["Pause / resume", "Stop and save"]
    else:
        actions = ["Record a region", "Record the main display"]
    selection = subprocess.run(
        ["yad", "--list", "--title=Screen recording", "--column=Action",
         "--no-headers", "--separator=", *actions],
        capture_output=True, text=True, check=False,
    )
    choice = selection.stdout.strip()
    if selection.returncode:
        return
    if choice == "Record a region":
        start("region")
    elif choice == "Record the main display":
        start("screen")
    elif choice == "Pause / resume":
        toggle_pause()
    elif choice == "Stop and save":
        stop()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["menu", "start", "pause", "resume", "stop", "status", "worker"])
    parser.add_argument("mode", nargs="?", choices=["region", "screen"])\n    parser.add_argument("geometry", nargs="?")
    args = parser.parse_args()
    if args.action == "menu":
        menu()
    elif args.action == "start":
        if not args.mode:
            parser.error("start requires region or screen")
        start(args.mode)
    elif args.action in {"pause", "resume"}:
        if is_active():
            toggle_pause()
    elif args.action == "stop":
        stop()
    elif args.action == "status":
        status()
    else:
        if not args.mode:
            parser.error("worker requires region or screen")
        return record_worker(args.mode, args.geometry or "")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, InterruptedError, subprocess.TimeoutExpired) as error:
        notify(str(error))
        print(f"workstation-record: {error}", file=sys.stderr)
        raise SystemExit(1)
