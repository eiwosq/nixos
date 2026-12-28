#!/usr/bin/env python3
"""BlueZ status and paired-device control for the workstation Waybar panel."""
from __future__ import annotations
import argparse
import json
import os
import re
import subprocess
import sys
import time
from typing import Any

ICON_ON = "󰂯"
ICON_CONNECTED = "󰂱"
ICON_OFF = "󰂲"
_MAC_RE = re.compile(r"^[0-9A-F]{2}(?::[0-9A-F]{2}){5}$", re.IGNORECASE)
_DEVICE_RE = re.compile(r"^Device\s+([0-9A-F]{2}(?::[0-9A-F]{2}){5})\s+(.+?)\s*$", re.IGNORECASE)
_ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")


class BluetoothError(RuntimeError):
    """Base error for BlueZ command and state failures."""


class NoControllerError(BluetoothError):
    """Raised when BlueZ has no available default controller."""


def clean_output(value: str) -> str:
    return _ANSI_RE.sub("", value).strip()


def run_ctl(*arguments: str, timeout: float = 8.0) -> str:
    env = os.environ.copy()
    env.update({"LC_ALL": "C", "LANG": "C", "NO_COLOR": "1"})
    try:
        result = subprocess.run(
            ["bluetoothctl", *arguments], capture_output=True, text=True,
            encoding="utf-8", errors="replace", check=False, timeout=timeout, env=env,
        )
    except FileNotFoundError:
        raise BluetoothError("bluetoothctl is not installed") from None
    except subprocess.TimeoutExpired:
        raise BluetoothError(f"bluetoothctl {' '.join(arguments)} timed out") from None

    stdout = clean_output(result.stdout)
    combined = clean_output("\n".join(part for part in (result.stdout, result.stderr) if part))
    if "no default controller available" in combined.lower() or "no controller available" in combined.lower():
        raise NoControllerError("No Bluetooth controller is available")
    if result.returncode != 0:
        raise BluetoothError(combined or f"bluetoothctl {' '.join(arguments)} failed")
    return stdout


def parse_boolean_property(output: str, property_name: str) -> bool | None:
    match = re.search(
        rf"^\s*{re.escape(property_name)}:\s*(yes|no)\s*$",
        output, flags=re.IGNORECASE | re.MULTILINE,
    )
    return None if match is None else match.group(1).lower() == "yes"


def parse_powered(output: str) -> bool:
    if "no default controller available" in output.lower():
        raise NoControllerError("No Bluetooth controller is available")
    powered = parse_boolean_property(output, "Powered")
    if powered is None:
        raise BluetoothError("BlueZ did not report the controller power state")
    return powered


def parse_paired_devices(output: str) -> list[dict[str, str]]:
    devices: list[dict[str, str]] = []
    seen: set[str] = set()
    for line in output.splitlines():
        match = _DEVICE_RE.match(line.strip())
        if match is None:
            continue
        address, name = match.groups()
        normalized = address.upper()
        if normalized not in seen:
            seen.add(normalized)
            devices.append({"address": normalized, "name": name.strip()})
    return devices


def parse_device_info(output: str) -> dict[str, Any]:
    alias_match = re.search(r"^\s*Alias:\s*(.*?)\s*$", output, re.IGNORECASE | re.MULTILINE)
    name_match = re.search(r"^\s*Name:\s*(.*?)\s*$", output, re.IGNORECASE | re.MULTILINE)
    icon_match = re.search(r"^\s*Icon:\s*(.*?)\s*$", output, re.IGNORECASE | re.MULTILINE)
    battery_match = re.search(
        r"^\s*Battery Percentage:\s*(?:0x[0-9a-f]+\s*)?\((\d{1,3})\)\s*$",
        output, re.IGNORECASE | re.MULTILINE,
    )
    battery_percent = int(battery_match.group(1)) if battery_match else None
    if battery_percent is not None and not 0 <= battery_percent <= 100:
        battery_percent = None
    return {
        "name": (alias_match.group(1) if alias_match else "") or (name_match.group(1) if name_match else ""),
        "icon": icon_match.group(1).strip().lower() if icon_match else "",
        "connected": parse_boolean_property(output, "Connected") is True,
        "battery_percent": battery_percent,
    }


def validate_address(value: str) -> str:
    address = value.upper()
    if not _MAC_RE.fullmatch(address):
        raise BluetoothError("Device address must be a Bluetooth MAC address")
    return address


def unavailable_snapshot(reason: str) -> dict[str, Any]:
    return {"available": False, "powered": False, "devices": [], "error": reason}


def snapshot() -> dict[str, Any]:
    powered = parse_powered(run_ctl("show"))
    devices = parse_paired_devices(run_ctl("devices", "Paired"))
    enriched: list[dict[str, Any]] = []
    for device in devices:
        try:
            info = parse_device_info(run_ctl("info", device["address"], timeout=3.0))
        except BluetoothError:
            # A paired device can disappear while the snapshot is being collected.
            info = {"name": "", "icon": "", "connected": False, "battery_percent": None}
        enriched.append({
            "address": device["address"],
            "name": info["name"] or device["name"] or device["address"],
            "icon": info["icon"],
            "connected": info["connected"] if powered else False,
            "battery_percent": info["battery_percent"],
        })
    return {"available": True, "powered": powered, "devices": enriched}


def safe_snapshot() -> dict[str, Any]:
    try:
        return snapshot()
    except BluetoothError as error:
        return unavailable_snapshot(str(error))


def status_payload(state: dict[str, Any]) -> dict[str, str]:
    if not state.get("available"):
        return {
            "text": ICON_OFF,
            "tooltip": state.get("error") or "Bluetooth controller unavailable",
            "class": "unavailable",
            "alt": "unavailable",
        }
    if not state.get("powered"):
        return {"text": ICON_OFF, "tooltip": "Bluetooth is off", "class": "off", "alt": "off"}

    connected = [device for device in state.get("devices", []) if device.get("connected")]
    tooltip = f"{len(connected)} connected"
    if connected:
        names = []
        for device in connected:
            name = device.get("name") or device["address"]
            battery = device.get("battery_percent")
            if isinstance(battery, int) and 0 <= battery <= 100:
                name += f" ({battery}%)"
            names.append(name)
        tooltip += "\n" + "\n".join(names)
    else:
        tooltip += "\nNo connected devices"
    return {
        "text": ICON_CONNECTED if connected else ICON_ON,
        "tooltip": tooltip,
        "class": "connected" if connected else "on",
        "alt": "connected" if connected else "on",
    }


def set_power(requested: str) -> dict[str, Any]:
    current = parse_powered(run_ctl("show"))
    desired = not current if requested == "toggle" else requested == "on"
    if current == desired:
        return snapshot()
    run_ctl("power", "on" if desired else "off")
    for _ in range(8):
        if parse_powered(run_ctl("show")) == desired:
            return snapshot()
        time.sleep(0.25)
    raise BluetoothError("BlueZ did not apply the requested power state")


def set_connection(action: str, raw_address: str) -> dict[str, Any]:
    address = validate_address(raw_address)
    paired = {device["address"] for device in parse_paired_devices(run_ctl("devices", "Paired"))}
    if address not in paired:
        raise BluetoothError("Only previously paired devices can be connected or disconnected")
    desired = action == "connect"
    run_ctl(action, address, timeout=25.0)
    for _ in range(12):
        try:
            info = parse_device_info(run_ctl("info", address, timeout=3.0))
        except BluetoothError:
            info = {"connected": False}
        if info["connected"] is desired:
            return snapshot()
        time.sleep(0.25)
    state = "connected" if desired else "disconnected"
    raise BluetoothError(f"BlueZ did not confirm that the device became {state}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    status_parser = commands.add_parser("status", help="show controller state")
    status_parser.add_argument("--waybar", action="store_true", help="emit Waybar JSON")
    commands.add_parser("list", help="list paired devices and connection state")
    power_parser = commands.add_parser("power", help="change controller power")
    power_parser.add_argument("state", choices=("on", "off", "toggle"))
    for name in ("connect", "disconnect"):
        action_parser = commands.add_parser(name, help=f"{name} a paired device")
        action_parser.add_argument("address")
    args = parser.parse_args(argv)
    try:
        if args.command == "status":
            result: Any = status_payload(safe_snapshot())
        elif args.command == "list":
            result = safe_snapshot()
        elif args.command == "power":
            result = set_power(args.state)
        else:
            result = set_connection(args.command, args.address)
    except BluetoothError as error:
        print(f"workstation-bluetooth: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
