"""Local status probes. Never expose clipboard contents or API credentials."""
import json
import os
from pathlib import Path
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET

def docker(run):
    rows = run("docker", "ps", "--quiet").splitlines()
    return f"CTR {len(rows)}" if rows else ""

def microphone(run, json_run, muted):
    if muted:
        return "%{F#5C6370}MIC off%{F-}"
    nodes = json_run("pw-dump")
    if not isinstance(nodes, list) or not nodes:
        return "MIC ?"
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
            return "%{F#E06C75}MIC rec%{F-}"
    return "MIC on"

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
            return "SYNC ?"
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
                return "%{F#E06C75}SYNC ERR%{F-}"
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
            return "SYNC —"
        if unknown:
            return "%{F#5C6370}SYNC ?%{F-}"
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
            return "%{F#98C379}SYNC 100%%{F-}"
        if syncing or delta > 16384:
            return f"%{{F#61AFEF}}SYNC ↻ {percent}%%{{F-}}"
        return f"%{{F#E5C07B}}SYNC Ⅱ {percent}%%{{F-}}"
    except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration, ET.ParseError):
        return "SYNC ?"

def phone(run):
    ids = run("kdeconnect-cli", "--list-available", "--id-only").splitlines()
    if not ids:
        return "%{F#5C6370}PHONE off%{F-}"
    values = []
    for ident in ids:
        if not ident.isalnum() and not all(c.isalnum() or c in "-_" for c in ident):
            continue
        result = run("busctl", "--user", "get-property", "org.kde.kdeconnect",
                     f"/modules/kdeconnect/devices/{ident}/battery",
                     "org.kde.kdeconnect.device.battery", "charge")
        parts = result.split()
        if len(parts) == 2 and parts[1].isdigit() and 0 <= int(parts[1]) <= 100:
            values.append(parts[1] + "%")
    return "PHONE " + ("/".join(values) if values else "on")
