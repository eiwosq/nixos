#!/usr/bin/env python3
"""PipeWire default-device indicator and safe device selection dialog."""

from __future__ import annotations

from dataclasses import dataclass
import fcntl
import html
import json
import math
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


DEFAULT = {"volume": "@DEFAULT_AUDIO_SINK@", "mic": "@DEFAULT_AUDIO_SOURCE@"}
DEVICE_CLASS = {"volume": "Audio/Sink", "mic": "Audio/Source"}


def run(*args: str, timeout: float = 3.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, check=False, timeout=timeout)


def output_icon(inspected: str) -> str:
    props = inspected.lower()
    if "bluez" in props or 'device.bus = "bluetooth"' in props:
        return "󰥰"
    if "hdmi" in props or "displayport" in props:
        return "󰍹"
    if "headphone" in props or "headset" in props:
        return "󰋋"
    if 'device.bus = "usb"' in props or "alsa_output.usb-" in props:
        return "󰕓"
    if "alsa_output." in props or "speaker" in props or "built-in" in props:
        return "󰓃"
    return "󰕾"


def parse_volume(raw: str) -> tuple[int, bool] | None:
    match = re.search(r"^Volume:\s+([0-9]+(?:\.[0-9]+)?)(?:\s|$)", raw, re.MULTILINE)
    if not match:
        return None
    value = float(match.group(1)) * 100
    if not math.isfinite(value):
        return None
    return round(value), "[MUTED]" in raw


@dataclass(frozen=True)
class Device:
    ident: int
    serial: str
    name: str
    description: str

    @property
    def identity(self) -> tuple[int, str, str]:
        return self.ident, self.serial, self.name

    @property
    def option(self) -> str:
        return f"{self.ident}: {self.description}"


def devices(target: str) -> list[Device]:
    result = run("pw-dump", timeout=3)
    if result.returncode:
        return []
    try:
        nodes = json.loads(result.stdout)
    except ValueError:
        return []
    found: list[Device] = []
    for node in nodes if isinstance(nodes, list) else []:
        if not isinstance(node, dict) or node.get("type") != "PipeWire:Interface:Node":
            continue
        props = (node.get("info") or {}).get("props") or {}
        if props.get("media.class") != DEVICE_CLASS[target]:
            continue
        ident = node.get("id")
        name = props.get("node.name")
        serial = props.get("object.serial")
        if not isinstance(ident, int) or not isinstance(name, str) or not name or serial is None:
            continue
        if target == "mic" and name.endswith(".monitor"):
            continue
        description = props.get("node.description") or props.get("node.nick") or name
        description = " ".join(str(description).replace("|", " ").replace("!", " ").split())
        found.append(Device(ident, str(serial), name, description))
    return found


def current_device(target: str, choices: list[Device]) -> Device | None:
    result = run("wpctl", "inspect", DEFAULT[target])
    match = re.search(r"(?m)^id\s+(\d+),", result.stdout)
    ident = int(match.group(1)) if result.returncode == 0 and match else None
    return next((device for device in choices if device.ident == ident), None)


def emit_status(target: str) -> None:
    try:
        choices = devices(target)
        current = current_device(target, choices)
        if current is None:
            emit = "󰍬 ?" if target == "mic" else "󰕾 ?"
            print(json.dumps({"text": emit, "tooltip": f"Default {target} device unavailable", "class": "unknown"}))
            return
        level = parse_volume(run("wpctl", "get-volume", str(current.ident)).stdout)
        if level is None:
            raise RuntimeError("Could not read the default device level")
        percent, muted = level
        if target == "volume":
            label = output_icon(run("wpctl", "inspect", str(current.ident)).stdout)
            label = label if muted else f"{label} {percent}%"
            css_class = "muted" if muted else "normal"
            tooltip = f"Output: {current.description}" + (" (muted)" if muted else f" ({percent}%)")
        else:
            dump = run("pw-dump", timeout=3)
            nodes = json.loads(dump.stdout) if dump.returncode == 0 else []
            sources = {
                node.get("id") for node in nodes
                if isinstance(node, dict)
                and node.get("type") == "PipeWire:Interface:Node"
                and (node.get("info") or {}).get("props", {}).get("media.class") == "Audio/Source"
            } if isinstance(nodes, list) else set()
            recording = {
                node.get("id") for node in nodes
                if isinstance(node, dict)
                and node.get("type") == "PipeWire:Interface:Node"
                and (node.get("info") or {}).get("props", {}).get("media.class") == "Stream/Input/Audio"
                and (node.get("info") or {}).get("state") == "running"
            } if isinstance(nodes, list) else set()
            active = any(
                isinstance(link, dict)
                and link.get("type") == "PipeWire:Interface:Link"
                and (link.get("info") or {}).get("output-node-id") in sources
                and (link.get("info") or {}).get("input-node-id") in recording
                and (link.get("info") or {}).get("state") == "active"
                for link in nodes if isinstance(nodes, list)
            )
            label = "󰍭" if muted else "󰍬"
            if muted:
                label += "!"
            css_class = "active" if active else ("muted" if muted else "normal")
            tooltip = f"Input: {current.description}" + (" (muted)" if muted else f" ({percent}%)")
            if active:
                tooltip += "; direct PipeWire capture link active (not proof of audible recording)"
        print(json.dumps({"text": label, "tooltip": tooltip, "class": css_class}, ensure_ascii=False))
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
        print(json.dumps({"text": "󰍬 ?", "tooltip": f"Audio status unavailable: {error}", "class": "unknown"}))


def execute(*args: str) -> bool:
    try:
        return run(*args).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def advanced(target: str) -> None:
    tab = "3" if target == "volume" else "4"
    subprocess.Popen(
        ["pavucontrol", "--tab=" + tab],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def apply(
    target: str,
    shown: Device,
    selected: Device,
    operation: str,
    value: int | None,
    *,
    maximum: int = 100,
) -> str | None:
    available = devices(target)
    current = current_device(target, available)
    selected_now = next((d for d in available if d.identity == selected.identity), None)
    if selected_now is None:
        return "The selected device disconnected. Choose another device."
    if operation == "switch":
        if not execute("wpctl", "set-default", str(selected_now.ident)):
            return "Could not switch the default device."
        return None
    if current is None or current.identity != shown.identity:
        return "The default device changed while the dialog was open. Review the values again."
    if selected_now.identity != current.identity:
        return "Switch to the selected device first."
    if operation == "mute":
        return None if execute("wpctl", "set-mute", str(current.ident), "toggle") else "Could not change mute state."
    if operation == "gain":
        if value is None or isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= maximum:
            return "Invalid volume or gain."
        if maximum not in (100, 150):
            return "Unsupported volume or gain limit."
        limit = f"{maximum / 100:.2f}"
        return None if execute("wpctl", "set-volume", "-l", limit, str(current.ident), f"{value}%") else "Could not set the level."
    return "Unknown audio operation."


def menu(target: str) -> None:
    lock_root = Path.home() / ".cache/workstation-panel"
    lock_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (lock_root / f"{target}-menu.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        error = ""
        while True:
            choices = devices(target)
            current = current_device(target, choices)
            if current is None:
                advanced(target)
                return
            level = parse_volume(run("wpctl", "get-volume", str(current.ident)).stdout)
            if level is None:
                advanced(target)
                return
            percent, muted = level
            choices.sort(key=lambda device: device.identity != current.identity)
            title = "Output" if target == "volume" else "Microphone"
            control = "Volume" if target == "volume" else "Input gain"
            note = html.escape(current.description) + f" — {percent}%"
            if muted:
                note += " (muted)"
            if error:
                note += "\n" + html.escape(error)
            note += "\nSwitching preserves the selected device's existing level."
            options = "!".join(
                ("^" if device.identity == current.identity else "") + device.option
                for device in choices
            )
            result = subprocess.run(
                ["yad", "--form", "--title=" + title, "--text=" + note,
                 "--width=440", "--separator=|",
                 f"--field={control}:SCL", str(min(100, percent)),
                 "--field=Device:CB", options,
                 "--button=Switch:12", "--button=Apply level:0",
                 "--button=" + ("Unmute" if muted else "Mute") + ":14",
                 "--button=Advanced:16", "--button=Close:1"],
                capture_output=True, text=True, check=False, timeout=3600,
            )
            if result.returncode == 16:
                advanced(target)
                return
            if result.returncode not in (0, 12, 14):
                return
            fields = result.stdout.split("|")
            selected = next(
                (device for device in choices if len(fields) >= 2 and device.option == fields[1]),
                None,
            )
            if selected is None:
                error = "Invalid device selection."
                continue
            operation = {0: "gain", 12: "switch", 14: "mute"}[result.returncode]
            value = None
            if operation == "gain":
                try:
                    value = int(float(fields[0]))
                except (ValueError, OverflowError):
                    error = "Invalid level."
                    continue
            error = apply(target, current, selected, operation, value)
            if not error and operation == "switch":
                time.sleep(0.25)
                confirmed = current_device(target, devices(target))
                if confirmed is None or confirmed.identity != selected.identity:
                    error = "The requested default device has not been confirmed yet."


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="target", required=True)
    for target in ("volume", "mic"):
        command = sub.add_parser(target)
        command.add_argument("action", choices=["status", "menu"])
    args = parser.parse_args()
    if args.action == "status":
        emit_status(args.target)
    else:
        menu(args.target)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"workstation-audio: {error}", file=sys.stderr)
        raise SystemExit(1)
