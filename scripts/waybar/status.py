#!/usr/bin/env python3
"""Waybar hardware, device and synchronization indicators."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import urllib.parse
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any


def run(*args: str, timeout: float = 2.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args, capture_output=True, text=True, check=False, timeout=timeout
    )


def emit(text: str, tooltip: str, css_class: str = "") -> None:
    result: dict[str, str] = {"text": text, "tooltip": tooltip}
    if css_class:
        result["class"] = css_class
    print(json.dumps(result, ensure_ascii=False))


def gpu() -> None:
    for path in sorted(Path("/sys/class/drm").glob("card*/device/gpu_busy_percent")):
        try:
            value = path.read_text(encoding="ascii").strip()
            if value.isdigit():
                percent = max(0, min(100, int(value)))
                emit(f"󰢮 {percent}%", "GPU utilization", "normal")
                return
        except OSError:
            continue
    try:
        result = run(
            "nvidia-smi", "--query-gpu=utilization.gpu",
            "--format=csv,noheader,nounits", timeout=1.5,
        )
        values = [line.strip() for line in result.stdout.splitlines()]
        valid = [int(value) for value in values if value.isdigit()]
        if result.returncode == 0 and valid:
            percent = round(sum(valid) / len(valid))
            emit(f"󰢮 {percent}%", "Average NVIDIA GPU utilization", "normal")
            return
    except (OSError, subprocess.TimeoutExpired):
        pass
    emit("", "GPU utilization is unavailable")


def docker() -> None:
    try:
        result = run(
            "docker", "ps", "--filter", "status=running", "--format", "{{.ID}}",
            timeout=2.5,
        )
    except (OSError, subprocess.TimeoutExpired):
        emit("", "Docker is unavailable")
        return
    if result.returncode != 0:
        emit("", "Docker daemon is unavailable")
        return
    count = sum(bool(line.strip()) for line in result.stdout.splitlines())
    if count == 0:
        emit("", "No running Docker containers")
    else:
        emit(f"󰡨 {count}", f"{count} running Docker container(s)", "active")


def _syncthing_config() -> tuple[str, str] | None:
    home = Path.home()
    candidates = [
        Path(os.environ.get("XDG_STATE_HOME", home / ".local/state")) / "syncthing/config.xml",
        Path(os.environ.get("XDG_CONFIG_HOME", home / ".config")) / "syncthing/config.xml",
        Path(os.environ.get("XDG_DATA_HOME", home / ".local/share")) / "syncthing/config.xml",
    ]
    for path in candidates:
        try:
            root = ET.parse(path).getroot()
            key = root.findtext("./gui/apikey", "").strip()
            if key:
                return key, str(path)
        except (OSError, ET.ParseError):
            continue
    return None


def _syncthing_api(key: str, endpoint: str, **params: str) -> dict[str, Any]:
    query = urllib.parse.urlencode(params)
    url = "http://127.0.0.1:8384/rest/" + endpoint
    if query:
        url += "?" + query
    request = urllib.request.Request(url, headers={"X-API-Key": key})
    with urllib.request.urlopen(request, timeout=1.5) as response:
        value = json.load(response)
    if not isinstance(value, dict):
        raise ValueError("unexpected Syncthing response")
    return value


def syncthing() -> None:
    found = _syncthing_config()
    if not found:
        emit("󰓦", "Syncthing configuration or API key not found", "unknown")
        return
    key, _path = found
    try:
        config = _syncthing_api(key, "config")
        local_id = _syncthing_api(key, "system/status").get("myID", "")
        connections = _syncthing_api(key, "system/connections").get("connections", {})
        folders = config.get("folders", [])
        total_bytes = 0
        needed_bytes = 0
        peers = 0
        unknown = False
        syncing = False
        errors = False

        for folder in folders:
            if not isinstance(folder, dict) or folder.get("paused"):
                continue
            folder_id = str(folder.get("id", ""))
            if not folder_id:
                continue
            state = _syncthing_api(key, "db/status", folder=folder_id)
            errors |= bool(state.get("error") or state.get("errors", 0))
            syncing |= state.get("state") == "syncing"
            total_bytes += int(state.get("globalBytes", 0) or 0)
            needed_bytes += int(state.get("needBytes", 0) or 0)
            for device in folder.get("devices", []):
                if not isinstance(device, dict):
                    continue
                device_id = str(device.get("deviceID", ""))
                if not device_id or device_id == local_id:
                    continue
                peers += 1
                connection = connections.get(device_id, {})
                if not connection.get("connected"):
                    unknown = True
                    continue
                completion = _syncthing_api(
                    key, "db/completion", folder=folder_id, device=device_id
                )
                total_bytes += int(completion.get("globalBytes", 0) or 0)
                needed_bytes += int(completion.get("needBytes", 0) or 0)

        if errors:
            emit("󰓦 !", "Syncthing reports a folder error", "error")
        elif not folders:
            emit("󰓦", "Syncthing has no configured folders", "unknown")
        elif peers == 0:
            emit("󰓦", "No remote Syncthing devices are configured", "unknown")
        elif unknown:
            emit("󰓦", f"Waiting for {peers} remote folder connection(s)", "unknown")
        else:
            percent = 100 if total_bytes <= 0 else max(
                0, min(100, round(100 * (total_bytes - needed_bytes) / total_bytes))
            )
            if needed_bytes:
                percent = min(percent, 99)
            css_class = "syncing" if syncing else ("idle" if percent == 100 else "pending")
            emit(f"󰓦 {percent}%", f"Syncthing folder completion: {percent}%", css_class)
    except (OSError, ValueError, TypeError, KeyError, urllib.error.URLError, TimeoutError):
        emit("󰓦", "Syncthing API is unavailable", "unknown")


def phone() -> None:
    try:
        result = run("kdeconnect-cli", "--list-available", "--id-only", timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        emit("󰄜", "KDE Connect is unavailable", "unknown")
        return
    ids = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if result.returncode != 0 or not ids:
        emit("󰄜", "No available KDE Connect device", "unknown")
        return

    values: list[tuple[int, bool, str]] = []
    for ident in ids:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", ident):
            continue
        path = f"/modules/kdeconnect/devices/{ident}/battery"
        try:
            charge = run(
                "busctl", "--user", "get-property", "org.kde.kdeconnect",
                path, "org.kde.kdeconnect.device.battery", "charge", timeout=1.5,
            )
            charging = run(
                "busctl", "--user", "get-property", "org.kde.kdeconnect",
                path, "org.kde.kdeconnect.device.battery", "isCharging", timeout=1.5,
            )
            if charging.returncode != 0:
                charging = run(
                    "busctl", "--user", "get-property", "org.kde.kdeconnect",
                    path, "org.kde.kdeconnect.device.battery", "charging", timeout=1.5,
                )
            match = re.search(r"\b(\d{1,3})\s*$", charge.stdout)
            if charge.returncode == 0 and match:
                percent = int(match.group(1))
                if 0 <= percent <= 100:
                    values.append((percent, "b true" in charging.stdout, ident))
        except (OSError, subprocess.TimeoutExpired):
            continue

    if not values:
        emit("󰄜", f"{len(ids)} KDE Connect device(s) available", "unknown")
        return
    percent, charging, _ident = values[0]
    css_class = "charging" if charging else ("critical" if percent <= 15 else "normal")
    icon = "󰄜"
    emit(f"{icon} {percent}%", f"KDE Connect battery: {percent}%", css_class)


def camera(details: bool = False) -> None:
    devices = sorted(Path("/dev").glob("video[0-9]*"))
    try:
        dump = run("pw-dump", timeout=2.0)
        nodes = json.loads(dump.stdout) if dump.returncode == 0 else []
    except (OSError, ValueError, subprocess.TimeoutExpired):
        nodes = []
    sources = [
        node for node in nodes if isinstance(node, dict)
        and node.get("type") == "PipeWire:Interface:Node"
        and (node.get("info") or {}).get("props", {}).get("media.class") == "Video/Source"
    ] if isinstance(nodes, list) else []
    active = any((node.get("info") or {}).get("state") == "running" for node in sources)
    users: list[str] = []
    for device in devices:
        try:
            result = run("fuser", str(device), timeout=1.0)
            if result.returncode == 0 and result.stdout.strip():
                users.append(f"{device.name}: {result.stdout.strip()}")
        except (OSError, subprocess.TimeoutExpired):
            continue
    if details:
        text = "V4L2 access: " + ("; ".join(users) if users else "none detected")
        text += "\nPipeWire video sources: " + str(len(sources))
        text += "\nActive PipeWire source: " + ("yes" if active else "no")
        subprocess.run(
            ["yad", "--info", "--title=Camera status", "--text=" + text, "--button=gtk-close:0"],
            check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        return
    if not devices and not sources:
        emit("", "No camera device detected")
    elif active:
        emit("󰄀", "A PipeWire video source is running", "active")
    elif users:
        emit("󰄀", "A process has a V4L2 device open; this does not prove capture", "busy")
    else:
        emit("󰄀", "Camera device available", "normal")


def battery_payload(items: list[tuple[int, str]]) -> dict[str, str]:
    if not items:
        return {"text": "", "tooltip": "No battery detected", "class": "unknown"}
    percent = max(0, min(100, round(sum(value for value, _state in items) / len(items))))
    charging = any(state.casefold() == "charging" for _value, state in items)
    icons = ["󰁺", "󰁻", "󰁼", "󰁽", "󰁾", "󰁿", "󰂀", "󰂁", "󰂂", "󰁹"]
    icon = "󰂄" if charging else icons[min(9, percent // 10)]
    css_class = "charging" if charging else ("critical" if percent <= 15 else ("warning" if percent <= 30 else "normal"))
    label = f"{icon} {percent}%"
    tooltip = f"Average battery charge: {percent}% across {len(items)} device(s)"
    if charging:
        tooltip += "; charging"
    return {"text": label, "tooltip": tooltip, "class": css_class}


def battery() -> None:
    found: list[tuple[int, str]] = []
    for path in sorted(Path("/sys/class/power_supply").glob("*")):
        try:
            if (path / "type").read_text(encoding="ascii").strip() != "Battery":
                continue
            raw = (path / "capacity").read_text(encoding="ascii").strip()
            if raw.isdigit() and 0 <= int(raw) <= 100:
                state = (path / "status").read_text(encoding="ascii").strip()
                found.append((int(raw), state))
        except OSError:
            continue
    payload = battery_payload(found)
    emit(payload["text"], payload["tooltip"], payload["class"])


def power_profile(menu: bool = False) -> None:
    if menu:
        try:
            listing = run("powerprofilesctl", "list", timeout=2)
            current = run("powerprofilesctl", "get", timeout=2).stdout.strip()
            choices = [
                match.group(1) for line in listing.stdout.splitlines()
                if (match := re.match(r"^\s*\*?\s*(performance|balanced|power-saver):", line))
            ]
            if not choices:
                emit("", "No power profiles are available")
                return
            selected = subprocess.run(
                ["yad", "--list", "--title=Power profile (" + current + ")",
                 "--column=Profile", "--separator=", "--no-headers", *choices],
                capture_output=True, text=True, check=False, timeout=3600,
            )
            choice = selected.stdout.strip()
            if selected.returncode == 0 and choice in choices:
                applied = run("powerprofilesctl", "set", choice, timeout=3)
                if applied.returncode:
                    raise RuntimeError(applied.stderr.strip() or "profile change failed")
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
            subprocess.run(
                ["notify-send", "Power profile", str(error)],
                check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        return
    try:
        result = run("powerprofilesctl", "get", timeout=1.5)
        profile = result.stdout.strip()
        if result.returncode != 0 or profile not in {"performance", "balanced", "power-saver"}:
            emit("", "Power profile is unavailable")
            return
        icons = {"performance": "󰓅", "balanced": "󰾅", "power-saver": "󰾆"}
        emit(icons[profile], f"Power profile: {profile}", profile)
    except (OSError, subprocess.TimeoutExpired):
        emit("", "Power profile service is unavailable")


def tray() -> None:
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    count_path = runtime / "workstation-waybar" / "overflow-count"
    try:
        count = max(0, int(count_path.read_text(encoding="ascii").strip()))
    except (OSError, ValueError):
        count = 0
    state = "active" if count else "idle"
    emit("›", f"Manage tray icons; {count} currently hidden", state)


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="module", required=True)
    for name in ("gpu", "docker", "syncthing", "phone", "camera", "power-profile", "tray", "battery"):
        command = sub.add_parser(name)
        if name == "camera":
            command.add_argument("action", nargs="?", choices=["show", "details"], default="show")
        elif name == "power-profile":
            command.add_argument("action", nargs="?", choices=["show", "menu"], default="show")
    args = parser.parse_args()
    if args.module == "battery":
        battery()
    elif args.module == "tray":
        tray()
    elif args.module == "gpu":
        gpu()
    elif args.module == "docker":
        docker()
    elif args.module == "syncthing":
        syncthing()
    elif args.module == "phone":
        phone()
    elif args.module == "camera":
        camera(args.action == "details")
    elif args.module == "power-profile":
        power_profile(args.action == "menu")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
