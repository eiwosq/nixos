#!/usr/bin/env python3
"""Polybar status and actions; mutable state stays outside the Nix store."""
import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import integrations
import unicodedata
import html
import audio_menu
import display_menu

ROOT = Path(os.environ["XDG_RUNTIME_DIR"]) / "workstation-panel"
ROOT.mkdir(mode=0o700, exist_ok=True)
KEYS = ("1", "2", "3", "F1", "F2", "F3", "4", "5", "6")


def run(*args, timeout=3):
    try:
        result = subprocess.run(args, text=True, capture_output=True, timeout=timeout)
        return result.stdout.strip() if result.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def launch(*args):
    try:
        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except OSError:
        pass


@contextlib.contextmanager
def state(name, default):
    path = ROOT / (name + ".json")
    with (ROOT / (name + ".lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            data = json.loads(path.read_text())
        except (OSError, ValueError):
            data = default.copy()
        yield data
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data))
        tmp.replace(path)


def fmt(seconds, hours=False):
    s = max(0, int(seconds))
    if hours:
        return f"{s//3600:02}:{s//60%60:02}:{s%60:02}"
    if s < 6000:
        return f"{s//60:02}:{s%60:02}"
    if s >= 360000:
        return "100h+"
    return f"{s//3600:02}h{s//60%60:02}"


def clock(kind, action="show"):
    timer = kind == "timer"
    default = {"value": 2100 if timer else 0, "preset": 2100, "started": None}
    notify = False
    copy = None
    if timer and action == "set":
        # The dialog must not hold the lock while waiting for input.
        answer = run("yad", "--entry", "--title=Timer", "--text=Minutes (1–1440)",
                     timeout=3600)
        if not answer.isdigit() or not 1 <= int(answer) <= 1440:
            return
        action = "set:" + answer
    with state(kind, default) as data:
        now = time.monotonic()
        start = data["started"]
        elapsed = max(0, now - start) if start is not None else 0
        value = data["value"] + (-elapsed if timer else elapsed)
        if timer and value <= 0 and start is not None:
            value = 0
            data.update(value=0, started=None)
            notify = True
        if action == "toggle":
            if data["started"] is None:
                if timer and value <= 0:
                    value = data["preset"]
                data.update(value=value, started=now)
            else:
                data.update(value=value, started=None)
        elif action == "reset":
            data.update(value=data["preset"] if timer else 0, started=None)
        elif action in ("up", "down"):
            delta = (60 if timer else 1) * (1 if action == "up" else -1)
            value = max(0, min(86400 if timer else 359999, value + delta))
            running = data["started"] is not None
            data.update(value=value, started=now if running else None)
            if timer and not running and value > 0:
                data["preset"] = value
        elif action.startswith("set:") and timer:
            value = int(action.split(":")[1]) * 60
            data.update(value=value, preset=value, started=None)
        elif action == "copy" and not timer:
            copy = fmt(value, True)
        if action == "show":
            marker = "▶" if data["started"] is not None else "Ⅱ"
            # Round countdown up, stopwatch down.
            display = int(value + 0.999999) if timer else int(value)
            idle = data["started"] is None and value == (data["preset"] if timer else 0)
            color = "#E06C75" if timer and value <= 0 else "#5C6370" if idle else "#ABB2BF" if data["started"] is not None else "#E5C07B"
            print("%{F" + color + "}" + ("󰔛 " if timer else "󰓅 ") + fmt(display) + "%{F-}")
    if notify:
        launch("notify-send", "-u", "critical", "Timer", "Time is up")
    if copy is not None:
        subprocess.run(["xclip", "-selection", "clipboard"], input=copy,
                       text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def json_run(*args):
    try:
        return json.loads(run(*args))
    except ValueError:
        return []


def workspace(action="show"):
    if action == "menu":
        result = run("yad", "--list", "--title=Workspace", "--column=Workspace",
                     "--separator=", "--no-headers", *KEYS, timeout=3600)
        if result in KEYS:
            run("i3-msg", f'workspace "{KEYS.index(result)+1}:{result}"')
    else:
        workspaces = json_run("i3-msg", "-t", "get_workspaces")
        for ws in workspaces:
            if ws.get("focused"):
                print(ws["name"].split(":", 1)[-1])
                return
        print("")


def read(path, default=""):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return default


def load_label(icon, value, warning=70):
    value = max(0, min(100, int(value)))
    color = "#E06C75" if value >= 90 else "#E5C07B" if value >= warning else "#ABB2BF"
    return "%{F" + color + "}" + f"{icon}{value:3d}%" + "%{F-}"


def cpu():
    fields = read("/proc/stat").splitlines()
    if not fields:
        return "\u00a0\u00a0󰻠\u00a0\u00a0"
    try:
        values = list(map(int, fields[0].split()[1:9]))
        total = sum(values)
        idle = values[3] + values[4]
    except (ValueError, IndexError):
        return " 󰻠   "
    with state("cpu", {}) as data:
        dt = total - data.get("total", total)
        di = idle - data.get("idle", idle)
        data.update(total=total, idle=idle)
    return load_label("󰻠", round(100 * (dt-di)/dt)) if dt > 0 else "\u00a0\u00a0󰻠\u00a0\u00a0"


def ram():
    try:
        values = {line.split(":")[0]: int(line.split()[1]) for line in read("/proc/meminfo").splitlines()}
        return load_label("󰍛", round(100 * (1-values["MemAvailable"]/values["MemTotal"])), 75)
    except (ValueError, KeyError, IndexError, ZeroDivisionError):
        return "\u00a0\u00a0󰍛\u00a0\u00a0"


def gpu():
    for path in sorted(Path("/sys/class/drm").glob("card*/device/gpu_busy_percent")):
        value = read(path)
        if value.isdigit():
            return load_label("󰢮", int(value))
    value = run("nvidia-smi", "--query-gpu=utilization.gpu",
                "--format=csv,noheader,nounits").splitlines()
    if value and value[0].strip().isdigit():
        return load_label("󰢮", int(value[0]))
    return "\u00a0\u00a0󰢮\u00a0\u00a0"


def network():
    routes = json_run("ip", "-j", "route", "show", "default")
    routes = routes if isinstance(routes, list) else []
    routes = sorted((r for r in routes if r.get("dev")),
                    key=lambda r: r.get("metric", 0))
    if not routes:
        return "", 0, 0
    iface = routes[0]["dev"]
    base = Path("/sys/class/net") / iface / "statistics"
    try:
        rx, tx = (int(read(base / name)) for name in ("rx_bytes", "tx_bytes"))
    except ValueError:
        return iface, 0, 0
    with state("network", {}) as data:
        now = time.monotonic()
        dt = now - data.get("at", now)
        if data.get("iface") == iface and dt > 0:
            down = max(0, rx - data["rx"]) / dt
            up = max(0, tx - data["tx"]) / dt
        else:
            down = up = 0
        data.update(iface=iface, at=now, rx=rx, tx=tx)
    return iface, down, up


def speed(value):
    return f"{min(value / 1000000, 9999.9):6.1f}"


def battery():
    items = []
    for p in sorted(Path("/sys/class/power_supply").glob("*")):
        if read(p / "type") == "Battery":
            cap = read(p / "capacity")
            if cap.isdigit():
                items.append((int(cap), read(p / "status")))
    if not items:
        return ""
    percent = round(sum(c for c, _ in items) / len(items))
    charging = any(s == "Charging" for _, s in items)
    return ("󰂄" if charging else ["󰁺", "󰁻", "󰁼", "󰁽", "󰁾", "󰁿", "󰂀", "󰂁", "󰂂", "󰁹"][min(9, percent // 10)]) + f"{percent:3d}%"


def power_menu():
    choices = [m.group(1) for line in run("powerprofilesctl", "list").splitlines()
               if (m := re.match(r"^\s*\*?\s*(performance|balanced|power-saver):", line))]
    if not choices:
        launch("notify-send", "Power profiles", "No power profile available")
        return
    current = run("powerprofilesctl", "get")
    chosen = run("yad", "--list", "--title=Power profile (" + current + ")",
                 "--column=Profile", "--separator=", "--no-headers", *choices, timeout=3600)
    if chosen in choices:
        result = subprocess.run(["powerprofilesctl", "set", chosen],
                                capture_output=True, text=True)
        if result.returncode:
            launch("notify-send", "Power profile", result.stderr.strip())


def brightness(action="show"):
    if action == "menu":
        display_menu.menu(run, launch)
        return ""
    # Prefer actual backlight. DDC is optional and may be inaccessible in VMs.
    device = next(iter(sorted(Path("/sys/class/backlight").glob("*"))), None)
    if device is not None:
        cmd = ("brightnessctl", "--device", device.name)
        if action != "show":
            run(*cmd, "set", "+5%" if action == "up" else "5%-")
            return ""
        current, maximum = run(*cmd, "get"), run(*cmd, "max")
        if current.isdigit() and maximum.isdigit() and int(maximum):
            return integrations.brightness_label(round(int(current)*100/int(maximum)))
        return ""
    # Do not probe DDC in a VM or on systems with no I2C device.
    if not list(Path("/dev").glob("i2c-*")):
        percent = display_menu.fallback(run, action)
        return integrations.brightness_label(percent) if percent is not None else ""
    result = run("ddcutil", "--display", "1", "getvcp", "10", "--brief", timeout=4)
    match = re.search(r"VCP\s+10\s+C\s+(\d+)\s+(\d+)", result)
    if not match:
        percent = display_menu.fallback(run, action)
        return integrations.brightness_label(percent) if percent is not None else ""
    current, maximum = map(int, match.groups())
    if not maximum:
        return ""
    if action != "show":
        target = min(maximum, max(0, current + (1 if action == "up" else -1)
                                  * max(1, round(maximum * .05))))
        run("ddcutil", "--display", "1", "setvcp", "10", str(target), timeout=4)
        return ""
    return integrations.brightness_label(round(current*100/maximum))


def audio(target, action="show"):
    dev = "@DEFAULT_AUDIO_SINK@" if target == "volume" else "@DEFAULT_AUDIO_SOURCE@"
    if action == "menu":
        audio_menu.menu(run, json_run, target, launch, ROOT)
        return ""
    if action == "toggle":
        run("wpctl", "set-mute", dev, "toggle")
        return ""
    if action in ("up", "down"):
        run("wpctl", "set-volume", "-l", "1.0", dev,
            "5%+" if action == "up" else "5%-")
        return ""
    # Resolve the default once, so the icon and level refer to the same node.
    inspected = run("wpctl", "inspect", dev)
    ident = audio_menu.inspected_id(inspected)
    if ident is None:
        return ""
    volume = audio_menu.parse_volume(run("wpctl", "get-volume", str(ident)))
    if volume is None:
        return ""
    percent, muted = volume
    if target == "mic":
        return integrations.microphone(run, json_run, muted)
    return audio_menu.label(inspected, percent, muted)


def fixed_name(value, width):
    value = " ".join(value.replace("%", "％").split())
    def cells(c):
        if unicodedata.combining(c) or unicodedata.category(c) in ("Cf", "Mn", "Me"):
            return 0
        return 2 if unicodedata.east_asian_width(c) in ("W", "F") else 1
    total = sum(map(cells, value))
    # A plain space at the end of command output may be trimmed by the bar.
    # NBSP is one cell in our font and survives ASCII whitespace trimming.
    padding = "\u00a0"
    if total <= width:
        return value + padding * (width - total)
    out = ""
    used = 0
    for c in value:
        n = cells(c)
        if used + n > width - 1:
            break
        out += c
        used += n
    return out + "…" + padding * (width - used - 1)


def music(action="show"):
    if action == "open":
        launch("wezterm", "start", "--", "rmpc")
        return ""
    if action == "menu":
        title = html.escape(run("playerctl", "metadata", "title") or "No track")
        artist = html.escape(run("playerctl", "metadata", "artist"))
        loop = html.escape(run("playerctl", "loop") or "?")
        shuffle = html.escape(run("playerctl", "shuffle") or "?")
        choice = subprocess.run(["yad", "--title=Music", "--text=" + title + "\\n" + artist +
                                 "\\nRepeat: " + loop + " | Shuffle: " + shuffle,
                                 "--button=Previous:10", "--button=Play/Pause:11",
                                 "--button=Stop:12", "--button=Next:13",
                                 "--button=Repeat:14", "--button=Shuffle:15",
                                 "--button=Close:0"], check=False).returncode
        commands = {10: ("previous",), 11: ("play-pause",), 12: ("stop",), 13: ("next",),
                    14: ("loop", {"None": "Playlist", "Playlist": "Track", "Track": "None"}.get(loop, "None")),
                    15: ("shuffle", "Toggle")}
        if choice in commands:
            run("playerctl", *commands[choice])
        return ""
    if action in ("volume-up", "volume-down"):
        run("playerctl", "volume", "0.05+" if action == "volume-up" else "0.05-")
        return ""
    if action != "show":
        run("playerctl", action)
        return ""
    status = run("playerctl", "status")
    if not status or status == "Stopped":
        return "%{F#5C6370}" + "\u00a0"*6 + "󰝛" + "\u00a0"*7 + "%{F-}"
    title = run("playerctl", "metadata", "title")
    # Prevent media metadata from injecting Polybar action/format tags.
    title = fixed_name(title or "Music", 12)
    return ("▶ " if status == "Playing" else "%{F#5C6370}Ⅱ%{F-} ") + title


def main():
    module = sys.argv[1]
    action = sys.argv[2] if len(sys.argv) > 2 else "show"
    if module in ("timer", "stopwatch"):
        clock(module, action)
    elif module == "workspace":
        workspace(action)
    elif module == "cpu":
        print(cpu())
    elif module == "ram":
        print(ram())
    elif module == "gpu":
        print(gpu())
    elif module == "speed":
        iface, down, up = network()
        print(f"↓{speed(down)} ↑{speed(up)}" if iface else "%{F#5C6370}↓"+speed(0)+" ↑"+speed(0)+"%{F-}")
    elif module == "network":
        routes = json_run("ip", "-j", "route", "show", "default")
        print(integrations.network_label(run, routes, fixed_name))
    elif module == "battery":
        if action == "menu":
            power_menu()
        else:
            print(battery())
    elif module == "brightness":
        print(brightness(action))
    elif module in ("volume", "mic"):
        print(audio(module, action))
    elif module == "music":
        print(music(action))
    elif module == "layout":
        print(run("xkb-switch").split("(")[0].upper())
    elif module == "docker":
        if action == "open":
            launch("wezterm", "start", "--", "lazydocker")
        else:
            print(integrations.docker(run))
    elif module == "syncthing":
        if action == "open":
            launch("xdg-open", "http://127.0.0.1:8384")
        else:
            print(integrations.syncthing(state))
    elif module == "phone":
        if action == "open":
            launch("kdeconnect-app")
        else:
            print(integrations.phone(run))
    elif module == "camera":
        print(integrations.camera(run, json_run, action, launch))
    elif module == "tray":
        import tray_popup
        tray_popup.toggle(run, launch, ROOT) if action == "toggle" else tray_popup.hide(run, ROOT)
    elif module == "calendar":
        launch("yad", "--calendar", "--title=Calendar", "--close-on-unfocus",
               "--button=gtk-close:0")
    elif module == "monitor":
        launch("wezterm", "start", "--", "btop")
    elif module == "connections":
        launch("wezterm", "start", "--", "nmtui")
    elif module == "audio-settings":
        launch("pavucontrol")


if __name__ == "__main__":
    main()
