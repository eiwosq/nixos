"""Compact controls for the currently selected WirePlumber audio device."""
from dataclasses import dataclass
import fcntl
import html
import math
import re
import subprocess
import time


DEFAULT = {"volume": "@DEFAULT_AUDIO_SINK@", "mic": "@DEFAULT_AUDIO_SOURCE@"}
DEVICE_CLASS = {"volume": "Audio/Sink", "mic": "Audio/Source"}


@dataclass(frozen=True)
class Device:
    ident: int
    serial: str
    name: str
    description: str

    @property
    def identity(self):
        # PipeWire can reuse a numeric ID when a node disappears.
        return self.ident, self.serial, self.name

    @property
    def option(self):
        return f"{self.ident}: {self.description}"


def output_icon(inspected):
    props = inspected.lower()
    if "bluez" in props or 'device.bus = "bluetooth"' in props:
        return "󰋋"
    if "hdmi" in props or "displayport" in props:
        return "󰍹"
    if "headphone" in props or "headset" in props:
        return "󰋋"
    if 'device.bus = "usb"' in props or "alsa_output.usb-" in props:
        return "󰕓"
    if "alsa_output." in props or "speaker" in props or "built-in" in props:
        return "󰓃"
    return "󰕾"  # generic if the transport cannot be determined


def label(inspected, percent, muted):
    icon = output_icon(inspected)
    return "%{F#5C6370}" + icon + "󰝟%{F-}" if muted else icon + f"{percent:3d}%"


def parse_volume(raw):
    match = re.search(r"^Volume:\s+([0-9]+(?:\.[0-9]+)?)(?:\s|$)", raw)
    if not match:
        return None
    value = float(match.group(1)) * 100
    if not math.isfinite(value):
        return None
    return round(value), "[MUTED]" in raw


def devices(json_run, target):
    nodes = json_run("pw-dump")
    result = []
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
        # A sink monitor is not a microphone; advanced controls remain available.
        if target == "mic" and name.endswith(".monitor"):
            continue
        description = props.get("node.description") or props.get("node.nick") or name
        description = " ".join(str(description).replace("|", " ").replace("!", " ").split())
        result.append(Device(ident, str(serial), name, description))
    return result


def inspected_id(inspected):
    match = re.search(r"(?m)^id\s+(\d+),", inspected)
    return int(match.group(1)) if match else None


def current_device(run, choices, target):
    ident = inspected_id(run("wpctl", "inspect", DEFAULT[target]))
    return next((d for d in choices if d.ident == ident), None)


def execute(*args):
    try:
        return subprocess.run(args, capture_output=True, timeout=3).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def advanced(launch, target):
    # pavucontrol tabs are one-based: Output Devices = 3, Input Devices = 4.
    launch("pavucontrol", "--tab=" + ("3" if target == "volume" else "4"))


def action(run, json_run, target, shown, chosen, operation, value=None, change=execute):
    """Apply exactly one operation. Return an error message or None."""
    available = devices(json_run, target)
    selected = next((d for d in available if d.identity == chosen.identity), None)
    if selected is None:
        return "The selected device disconnected. Choose an available device."
    if operation == "switch":
        if not change("wpctl", "set-default", str(selected.ident)):
            return "Could not switch the default device."
        return None

    # Gain and mute affect the shown CURRENT device, never a newly selected one.
    # Also refuse an old dialog if the system default changed externally.
    current = current_device(run, available, target)
    if current is None or current.identity != shown.identity:
        return "The current device changed. Review its settings again."
    if selected.identity != current.identity:
        return "Switch to the selected device first."
    if operation == "mute":
        if not change("wpctl", "set-mute", str(current.ident), "toggle"):
            return "Could not change mute state."
    elif operation == "gain":
        if not isinstance(value, int) or not 0 <= value <= 100:
            return "Invalid volume or gain."
        if not change("wpctl", "set-volume", "-l", "1.0", str(current.ident), f"{value}%"):
            return "Could not change the volume or gain."
    else:
        return "Unknown audio operation."
    return None


def await_default(run, json_run, target, device):
    # WirePlumber may update the default asynchronously.
    for attempt in range(6):
        current = current_device(run, devices(json_run, target), target)
        if current is not None and current.identity == device.identity:
            return True
        if attempt < 5:
            time.sleep(0.15)
    return False


def show_menu(run, json_run, target, launch):
    title = "Output" if target == "volume" else "Microphone"
    control = "Volume" if target == "volume" else "Input gain"
    error = ""
    while True:
        choices = devices(json_run, target)
        current = current_device(run, choices, target)
        if current is None:
            advanced(launch, target)
            return
        volume = parse_volume(run("wpctl", "get-volume", str(current.ident)))
        if volume is None:
            advanced(launch, target)
            return
        percent, muted = volume
        choices.sort(key=lambda d: d.identity != current.identity)
        note = html.escape(current.description) + f" — {percent}%"
        if muted:
            note += " (muted)"
        if error:
            note += "\\n" + html.escape(error)
        note += "\\nSwitching preserves the selected device's existing level."
        try:
            result = subprocess.run(["yad", "--form", "--title=" + title,
                "--text=" + note, "--width=420", "--separator=|",
                "--field=" + control + ":SCL", str(min(100, percent)),
                "--field=Device:CB", "!".join(("^" if d.identity == current.identity else "") + d.option for d in choices),
                "--button=Switch:12", "--button=Apply level:0",
                "--button=" + ("Unmute" if muted else "Mute") + ":14",
                "--button=" + ("Live input levels" if target == "mic" else "Advanced") + ":16",
                "--button=Close:1"], capture_output=True, text=True)
        except OSError:
            advanced(launch, target)
            return
        if result.returncode == 16:
            advanced(launch, target)
            return
        if result.returncode not in (0, 12, 14):
            return
        fields = result.stdout.split("|")
        selected = next((d for d in choices if len(fields) >= 2 and d.option == fields[1]), None)
        if selected is None:
            error = "Invalid device selection."
            continue
        operation = {0: "gain", 12: "switch", 14: "mute"}[result.returncode]
        value = None
        if operation == "gain":
            try:
                value = int(float(fields[0]))
            except (ValueError, OverflowError):
                error = "Invalid volume or gain."
                continue
        error = action(run, json_run, target, current, selected, operation, value)
        if not error and operation == "switch":
            if not await_default(run, json_run, target, selected):
                error = "Default change not confirmed yet. Check the current device."
        # Re-read the graph and device-specific level after every action.


def menu(run, json_run, target, launch, root):
    # Rapid repeated panel clicks must not open overlapping device dialogs.
    with (root / (target + "-menu.lock")).open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        show_menu(run, json_run, target, launch)
