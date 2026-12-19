"""Region recording with independently finalized segments; pauses contain no frames."""
import datetime
import fcntl
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time

runtime = Path(os.environ["XDG_RUNTIME_DIR"])
unit = "workstation-region-record"
stamp = runtime / (unit + ".json")

def active():
    return subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit + ".service"]).returncode == 0

def notify(message):
    subprocess.run(["notify-send", "Screen recording", message], check=False)

def record(geometry):
    x, y, w, h = map(int, geometry.split())
    directory = Path.home() / "Videos" / "Recordings"
    directory.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=".recording-", dir=directory))
    output = directory / (datetime.datetime.now().strftime("%Y%m%d-%H%M%S-") + work.name[-8:] + ".mkv")
    desired = True
    finish = False
    proc = None
    started = None
    elapsed = 0.0
    segments = []
    def pause(*_):
        nonlocal desired
        desired = not desired
    def stop(*_):
        nonlocal finish
        finish = True
    signal.signal(signal.SIGUSR1, pause)
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    def publish():
        tmp = stamp.with_suffix(".tmp")
        tmp.write_text(json.dumps({"elapsed": elapsed, "started": started, "paused": not desired}))
        tmp.replace(stamp)
    def end_segment():
        nonlocal proc, started, elapsed
        if proc is None:
            return
        elapsed += max(0, time.monotonic() - started)
        started = None
        if proc.poll() is None:
            proc.send_signal(signal.SIGINT)
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        proc = None
    try:
        while not finish:
            if desired and proc is None:
                part = work / f"{len(segments):06d}.mkv"
                proc = subprocess.Popen(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
                    "-y", "-f", "x11grab", "-framerate", "30", "-video_size", f"{w}x{h}",
                    "-i", f"{os.environ['DISPLAY']}+{x},{y}", "-an", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", str(part)])
                segments.append(part)
                started = time.monotonic()
            elif not desired and proc is not None:
                end_segment()
            if proc is not None and proc.poll() is not None:
                finish = True
            publish()
            time.sleep(.1)
        end_segment()
        tmp = stamp.with_suffix(".tmp")
        tmp.write_text(json.dumps({"elapsed": elapsed, "started": None, "paused": False, "saving": True}))
        tmp.replace(stamp)
        valid = [part for part in segments if part.exists() and part.stat().st_size > 0]
        if not valid:
            notify("No recording captured")
            return
        manifest = work / "segments.txt"
        manifest.write_text("".join("file '" + part.name + "'\n" for part in valid))
        result = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "1", "-i", str(manifest), "-c", "copy", str(output)])
        if result.returncode == 0 and output.stat().st_size > 0:
            for part in valid:
                part.unlink()
            manifest.unlink()
            for part in work.glob("*.mkv"):
                if part.stat().st_size == 0:
                    part.unlink()
            work.rmdir()
            notify(f"Saved: {output}")
        else:
            notify(f"Merge failed; segments retained in {work}")
    finally:
        stamp.unlink(missing_ok=True)

def toggle():
    with (runtime / (unit + ".lock")).open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        if active():
            subprocess.run(["systemctl", "--user", "kill", "--kill-whom=main", "--signal=SIGUSR1", unit + ".service"], check=False)
            return
        selection = subprocess.run(["slop", "-f", "%x %y %w %h"], capture_output=True, text=True)
        if selection.returncode or not re.fullmatch(r"\d+ \d+ \d+ \d+", selection.stdout.strip()):
            return
        x, y, w, h = map(int, selection.stdout.split())
        w -= w % 2
        h -= h % 2
        if min(w,h) < 2:
            return
        stamp.unlink(missing_ok=True)
        subprocess.run(["systemd-run", "--user", "--collect", "--unit=" + unit,
            "--property=KillSignal=SIGINT", "--property=KillMode=mixed", "--property=TimeoutStopSec=120",
            "--setenv=DISPLAY=" + os.environ["DISPLAY"],
            *(["--setenv=XAUTHORITY=" + os.environ["XAUTHORITY"]] if os.environ.get("XAUTHORITY") else []),
            "--setenv=PATH=" + os.environ["PATH"], sys.executable, __file__, "record", f"{x} {y} {w} {h}"], check=True)

if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "toggle"
    if action == "record":
        record(sys.argv[2])
    elif action == "stop":
        if active():
            subprocess.run(["systemctl", "--user", "stop", unit + ".service"], check=False)
    elif action == "status":
        try:
            if not active():
                raise ValueError()
            data = json.loads(stamp.read_text())
            elapsed = data["elapsed"] + (max(0, time.monotonic() - data["started"]) if data["started"] is not None else 0)
            elapsed = int(elapsed)
            color = "#E5C07B" if data["paused"] else "#E06C75"
            icon = "Ⅱ" if data["paused"] else "󰑋"
            if data.get("saving"):
                color, icon = "#61AFEF", "󰔟"
            duration = f"{elapsed//60:02}:{elapsed%60:02}" if elapsed < 6000 else f"{elapsed//3600:02}h{elapsed//60%60:02}" if elapsed < 360000 else "100h+"
            print(f"%{{F{color}}}{duration} {icon}%{{F-}}")
        except (OSError, ValueError, KeyError):
            print("%{F#5C6370}󰑋%{F-}")
    elif action == "toggle":
        toggle()
