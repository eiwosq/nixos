"""Independent XRandR dimming; hardware mapping is intentionally conservative."""
import re
import subprocess
import math

def outputs(run):
    result = {}
    current = None
    for line in run("xrandr", "--verbose").splitlines():
        if not line.startswith((" ", "\t")):
            m = re.match(r"(\S+) connected (primary )?\d+x\d+[+-]", line)
            current = m.group(1) if m else None
            if current:
                result[current] = {"primary": bool(m.group(2)), "factor": 1.0}
        elif current:
            m = re.match(r"\s+Brightness:\s+([0-9.]+)", line)
            if m:
                factor = float(m.group(1))
                if math.isfinite(factor) and factor > 0:
                    result[current]["factor"] = factor
    return result

def menu(run, launch):
    displays = outputs(run)
    if not displays:
        launch("notify-send", "Brightness", "No active XRandR outputs")
        return
    args = ["yad", "--form", "--title=Display brightness (software)", "--separator=|"]
    for name, info in displays.items():
        args.extend(["--field=" + name + ":SCL", f"{max(10, min(100, round(info['factor']*100)))}!10!100!5"])
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode != 0:
        return
    current = outputs(run)
    for name, value in zip(displays, result.stdout.strip().split("|")):
        if name not in current:
            continue
        try:
            factor = float(value)/100
            if not math.isfinite(factor) or not .1 <= factor <= 1.:
                continue
        except (ValueError, OverflowError):
            continue
        run("xrandr", "--output", name, "--brightness", str(factor))

def fallback(run, action):
    displays = outputs(run)
    if not displays:
        return None
    name = next((n for n,v in displays.items() if v["primary"]), next(iter(displays)))
    factor = displays[name]["factor"]
    if action in ("up","down"):
        factor = max(.1, min(1., factor + (.05 if action == "up" else -.05)))
        run("xrandr", "--output", name, "--brightness", str(factor))
    return round(factor*100)
