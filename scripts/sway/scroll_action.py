#!/usr/bin/env python3
"""Hold-to-scroll actions implemented through a narrowly scoped uinput device."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import time

ACTIONS = (
    "super-a",
    "super-z",
    "xbutton2",
    "xbutton1",
    "speed-toggle",
    "right-alt-control",
    "menu-nav",
    "help-nav",
)
KEYD_ACTIONS = ("right-alt-control", "menu-nav", "help-nav")
KEYD_CONTROL = "/run/current-system/sw/bin/workstation-keyd-control"
DIRECTIONS = {"super-a": "up", "super-z": "down", "xbutton2": "up", "xbutton1": "down"}
DEFAULT_STATE = {"version": 1, "enabled": {name: True for name in ACTIONS}}
_STOP = False
EVENT = struct.Struct("@llHHi")
SETUP = struct.Struct("@HHHH80sI")


def state_dir() -> Path:
    root = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
    path = root / "workstation"
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def runtime_dir() -> Path:
    path = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "workstation-input"
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def read_state() -> dict:
    try:
        value = json.loads((state_dir() / "input-actions.json").read_text())
        enabled = value.get("enabled", {})
        if isinstance(enabled, dict):
            return {"version": 1, "enabled": {name: bool(enabled.get(name, True)) for name in ACTIONS}}
    except (OSError, ValueError, TypeError):
        pass
    return json.loads(json.dumps(DEFAULT_STATE))


def write_state(value: dict) -> None:
    path = state_dir() / "input-actions.json"
    temporary = path.with_suffix(".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def enabled(name: str) -> bool:
    with (state_dir() / "input-actions.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return read_state()["enabled"].get(name, True)


def apply_keyd_action(name: str, value: bool) -> None:
    if name not in KEYD_ACTIONS:
        raise ValueError("unknown keyd input action")
    result = subprocess.run(
        [
            "sudo",
            "-n",
            KEYD_CONTROL,
            name,
            "enable" if value else "disable",
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(detail or f"failed to apply keyd action: {name}")


def set_enabled(name: str, value: bool) -> None:
    if name not in ACTIONS:
        raise ValueError("unknown input action")
    with (state_dir() / "input-actions.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = read_state()
        if name in KEYD_ACTIONS:
            # Apply first so the persisted state never claims a change that
            # the system key remapper rejected.
            apply_keyd_action(name, value)
        data["enabled"][name] = value
        write_state(data)
    if not value and name in DIRECTIONS:
        stop(name)


def speed_path() -> Path:
    return runtime_dir() / "speed"


def current_speed() -> str:
    try:
        value = speed_path().read_text().strip()
        return value if value in {"slow", "fast"} else "slow"
    except OSError:
        speed_path().write_text("slow\n")
        return "slow"


def toggle_speed() -> str:
    path = speed_path()
    current = current_speed()
    value = "fast" if current == "slow" else "slow"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(value + "\n")
    os.replace(temporary, path)
    return value


def pid_path(name: str) -> Path:
    if name not in DIRECTIONS:
        raise ValueError("unknown input action")
    return runtime_dir() / f"{name}.pid"


def worker_lock(name: str):
    if name not in DIRECTIONS:
        raise ValueError("unknown input action")
    return (runtime_dir() / f"{name}.lock").open("a")


def read_worker_pid(path: Path) -> int | None:
    try:
        pid = int(path.read_text(encoding="ascii").strip())
    except (OSError, ValueError):
        return None
    return pid if pid > 1 else None


def worker_process_matches(pid: int, name: str) -> bool:
    """Avoid signalling an unrelated process if a stale PID was reused."""
    try:
        argv = [
            item.decode(errors="replace")
            for item in Path(f"/proc/{pid}/cmdline").read_bytes().split(bytes((0,)))
            if item
        ]
    except OSError:
        return False
    try:
        script_index = argv.index(str(Path(__file__).resolve()))
    except ValueError:
        return False
    return argv[script_index + 1:script_index + 3] == ["worker", name]


def worker_command(name: str) -> list[str]:
    if name not in DIRECTIONS:
        raise ValueError("unknown scroll action")
    return [sys.executable, str(Path(__file__).resolve()), "worker", name]


def start(name: str) -> None:
    if name not in DIRECTIONS:
        raise ValueError("unknown scroll action")
    if not enabled(name):
        return

    path = pid_path(name)
    with worker_lock(name) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        previous_pid = read_worker_pid(path)
        if previous_pid is not None and worker_process_matches(previous_pid, name):
            return
        path.unlink(missing_ok=True)
        process = subprocess.Popen(
            worker_command(name),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
        temporary = path.with_suffix(".tmp")
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as stream:
            stream.write(str(process.pid))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)


def clear_worker_pid(name: str) -> None:
    """Remove the PID file only when it still belongs to this worker."""
    path = pid_path(name)
    with worker_lock(name) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if read_worker_pid(path) == os.getpid():
            path.unlink(missing_ok=True)


def stop(name: str) -> None:
    if name not in DIRECTIONS:
        raise ValueError("unknown input action")
    path = pid_path(name)
    with worker_lock(name) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        pid = read_worker_pid(path)
        if pid is None:
            path.unlink(missing_ok=True)
            return
        if not worker_process_matches(pid, name):
            path.unlink(missing_ok=True)
            return
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            path.unlink(missing_ok=True)


def iowr(letter: str, number: int, size: int) -> int:
    return (1 << 30) | (size << 16) | (ord(letter) << 8) | number


def create_wheel_device() -> int:
    fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
    try:
        fcntl.ioctl(fd, iowr("U", 100, 4), 0)  # EV_SYN
        fcntl.ioctl(fd, iowr("U", 100, 4), 2)  # EV_REL
        fcntl.ioctl(fd, iowr("U", 102, 4), 8)  # REL_WHEEL
        name = b"Workstation held-scroll"
        setup = SETUP.pack(0x03, 0x01, 0x01, 1, name, 0)
        fcntl.ioctl(fd, iowr("U", 3, SETUP.size), setup)
        fcntl.ioctl(fd, 0x5501)  # UI_DEV_CREATE
        return fd
    except Exception:
        os.close(fd)
        raise


def emit_wheel(fd: int, direction: str) -> None:
    seconds, micros = divmod(time.time_ns() // 1000, 1_000_000)
    value = 1 if direction == "up" else -1
    os.write(fd, EVENT.pack(seconds, micros, 2, 8, value))
    os.write(fd, EVENT.pack(seconds, micros, 0, 0, 0))


def handle_stop(_signum: int, _frame: object) -> None:
    global _STOP
    _STOP = True


def worker(name: str, direction: str) -> int:
    signal.signal(signal.SIGTERM, handle_stop)
    fd = create_wheel_device()
    try:
        while not _STOP and enabled(name):
            emit_wheel(fd, direction)
            rate = 20 if current_speed() == "slow" else 45
            time.sleep(1 / rate)
    finally:
        try:
            fcntl.ioctl(fd, 0x5502)  # UI_DEV_DESTROY
        finally:
            os.close(fd)
            clear_worker_pid(name)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=["start", "stop", "speed", "enable", "disable", "status", "session-start", "worker"],
    )
    parser.add_argument("action", nargs="?", choices=ACTIONS)
    args = parser.parse_args()

    try:
        if args.command == "worker":
            if args.action not in DIRECTIONS:
                parser.error("worker requires one of the four scroll directions")
            return worker(args.action, DIRECTIONS[args.action])
        if args.command == "session-start":
            state = read_state()["enabled"]
            for name in KEYD_ACTIONS:
                apply_keyd_action(name, state[name])
            speed_path().write_text("slow\n", encoding="ascii")
            return 0
        if args.command == "speed":
            if enabled("speed-toggle"):
                print(toggle_speed())
            else:
                print(current_speed())
        elif args.command == "status":
            print(json.dumps({"enabled": read_state()["enabled"], "speed": current_speed()}, indent=2))
        else:
            if not args.action:
                parser.error(f"{args.command} requires an action")
            if args.command == "start":
                start(args.action)
            elif args.command == "stop":
                stop(args.action)
            else:
                set_enabled(args.action, args.command == "enable")
        return 0
    except (OSError, RuntimeError, ValueError) as error:
        print(f"workstation-scroll: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
