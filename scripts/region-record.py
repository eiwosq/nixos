import fcntl
import os
from pathlib import Path
import subprocess
import sys
import time
import re
import datetime
import tempfile

runtime = Path(os.environ["XDG_RUNTIME_DIR"])
unit = "workstation-region-record"
stamp = runtime / "workstation-region-record.start"

def active():
    return subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit + ".service"]).returncode == 0

def notify(message):
    subprocess.run(["notify-send", "Screen recording", message], check=False)

def record(geometry):
    x, y, w, h = map(int, geometry.split())
    directory = Path.home() / "Videos" / "Recordings"
    directory.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=datetime.datetime.now().strftime("%Y%m%d-%H%M%S-"), suffix=".mkv", dir=directory)
    os.close(fd)
    file = Path(name)
    stamp.write_text(str(time.monotonic()))
    try:
        import signal
        proc = subprocess.Popen([
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "x11grab", "-framerate", "30", "-video_size", f"{w}x{h}",
            "-i", f"{os.environ['DISPLAY']}+{x},{y}", "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", str(file)
        ])
        signal.signal(signal.SIGINT, lambda *_: proc.send_signal(signal.SIGINT) if proc.poll() is None else None)
        result = proc.wait()
        if file.stat().st_size > 0:
            notify(f"Saved: {file}" if result in (0, 255) else f"Recording interrupted; check {file}")
        else:
            file.unlink()
            notify("Recording failed")
    finally:
        stamp.unlink(missing_ok=True)

def toggle():
    with (runtime / "workstation-region-record.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        if active():
            subprocess.run(["systemctl", "--user", "stop", unit + ".service"], check=True)
            return
        selection = subprocess.run(["slop", "-f", "%x %y %w %h"], capture_output=True, text=True)
        if selection.returncode:
            return
        geometry = selection.stdout.strip()
        if not re.fullmatch(r"\d+ \d+ \d+ \d+", geometry):
            notify("Invalid region")
            return
        x, y, w, h = map(int, geometry.split())
        w -= w % 2
        h -= h % 2
        if min(w, h) < 2:
            return
        subprocess.run([
            "systemd-run", "--user", "--collect", "--unit=" + unit,
            "--property=KillSignal=SIGINT", "--property=KillMode=mixed",
            "--property=TimeoutStopSec=20",
            "--setenv=DISPLAY=" + os.environ["DISPLAY"],
            * (["--setenv=XAUTHORITY=" + os.environ["XAUTHORITY"]] if os.environ.get("XAUTHORITY") else []),
            "--setenv=PATH=" + os.environ["PATH"],
            sys.executable, __file__, "record", f"{x} {y} {w} {h}"
        ], check=True)

if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "toggle"
    if action == "record":
        record(sys.argv[2])
    elif action == "status":
        if stamp.exists():
            try:
                elapsed = max(0, int(time.monotonic() - float(stamp.read_text())))
                print(f"REC {elapsed // 60:02}:{elapsed % 60:02}")
            except (OSError, ValueError):
                pass
    elif action == "toggle":
        toggle()
