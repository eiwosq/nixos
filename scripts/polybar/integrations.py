"""Local status probes. Never expose clipboard contents or API credentials."""
import json
import os
from pathlib import Path
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET

def docker(run):
    status = run("docker", "info", "--format", "{{.ContainersRunning}}")
    color = "#5C6370" if not status.isdigit() else "#98C379" if int(status) else "#ABB2BF"
    return "%{F" + color + "}󰡨%{F-}"

def microphone(run, json_run, muted):
    # The mute flag refers only to the default source, not every microphone.
    # A capture link can remain active even while that default source is muted.
    icon = "󰍭" if muted else "󰍬"
    nodes = json_run("pw-dump")
    if not isinstance(nodes, list) or not nodes:
        return icon + "?"
    sources = {n["id"] for n in nodes if n.get("type") == "PipeWire:Interface:Node"
               and n.get("info", {}).get("props", {}).get("media.class") == "Audio/Source"}
    recording = {n["id"] for n in nodes if n.get("type") == "PipeWire:Interface:Node"
                 and n.get("info", {}).get("props", {}).get("media.class") == "Stream/Input/Audio"
                 and n.get("info", {}).get("state") == "running"}
    for link in nodes:
        if link.get("type") != "PipeWire:Interface:Link":
            continue
        info = link.get("info", {})
        if (info.get("output-node-id") in sources and info.get("input-node-id") in recording
                and info.get("state") == "active"):
            return "%{F#E06C75}" + icon + ("!" if muted else "") + "%{F-}"
    return "%{F#5C6370}" + icon + "%{F-}" if muted else icon

def syncthing(state):
    home = Path.home()
    paths = [
        Path(os.environ.get("XDG_STATE_HOME", home / ".local/state")) / "syncthing/config.xml",
        Path(os.environ.get("XDG_CONFIG_HOME", home / ".config")) / "syncthing/config.xml",
    ]
    try:
        config = next(p for p in paths if p.is_file())
        gui = ET.parse(config).getroot().find("gui")
        key = gui.findtext("apikey")
        if not key:
            return "\u00a0\u00a0󰓦\u00a0\u00a0"
        def api(endpoint, **params):
            url = "http://127.0.0.1:8384/rest/" + endpoint + "?" + urllib.parse.urlencode(params)
            request = urllib.request.Request(url, headers={"X-API-Key": key})
            with urllib.request.urlopen(request, timeout=1.5) as response:
                return json.load(response)
        cfg = api("config")
        connections = api("system/connections").get("connections", {})
        total = missing = 0
        unknown = False
        pending_items = False
        syncing = False
        pairs = 0
        local = api("system/status").get("myID")
        for folder in cfg.get("folders", []):
            if folder.get("paused"):
                unknown = True
                continue
            status = api("db/status", folder=folder["id"])
            if status.get("error") or status.get("errors", 0):
                return "%{F#E06C75}\u00a0\u00a0󰓦\u00a0\u00a0%{F-}"
            syncing |= status.get("state") == "syncing"
            for device in folder.get("devices", []):
                ident = device["deviceID"]
                if ident == local:
                    continue
                pairs += 1
                if not connections.get(ident, {}).get("connected"):
                    unknown = True
                    continue
                completion = api("db/completion", folder=folder["id"], device=ident)
                total += completion.get("globalBytes", 0)
                missing += completion.get("needBytes", 0)
                pending_items |= bool(completion.get("needItems", 0) or completion.get("needDeletes", 0))
            total += status.get("globalBytes", 0)
            missing += status.get("needBytes", 0)
            pending_items |= bool(status.get("needTotalItems", 0))
        if not pairs:
            return "\u00a0\u00a0󰓦\u00a0\u00a0"
        if unknown:
            return "%{F#5C6370}\u00a0\u00a0󰓦\u00a0\u00a0%{F-}"
        percent = max(0, min(100, int(100 * (total - missing) / total))) if total else 100
        if pending_items or missing:
            percent = min(percent, 99)
        # Remote progress is inferred from traffic while work is outstanding,
        # not proof that a specific file is being transferred.
        traffic = sum(c.get("inBytesTotal", 0) + c.get("outBytesTotal", 0)
                      for c in connections.values() if c.get("connected"))
        with state("syncthing-traffic", {}) as previous:
            delta = traffic - previous.get("bytes", traffic)
            previous["bytes"] = traffic
        if percent == 100:
            return "%{F#ABB2BF}󰓦100%%{F-}"
        if syncing or delta > 16384:
            return f"%{{F#61AFEF}}󰓦{percent:3d}%%{{F-}}"
        return f"%{{F#E5C07B}}󰓦{percent:3d}%%{{F-}}"
    except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration, ET.ParseError):
        return "\u00a0\u00a0󰓦\u00a0\u00a0"

def phone(run):
    ids = run("kdeconnect-cli", "--list-available", "--id-only").splitlines()
    if not ids:
        return "%{F#5C6370}\u00a0\u00a0󰄜\u00a0\u00a0%{F-}"
    values = []
    for ident in ids:
        if not ident.isalnum() and not all(c.isalnum() or c in "-_" for c in ident):
            continue
        result = run("busctl", "--user", "get-property", "org.kde.kdeconnect",
                     f"/modules/kdeconnect/devices/{ident}/battery",
                     "org.kde.kdeconnect.device.battery", "charge")
        parts = result.split()
        if len(parts) == 2 and parts[1].isdigit() and 0 <= int(parts[1]) <= 100:
            charging = run("busctl", "--user", "get-property", "org.kde.kdeconnect",
                           f"/modules/kdeconnect/devices/{ident}/battery",
                           "org.kde.kdeconnect.device.battery", "isCharging")
            if not charging:
                charging = run("busctl", "--user", "get-property", "org.kde.kdeconnect",
                               f"/modules/kdeconnect/devices/{ident}/battery",
                               "org.kde.kdeconnect.device.battery", "charging")
            values.append((int(parts[1]), charging == "b true"))
    if not values:
        return "%{F#5C6370}\u00a0\u00a0󰄜\u00a0\u00a0%{F-}"
    percent, charging = values[0]
    color = "#98C379" if charging else "#E06C75" if percent <= 15 else "#ABB2BF"
    return f"%{{F{color}}}󰄜{percent:3d}%%{{F-}}"

def brightness_label(percent):
    return ("󰃞" if percent < 34 else "󰃟" if percent < 67 else "󰃠") + f"{percent:3d}%"

def volume_label(percent, muted):
    if muted:
        return "󰝟"
    return ("󰕿" if percent < 34 else "󰖀" if percent < 67 else "󰕾") + f"{percent}%"

def network_label(run, routes, fixed_name):
    connectivity = run("nmcli", "-t", "-f", "CONNECTIVITY", "general")
    if not routes:
        return "%{F#5C6370}󰖪%{F-}" + "\u00a0"*6
    iface = min((r for r in routes if r.get("dev")), key=lambda r: r.get("metric", 0), default={}).get("dev", "")
    kind = run("nmcli", "-g", "GENERAL.TYPE", "device", "show", iface)
    icon = "󰈀"
    name = ""
    if kind == "wifi":
        name = run("nmcli", "-g", "GENERAL.CONNECTION", "device", "show", iface)
        ssid = run("iwgetid", iface, "--raw")
        name = fixed_name(ssid or name, 5)
        rows = run("nmcli", "-t", "-f", "IN-USE,SIGNAL", "device", "wifi", "list", "ifname", iface, "--rescan", "no")
        signal = next((int(row.split(":")[-1]) for row in rows.splitlines()
                       if row.startswith("*:") and row.split(":")[-1].isdigit()), None)
        icon = "󰖩" if signal is None else ["󰤟", "󰤢", "󰤥", "󰤨"][min(3, signal // 25)]
    elif kind not in ("ethernet", "wifi"):
        icon = "󰛳"
    color = "#ABB2BF" if connectivity == "full" else "#E5C07B" if connectivity in ("limited", "portal", "none") else "#5C6370"
    return "%{F" + color + "}" + icon + "%{F-}" + (" " + name if name else "\u00a0"*6)

def camera(run, json_run, action, launch):
    devices = sorted(Path("/dev").glob("video[0-9]*"))
    nodes = json_run("pw-dump")
    cameras = [n for n in nodes if n.get("type") == "PipeWire:Interface:Node"
               and n.get("info", {}).get("props", {}).get("media.class") == "Video/Source"] if isinstance(nodes, list) else []
    if not devices and not cameras:
        return "%{F#5C6370}󰄀%{F-}"
    users = " ".join(run("fuser", str(device)) for device in devices).strip() if devices else ""
    active = any(n.get("info", {}).get("state") == "running" for n in cameras)
    # Open V4L2 descriptors indicate access, not necessarily frame capture.
    if action == "details":
        launch("yad", "--info", "--title=Camera", "--text=" +
               ("V4L2 process IDs: " + users if users else "No visible V4L2 process IDs (not proof of inactivity)") +
               ("; PipeWire source running" if active else ""), "--button=gtk-close:0")
        return ""
    color = "#E06C75" if active else "#E5C07B" if users else "#ABB2BF"
    return "%{F" + color + "}󰄀%{F-}"
