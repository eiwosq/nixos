#!/usr/bin/env python3
"""Sway screen recorder with one-output selection, pause/resume and recovery."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time
from typing import Any

UNIT = "workstation-screen-record"
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
STAMP = RUNTIME / f"{UNIT}.json"
STOP = False
PAUSE_TOGGLE = False
GEOMETRY = re.compile(r"^\s*(-?\d+),(-?\d+)\s+(\d+)x(\d+)\s*$")

QUALITY_PRESETS = {
    "720p30": {"label": "720p at 30 FPS", "fps": 30, "height": 720},
    "1080p30": {"label": "1080p at 30 FPS", "fps": 30, "height": 1080},
    "1080p60": {"label": "1080p at 60 FPS", "fps": 60, "height": 1080},
    "1440p30": {"label": "1440p at 30 FPS", "fps": 30, "height": 1440},
}


def settings_path() -> Path:
    config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return config / "workstation" / "recording.json"


def default_settings() -> dict[str, Any]:
    return {
        "record_microphone": False,
        "record_system_audio": False,
        "quality": "1080p30",
        "countdown": False,
        "output_dir": str(Path.home() / "Videos" / "Screen Recordings"),
    }


def validate_settings(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("recording settings must be a JSON object")
    defaults = default_settings()
    for key in ("record_microphone", "record_system_audio", "countdown"):
        if key in value and not isinstance(value[key], bool):
            raise ValueError(f"{key} must be true or false")
    quality = value.get("quality", defaults["quality"])
    if quality not in QUALITY_PRESETS:
        raise ValueError("unknown recording quality preset")
    output_dir = value.get("output_dir", defaults["output_dir"])
    if not isinstance(output_dir, str) or not output_dir.strip() or "\x00" in output_dir:
        raise ValueError("recording output directory must be a non-empty path")
    directory = Path(output_dir).expanduser()
    if not directory.is_absolute():
        raise ValueError("recording output directory must be an absolute path")
    return {
        "record_microphone": value.get("record_microphone", defaults["record_microphone"]),
        "record_system_audio": value.get("record_system_audio", defaults["record_system_audio"]),
        "quality": quality,
        "countdown": value.get("countdown", defaults["countdown"]),
        "output_dir": str(directory),
    }


def load_settings() -> dict[str, Any]:
    path = settings_path()
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default_settings()
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Cannot read recording settings from {path}: {error}") from error
    return validate_settings(value)


def save_settings(value: Any) -> dict[str, Any]:
    data = validate_settings(value)
    path = settings_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    temporary_fd, temporary_name = tempfile.mkstemp(
        prefix=".recording-settings-", suffix=".tmp", dir=path.parent
    )
    temporary = Path(temporary_name)
    try:
        os.fchmod(temporary_fd, 0o600)
        with os.fdopen(temporary_fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        os.chmod(path, 0o600)
    finally:
        temporary.unlink(missing_ok=True)
    return data


def ensure_output_directory(value: str) -> Path:
    directory = Path(value).expanduser()
    directory.mkdir(parents=True, exist_ok=True)
    if not directory.is_dir():
        raise RuntimeError(f"Recording output path is not a directory: {directory}")
    try:
        with tempfile.NamedTemporaryFile(
            prefix=".workstation-recording-test-", dir=directory, delete=True
        ):
            pass
    except OSError as error:
        raise RuntimeError(f"Recording output directory is not writable: {directory}: {error}") from error
    return directory


def audio_capture_sources(settings: dict[str, Any]) -> list[str]:
    enabled = settings["record_microphone"] or settings["record_system_audio"]
    if not enabled:
        return []

    available_result = run("pactl", "list", "short", "sources", timeout=5)
    available = {
        fields[1]
        for line in available_result.stdout.splitlines()
        if len(fields := line.split()) >= 2
    }
    sources: list[str] = []
    if settings["record_microphone"]:
        microphone = run("pactl", "get-default-source", timeout=5).stdout.strip()
        if not microphone or microphone.endswith(".monitor") or microphone not in available:
            raise RuntimeError("The default microphone source is unavailable in PipeWire/PulseAudio")
        sources.append(microphone)
    if settings["record_system_audio"]:
        sink = run("pactl", "get-default-sink", timeout=5).stdout.strip()
        monitor = f"{sink}.monitor" if sink else ""
        if not sink or monitor not in available:
            raise RuntimeError("The default output monitor source is unavailable for system-audio capture")
        sources.append(monitor)
    return sources


def run(*args: str, check: bool = True, timeout: int = 8) -> subprocess.CompletedProcess:
    result = subprocess.run(args, capture_output=True, text=True, check=False, timeout=timeout)
    if check and result.returncode:
        raise RuntimeError(result.stderr.strip() or f"{args[0]} exited {result.returncode}")
    return result


def outputs() -> list[dict[str, Any]]:
    data = json.loads(run("swaymsg", "-t", "get_outputs", "-r").stdout)
    return [item for item in data if item.get("active") and item.get("name")]


def choose_main_output(items: list[dict[str, Any]]) -> dict[str, Any]:
    identity_path = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "workstation/displays.json"
    try:
        settings = json.loads(identity_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        settings = {}
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Cannot read main-display settings from {identity_path}: {error}") from error

    main = settings.get("main") if isinstance(settings, dict) else None
    if not isinstance(main, dict):
        raise RuntimeError(
            "The main display is not configured. Run workstation-display list --modes, "
            "then workstation-display select-main <OUTPUT>."
        )

    kind = main.get("kind")
    if kind == "edid":
        identity = main.get("identity")
        fields = ("make", "model", "serial")
        if not isinstance(identity, dict) or any(not str(identity.get(key, "")).strip() for key in fields):
            raise RuntimeError("The configured main-display EDID identity is incomplete.")
        matches = [
            item for item in items
            if all(str(item.get(key, "")).strip() == str(identity[key]).strip() for key in fields)
        ]
        selector = "EDID " + " / ".join(str(identity[key]) for key in fields)
    elif kind == "connector":
        connector = str(main.get("connector", "")).strip()
        if not connector:
            raise RuntimeError("The configured main-display connector is empty.")
        matches = [item for item in items if str(item.get("name", "")) == connector]
        selector = f"connector {connector}"
    else:
        raise RuntimeError(
            "The main-display setting has an unsupported identity. "
            "Select the main display again with workstation-display select-main <OUTPUT>."
        )

    if len(matches) != 1:
        raise RuntimeError(
            f"Configured main display ({selector}) is not connected or is ambiguous. "
            "Reconnect it or select the main display again with workstation-display select-main <OUTPUT>."
        )
    return matches[0]


def parse_geometry(value: str) -> tuple[int, int, int, int]:
    match = GEOMETRY.fullmatch(value)
    if not match:
        raise ValueError("selection returned invalid geometry")
    x, y, width, height = map(int, match.groups())
    if width < 2 or height < 2:
        raise ValueError("selected rectangle is too small")
    width -= width % 2
    height -= height % 2
    return x, y, width, height


def validate_single_output(
    rectangle: tuple[int, int, int, int], items: list[dict[str, Any]],
) -> str:
    x, y, width, height = rectangle
    matches = []
    for item in items:
        rect = item.get("rect") or {}
        left = int(rect.get("x", 0))
        top = int(rect.get("y", 0))
        right = left + int(rect.get("width", 0))
        bottom = top + int(rect.get("height", 0))
        if x >= left and y >= top and x + width <= right and y + height <= bottom:
            matches.append(item)
    if len(matches) != 1:
        raise ValueError("selection must be fully contained by exactly one connected output")
    return str(matches[0]["name"])


def select_region() -> tuple[tuple[int, int, int, int], str, str]:
    selected = run("workstation-selection-overlay", "select", check=False, timeout=3600)
    if selected.returncode == 2:
        raise InterruptedError("recording selection cancelled")
    if selected.returncode:
        raise RuntimeError(selected.stderr.strip() or "selection overlay failed")
    try:
        data = json.loads(selected.stdout)
        if not isinstance(data, dict):
            raise ValueError("selection result must be a JSON object")
        rectangle = tuple(int(data[key]) for key in ("x", "y", "width", "height"))
        output_name = str(data["output"])
        selection_mode = data.get("mode", "region")
        if selection_mode not in ("screen", "region"):
            raise ValueError("selection mode must be screen or region")
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        raise ValueError("selection overlay returned invalid data") from None
    if len(rectangle) != 4:
        raise ValueError("selection overlay returned invalid dimensions")
    active_outputs = outputs()
    actual_output = validate_single_output(rectangle, active_outputs)
    if actual_output != output_name:
        raise ValueError("selected display changed during selection")
    if selection_mode == "screen":
        main = choose_main_output(active_outputs)
        rect = main["rect"]
        main_rectangle = (
            int(rect["x"]), int(rect["y"]),
            int(rect["width"]) - int(rect["width"]) % 2,
            int(rect["height"]) - int(rect["height"]) % 2,
        )
        if output_name != str(main["name"]) or rectangle != main_rectangle:
            raise ValueError("full-screen selection must identify the configured main display")
    return rectangle, output_name, selection_mode


def notify(message: str) -> None:
    subprocess.run(
        ["notify-send", "Screen recording", message],
        check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def unit_state() -> str:
    result = subprocess.run(
        ["systemctl", "--user", "show", "--property=ActiveState", "--value", UNIT + ".service"],
        capture_output=True, text=True, check=False, timeout=3,
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def is_active() -> bool:
    return unit_state() in {"activating", "active", "deactivating"}


def start(mode: str) -> None:
    if is_active():
        raise RuntimeError("A screen recording is already active")
    settings = load_settings()
    ensure_output_directory(settings["output_dir"])
    # Fail before opening the selector if one of the explicitly requested audio sources is unavailable.
    audio_capture_sources(settings)
    geometry = ""
    if mode == "region":
        rectangle, output_name, selection_mode = select_region()
        if selection_mode == "screen":
            mode = "screen"
        else:
            x, y, width, height = rectangle
            geometry = f"{x},{y} {width}x{height}"
    else:
        output_name = str(choose_main_output(outputs())["name"])

    command = [
        "systemd-run", "--user", "--collect", "--unit=" + UNIT,
        "--property=KillSignal=SIGINT",
        "--property=KillMode=mixed",
        "--property=TimeoutStopSec=240",
        "--setenv=PATH=" + os.environ.get("PATH", ""),
        "--setenv=HOME=" + str(Path.home()),
        "--setenv=WAYLAND_DISPLAY=" + os.environ["WAYLAND_DISPLAY"],
        "--setenv=SWAYSOCK=" + os.environ["SWAYSOCK"],
        "--setenv=XDG_RUNTIME_DIR=" + os.environ["XDG_RUNTIME_DIR"],
        "--setenv=GDK_BACKEND=wayland",
    ]
    if os.environ.get("XDG_CONFIG_HOME"):
        command.append("--setenv=XDG_CONFIG_HOME=" + os.environ["XDG_CONFIG_HOME"])
    command.extend([
        sys.executable, str(Path(__file__).resolve()),
        "worker", mode, geometry, output_name,
        json.dumps(settings, separators=(",", ":")),
    ])
    run(*command, timeout=10)


def set_pause(paused: bool) -> None:
    if not is_active():
        return
    try:
        data = json.loads(STAMP.read_text(encoding="utf-8"))
        currently_paused = bool(data.get("paused"))
    except (OSError, ValueError, TypeError):
        currently_paused = False
    if paused != currently_paused:
        run(
            "systemctl", "--user", "kill", "--kill-whom=main",
            "--signal=SIGUSR1", UNIT + ".service", check=False,
        )


def toggle_pause() -> None:
    if is_active():
        run(
            "systemctl", "--user", "kill", "--kill-whom=main",
            "--signal=SIGUSR1", UNIT + ".service", check=False,
        )


def stop() -> None:
    if is_active():
        run("systemctl", "--user", "stop", UNIT + ".service", check=False, timeout=250)


def publish(
    elapsed: float,
    started: float | None,
    paused: bool,
    saving: bool = False,
    countdown: int | None = None,
) -> None:
    data = {
        "elapsed": elapsed,
        "started": started,
        "paused": paused,
        "saving": saving,
        "countdown": countdown,
        "updated": time.time(),
    }
    temporary = STAMP.with_suffix(".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(data, stream)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, STAMP)


def start_outline(output_name: str, geometry: str, work: Path) -> subprocess.Popen | None:
    if not geometry:
        return None
    ready = work / "outline.ready"
    process = subprocess.Popen([
        "workstation-selection-overlay", "outline",
        "--output", output_name, "--geometry", geometry,
        "--ready-file", str(ready),
    ], stdin=subprocess.DEVNULL, close_fds=True)
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        if ready.is_file():
            return process
        if process.poll() is not None:
            raise RuntimeError("recording outline could not be displayed")
        time.sleep(0.05)
    process.terminate()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
    raise RuntimeError("timed out while displaying the recording outline")


def stop_outline(process: subprocess.Popen | None) -> None:
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def start_segment(
    mode: str,
    work: Path,
    index: int,
    geometry: str,
    output_name: str,
    settings: dict[str, Any],
) -> subprocess.Popen:
    part = work / f"{index:06d}.mkv"
    preset = QUALITY_PRESETS[settings["quality"]]
    command = [
        "wf-recorder", "-f", str(part),
        "-r", str(preset["fps"]),
        "-F", f"scale=-2:{preset['height']}",
    ]
    if mode == "screen":
        command.extend(["-o", output_name])
    elif mode == "region":
        if not geometry:
            raise ValueError("the original region geometry is missing")
        command.extend(["-g", geometry])
    else:
        raise ValueError("unknown recording mode")
    return subprocess.Popen(command, stdin=subprocess.DEVNULL, close_fds=True)


def start_audio_segment(
    sources: list[str], work: Path, index: int,
) -> subprocess.Popen | None:
    if not sources:
        return None
    part = work / f"{index:06d}-audio.mka"
    command = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
    for source in sources:
        command.extend(["-thread_queue_size", "512", "-f", "pulse", "-i", source])
    if len(sources) == 1:
        command.extend(["-map", "0:a:0"])
    else:
        command.extend([
            "-filter_complex",
            "[0:a:0][1:a:0]amix=inputs=2:duration=longest:dropout_transition=2[aout]",
            "-map", "[aout]",
        ])
    command.extend(["-c:a", "aac", "-b:a", "192k", str(part)])
    return subprocess.Popen(command, stdin=subprocess.DEVNULL, close_fds=True)


def stop_capture_process(process: subprocess.Popen | None, timeout: int = 15) -> None:
    if process is None:
        return
    if process.poll() is None:
        process.send_signal(signal.SIGINT)
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def record_worker(
    mode: str,
    geometry: str = "",
    output_name: str = "",
    settings_json: str = "",
) -> int:
    global STOP, PAUSE_TOGGLE
    STOP = False
    PAUSE_TOGGLE = False
    signal.signal(signal.SIGUSR1, lambda *_: toggle_signal())
    signal.signal(signal.SIGINT, lambda *_: stop_signal())
    signal.signal(signal.SIGTERM, lambda *_: stop_signal())

    active = outputs()
    if mode == "screen":
        main = choose_main_output(active)
        if output_name != str(main["name"]):
            raise ValueError("configured main display changed before recording started")
    elif mode == "region":
        rectangle = parse_geometry(geometry)
        actual_output = validate_single_output(rectangle, active)
        if output_name != actual_output:
            raise ValueError("selected display is no longer connected or changed")
    else:
        raise ValueError("unknown recording mode")

    try:
        settings = validate_settings(
            json.loads(settings_json) if settings_json else load_settings()
        )
        directory = ensure_output_directory(settings["output_dir"])
        capture_sources = audio_capture_sources(settings)
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as failure:
        notify(str(failure))
        return 1

    work = Path(tempfile.mkdtemp(prefix=".recording-", dir=directory))
    output = directory / (
        dt.datetime.now().strftime("%Y%m%d-%H%M%S-") + work.name[-8:] + ".mkv"
    )
    segments: list[Path] = []
    audio_segments: list[Path] = []
    process: subprocess.Popen | None = None
    audio_process: subprocess.Popen | None = None
    outline: subprocess.Popen | None = None
    desired = True
    started: float | None = None
    elapsed = 0.0
    error = ""

    def close_segment() -> None:
        nonlocal process, audio_process, started, elapsed
        if process is None and audio_process is None:
            return
        if started is not None:
            elapsed += max(0, time.monotonic() - started)
        started = None
        if process is not None and process.poll() is None:
            process.send_signal(signal.SIGINT)
        if audio_process is not None and audio_process.poll() is None:
            audio_process.send_signal(signal.SIGINT)
        stop_capture_process(process)
        stop_capture_process(audio_process)
        process = None
        audio_process = None

    try:
        if settings["countdown"]:
            for remaining in (3, 2, 1):
                if STOP:
                    break
                publish(0, None, False, countdown=remaining)
                time.sleep(1)
        if not STOP:
            publish(0, None, False)
            outline = start_outline(output_name, geometry, work)

        while not STOP:
            if PAUSE_TOGGLE:
                desired = not desired
                PAUSE_TOGGLE = False
                if not desired:
                    close_segment()
                    publish(elapsed, None, True)
                else:
                    publish(elapsed, None, False)

            if desired and process is None:
                try:
                    index = len(segments)
                    process = start_segment(
                        mode, work, index, geometry, output_name, settings
                    )
                    segments.append(work / f"{index:06d}.mkv")
                    audio_process = start_audio_segment(capture_sources, work, index)
                    if audio_process is not None:
                        audio_segments.append(work / f"{index:06d}-audio.mka")
                    started = time.monotonic()
                except (OSError, RuntimeError, ValueError, InterruptedError) as failure:
                    error = str(failure)
                    STOP = True

            if process is not None and process.poll() is not None:
                close_segment()
                error = "The video recorder exited unexpectedly"
                STOP = True
            if audio_process is not None and audio_process.poll() is not None:
                close_segment()
                error = "Audio capture stopped unexpectedly; the recording was not silently saved without the selected audio"
                STOP = True
            publish(elapsed, started, not desired)
            time.sleep(0.1)

        close_segment()
        publish(elapsed, None, not desired, saving=True)
        valid = [part for part in segments if part.exists() and part.stat().st_size > 0]
        if not valid:
            notify(error or "No frames were recorded")
            return 1

        video_manifest = work / "segments.txt"
        video_manifest.write_text(
            "".join("file '" + part.name.replace("'", "'\\''") + "'\n" for part in valid),
            encoding="utf-8",
        )
        merged_video = output if not capture_sources else work / "merged-video.mkv"
        video_result = run(
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "1", "-i", str(video_manifest),
            "-c", "copy", str(merged_video),
            check=False, timeout=180,
        )
        if video_result.returncode != 0 or not merged_video.is_file() or merged_video.stat().st_size == 0:
            output.unlink(missing_ok=True)
            notify(f"Video merge failed; source segments were retained in {work}")
            return 1

        if capture_sources:
            valid_audio = [
                part for part in audio_segments if part.exists() and part.stat().st_size > 0
            ]
            if len(valid_audio) != len(valid):
                output.unlink(missing_ok=True)
                notify(f"Some selected audio segments are missing; all source files were retained in {work}")
                return 1
            audio_manifest = work / "audio-segments.txt"
            audio_manifest.write_text(
                "".join("file '" + part.name.replace("'", "'\\''") + "'\n" for part in valid_audio),
                encoding="utf-8",
            )
            merged_audio = work / "merged-audio.mka"
            audio_result = run(
                "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
                "-f", "concat", "-safe", "1", "-i", str(audio_manifest),
                "-c", "copy", str(merged_audio),
                check=False, timeout=180,
            )
            if audio_result.returncode != 0 or not merged_audio.is_file() or merged_audio.stat().st_size == 0:
                output.unlink(missing_ok=True)
                notify(f"Audio merge failed; source segments were retained in {work}")
                return 1
            muxed = run(
                "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                "-i", str(merged_video), "-i", str(merged_audio),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy", "-c:a", "copy", "-shortest", str(output),
                check=False, timeout=180,
            )
            if muxed.returncode != 0 or not output.is_file() or output.stat().st_size == 0:
                output.unlink(missing_ok=True)
                notify(f"Audio/video mux failed; source segments were retained in {work}")
                return 1

        for part in work.iterdir():
            if part.is_file():
                part.unlink(missing_ok=True)
        work.rmdir()
        # Successful save is intentionally silent: the recording indicator
        # is the only feedback surface, per the Waybar interaction contract.
        return 0

    finally:
        stop_outline(outline)
        STAMP.unlink(missing_ok=True)


def toggle_signal() -> None:
    global PAUSE_TOGGLE
    PAUSE_TOGGLE = True


def stop_signal() -> None:
    global STOP
    STOP = True


def format_duration(seconds: float) -> str:
    value = max(0, int(seconds))
    if value >= 360000:
        return "100h+"
    if value < 6000:
        return f"{value // 60:02}:{value % 60:02}"
    return f"{value // 3600:02}h{value // 60 % 60:02}"


def status() -> None:
    try:
        if not is_active():
            raise ValueError
        data = json.loads(STAMP.read_text(encoding="utf-8"))
        elapsed = float(data.get("elapsed", 0))
        if data.get("started") is not None and not data.get("paused"):
            elapsed += max(0, time.monotonic() - float(data["started"]))
        label = format_duration(elapsed)
        if data.get("saving"):
            label = label + " 󰔟"
            cls = "saving"
        elif data.get("paused"):
            label = label + " Ⅱ"
            cls = "paused"
        else:
            label = label + " 󰑋"
            cls = "recording"
        print(json.dumps({"text": label, "tooltip": "Wayland screen recording", "class": cls}))
    except (OSError, ValueError, TypeError, KeyError):
        print(json.dumps({"text": "", "tooltip": "No active screen recording", "class": "idle"}))


def menu() -> None:
    if is_active():
        actions = ["Pause / resume", "Stop and save"]
    else:
        actions = ["Record a region", "Record the main display"]
    selection = subprocess.run(
        ["yad", "--list", "--title=Screen recording", "--column=Action",
         "--no-headers", "--separator="],
        input="\n".join(actions) + "\n",
        capture_output=True, text=True, check=False,
    )
    choice = selection.stdout.strip()
    if selection.returncode:
        return
    if choice == "Record a region":
        start("region")
    elif choice == "Record the main display":
        start("screen")
    elif choice == "Pause / resume":
        toggle_pause()
    elif choice == "Stop and save":
        stop()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["menu", "toggle", "start", "pause", "resume", "stop", "status", "right-click", "worker"]
    )
    parser.add_argument("mode", nargs="?", choices=["region", "screen"])
    parser.add_argument("geometry", nargs="?")
    parser.add_argument("output", nargs="?")
    parser.add_argument("settings_json", nargs="?")
    args = parser.parse_args()

    if args.action == "menu":
        menu()
    elif args.action == "toggle":
        if is_active():
            toggle_pause()
        else:
            start("region")
    elif args.action == "start":
        if not args.mode:
            parser.error("start requires region or screen")
        start(args.mode)
    elif args.action == "pause":
        set_pause(True)
    elif args.action == "resume":
        set_pause(False)
    elif args.action == "stop":
        stop()
    elif args.action == "status":
        status()
    elif args.action == "right-click":
        if is_active():
            stop()
        else:
            run("workstation-popup", "recording")
    else:
        if not args.mode:
            parser.error("worker requires region or screen")
        return record_worker(
            args.mode, args.geometry or "", args.output or "", args.settings_json or ""
        )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, InterruptedError, subprocess.TimeoutExpired) as error:
        notify(str(error))
        print(f"workstation-record: {error}", file=sys.stderr)
        raise SystemExit(1)
