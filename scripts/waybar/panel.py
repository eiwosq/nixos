#!/usr/bin/env python3
"""Waybar timer, stopwatch, microphone and persistent session history."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from datetime import datetime
from typing import Any

TIMER_DEFAULT = 35 * 60
TIMER_STEP = 10
STOPWATCH_STEP = 1


def state_root() -> Path:
    root = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
    path = root / "workstation-panel"
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def history_path() -> Path:
    return state_root() / "history.log"


def default_state(kind: str) -> dict[str, Any]:
    if kind == "timer":
        return {"version": 1, "value": TIMER_DEFAULT, "preset": TIMER_DEFAULT, "started_at": None}
    return {"version": 1, "value": 0, "started_at": None}


def load_state(kind: str) -> dict[str, Any]:
    try:
        data = json.loads((state_root() / f"{kind}.json").read_text(encoding="utf-8"))
        if data.get("version") == 1 and isinstance(data.get("value"), (int, float)):
            return data
    except (OSError, ValueError, TypeError):
        pass
    return default_state(kind)


def save_state(kind: str, data: dict[str, Any]) -> None:
    path = state_root() / f"{kind}.json"
    temporary = path.with_suffix(".json.tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    os.chmod(path, 0o600)


def append_history(kind: str, action: str, value: float) -> None:
    record = {
        "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
        "kind": kind,
        "action": action,
        "seconds": round(max(0, value), 3),
    }
    path = history_path()
    with (state_root() / "history.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")


def effective_value(kind: str, data: dict[str, Any], now: float) -> float:
    value = float(data["value"])
    started = data.get("started_at")
    if started is None:
        return max(0, value)
    elapsed = max(0, now - float(started))
    return max(0, value - elapsed) if kind == "timer" else value + elapsed


def format_duration(seconds: float, *, stopwatch: bool = False) -> str:
    value = max(0, int(seconds + (0.999999 if not stopwatch else 0)))
    if value < 6000:
        return f"{value // 60:02}:{value % 60:02}"
    if value >= 360000:
        return "100h+"
    return f"{value // 3600:02}h{value // 60 % 60:02}"



def parse_timer_duration(value: str) -> int:
    """Parse the timer popup's MM:SS field (MM may exceed 59)."""
    import re

    match = re.fullmatch(r"([0-9]{1,4}):([0-5][0-9])", value.strip())
    if match is None:
        raise ValueError("duration must use MM:SS and seconds must be 00–59")
    seconds = int(match.group(1)) * 60 + int(match.group(2))
    if not 1 <= seconds <= 86400:
        raise ValueError("timer duration must be greater than zero and no more than 24 hours")
    return seconds


def save_timer_default(seconds: int) -> None:
    """Change the next-reset preset without restarting or changing a running timer."""
    if isinstance(seconds, bool) or not isinstance(seconds, int) or not 1 <= seconds <= 86400:
        raise ValueError("timer duration must be from 1 to 86400 seconds")
    with (state_root() / "timer.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = load_state("timer")
        data["preset"] = seconds
        save_state("timer", data)
        append_history("timer", "default-change", seconds)

def update(kind: str, action: str, value: int | None = None) -> None:
    now = time.time()
    with (state_root() / f"{kind}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = load_state(kind)
        current = effective_value(kind, data, now)
        running = data.get("started_at") is not None

        if action == "toggle":
            if running:
                if kind == "timer" and current <= 0:
                    data.update(value=0, started_at=None)
                    append_history(kind, "complete", 0)
                    subprocess.Popen(
                        ["notify-send", "-u", "critical", "Timer", "Time is up"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    )
                else:
                    data.update(value=current, started_at=None)
                    append_history(kind, "pause", current)
            else:
                if kind == "timer" and current <= 0:
                    current = float(data.get("preset", TIMER_DEFAULT))
                data.update(value=current, started_at=now)
                preset = float(data.get("preset", TIMER_DEFAULT)) if kind == "timer" else 0
                action_name = "start" if current == preset else "resume"
                append_history(kind, action_name, current)
        elif action == "reset":
            new_value = float(data.get("preset", TIMER_DEFAULT) if kind == "timer" else 0)
            data.update(value=new_value, started_at=None)
            append_history(kind, "reset", new_value)
        elif action in {"up", "down"}:
            # The timer is deliberately not adjustable while counting down;
            # the stopwatch never has wheel-based adjustment.
            if kind == "stopwatch" or (kind == "timer" and running):
                return
            step = TIMER_STEP
            delta = step if action == "up" else -step
            new_value = max(0, current + delta)
            data.update(value=new_value, started_at=now if running else None)
            append_history(kind, "duration-change" if kind == "timer" else "adjust", new_value)
        elif action == "set" and kind == "timer" and value is not None:
            new_value = float(value * 60)
            if not 60 <= new_value <= 86400:
                raise ValueError("timer duration must be from 1 to 1440 minutes")
            data.update(value=new_value, preset=new_value, started_at=None)
            append_history(kind, "duration-change", new_value)
        else:
            raise ValueError("unsupported action")
        save_state(kind, data)


def show(kind: str, waybar: bool = False) -> None:
    now = time.time()
    with (state_root() / f"{kind}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = load_state(kind)
        current = effective_value(kind, data, now)
        running = data.get("started_at") is not None
        if kind == "timer" and running and current <= 0:
            data.update(value=0, started_at=None)
            save_state(kind, data)
            append_history(kind, "complete", 0)
            subprocess.Popen(
                ["notify-send", "-u", "critical", "Timer", "Time is up"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            running = False
            current = 0
        display = format_duration(current, stopwatch=(kind == "stopwatch"))
    if kind == "timer":
        icon = "󰔛"
        label = ("▶" if running else "Ⅱ") + " " + display
    else:
        icon = "󰓅"
        label = ("▶" if running else "Ⅱ") + " " + display
    text = icon + " " + label
    tooltip = ("Timer" if kind == "timer" else "Stopwatch") + (" — running" if running else " — paused")
    if waybar:
        print(json.dumps({"text": text, "tooltip": tooltip, "class": "running" if running else "paused"}))
    else:
        print(text)



def set_timer_dialog() -> None:
    result = subprocess.run(
        [
            "yad", "--entry", "--title=Set timer",
            "--text=Duration in minutes (1–1440)", "--entry-text=35",
        ],
        capture_output=True, text=True, check=False, timeout=60,
    )
    if result.returncode:
        return
    try:
        minutes = int(result.stdout.strip())
    except ValueError:
        raise ValueError("timer duration must be an integer number of minutes") from None
    update("timer", "set", minutes)


def copy_stopwatch() -> None:
    with (state_root() / "stopwatch.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = load_state("stopwatch")
        current = effective_value("stopwatch", data, time.time())
    value = format_duration(current, stopwatch=True)
    result = subprocess.run(
        ["wl-copy"], input=value, text=True, capture_output=True, check=False, timeout=5,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "could not copy stopwatch value")


def history() -> None:
    path = history_path()
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                record = json.loads(line)
                print(
                    f"{record.get('timestamp', '')}  "
                    f"{record.get('kind', ''):10} "
                    f"{record.get('action', ''):18} "
                    f"{format_duration(float(record.get('seconds', 0)), stopwatch=True)}"
                )
            except (ValueError, TypeError):
                print(line)
    except FileNotFoundError:
        print("No timer/stopwatch history yet.")


def microphone() -> None:
    try:
        result = subprocess.run(
            ["wpctl", "get-volume", "@DEFAULT_AUDIO_SOURCE@"],
            capture_output=True, text=True, check=False, timeout=2,
        )
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or "PipeWire source unavailable")
        muted = "[MUTED]" in result.stdout
        level = next((part for part in result.stdout.split() if part.startswith("0.")), "")
        percent = round(float(level) * 100) if level else None
        label = "󰍭 muted" if muted else ("󰍬 " + (f"{percent}%" if percent is not None else ""))
        print(json.dumps({"text": label, "tooltip": "Default microphone input"}))
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired):
        print(json.dumps({"text": "󰍬 ?", "tooltip": "Microphone status unavailable"}))


def open_timer_settings() -> None:
    """Open settings only when the timer is not actively counting down."""
    data = load_state("timer")
    if data.get("started_at") is not None and effective_value("timer", data, time.time()) > 0:
        return
    subprocess.run(
        ["workstation-popup", "timer"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
        timeout=5,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="target", required=True)
    for kind in ("timer", "stopwatch"):
        command = sub.add_parser(kind)
        command.add_argument("action", choices=["show", "waybar", "toggle", "reset", "up", "down", "set", "copy", "popup"])
        command.add_argument("minutes", nargs="?", type=int)
    sub.add_parser("history")
    sub.add_parser("microphone")
    args = parser.parse_args()

    if args.target == "history":
        history()
    elif args.target == "microphone":
        microphone()
    elif args.action in {"show", "waybar"}:
        show(args.target, waybar=(args.action == "waybar"))
    elif args.action == "set":
        if args.target != "timer":
            parser.error("set is only available for the timer")
        if args.minutes is None:
            set_timer_dialog()
        else:
            update(args.target, "set", args.minutes)
    elif args.action == "popup":
        if args.target != "timer":
            parser.error("popup is only available for the timer")
        open_timer_settings()
    elif args.action == "copy":
        if args.target != "stopwatch":
            parser.error("copy is only available for the stopwatch")
        copy_stopwatch()
    else:
        update(args.target, args.action)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError) as error:
        print(f"workstation-panel: {error}", file=sys.stderr)
        raise SystemExit(1)
