"""Default audio device controls via WirePlumber; IDs are resolved at use time."""
import re
import subprocess

def label(run, percent, muted):
    props = run("wpctl", "inspect", "@DEFAULT_AUDIO_SINK@").lower()
    if "bluez" in props or "headphone" in props or "headset" in props:
        icon = "󰋋"
    elif "hdmi" in props or "displayport" in props:
        icon = "󰍹"
    elif 'device.bus = "usb"' in props:
        icon = "󰕓"
    else:
        icon = "󰓃"
    return "%{F#5C6370}" + icon + "󰝟%{F-}" if muted else icon + f"{percent:3d}%"

def devices(json_run, target):
    nodes = json_run("pw-dump")
    kind = "Audio/Sink" if target == "volume" else "Audio/Source"
    result = []
    for node in nodes if isinstance(nodes, list) else []:
        props = node.get("info", {}).get("props", {})
        if node.get("type") != "PipeWire:Interface:Node" or props.get("media.class") != kind:
            continue
        ident = node.get("id")
        name = props.get("node.description") or props.get("node.nick") or props.get("node.name")
        if isinstance(ident, int) and name:
            result.append((ident, str(name).replace("|", " ").replace("\n", " ")))
    return result

def menu(run, json_run, target, launch):
    dev = "@DEFAULT_AUDIO_SINK@" if target == "volume" else "@DEFAULT_AUDIO_SOURCE@"
    choices = devices(json_run, target)
    if not choices:
        launch("pavucontrol")
        return
    while True:
        inspected = run("wpctl", "inspect", dev)
        match = re.search(r"^id\s+(\d+),", inspected)
        if not match or not any(str(x[0]) == match.group(1) for x in choices):
            launch("pavucontrol")
            return
        if match:
            choices.sort(key=lambda x: str(x[0]) != match.group(1))
        current = run("wpctl", "get-volume", dev)
        m = re.search(r"Volume:\s+([0-9.]+)", current)
        percent = min(100, round(float(m.group(1))*100)) if m else 0
        result = subprocess.run(["yad", "--form", "--title=" + ("Output" if target == "volume" else "Input"),
            "--field=Volume or gain:SCL", f"{percent}!0!100!1",
            "--field=Device:CB", "!".join(str(n) + ": " + name.replace("!", " ") for n,name in choices),
            "--button=Mute / unmute:10", "--button=Apply:0", "--button=Close:1"],
            capture_output=True, text=True)
        if result.returncode == 10:
            run("wpctl", "set-mute", dev, "toggle")
            continue
        if result.returncode != 0:
            return
        fields = result.stdout.split("|")
        if len(fields) < 2:
            return
        ident = fields[1].split(":", 1)[0]
        # Verify the selected node still exists with the same description.
        old = next((x for x in choices if str(x[0]) == ident), None)
        if old is None or old not in devices(json_run, target):
            return
        try:
            value = max(0, min(100, int(float(fields[0]))))
        except ValueError:
            return
        run("wpctl", "set-default", ident)
        run("wpctl", "set-volume", ident, str(value) + "%")
        return
