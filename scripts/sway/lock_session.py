#!/usr/bin/env python3
"""Lock Sway and power displays down only while the session is locked."""

from __future__ import annotations

import argparse
import logging
import os
import select
import signal
import socket
import subprocess
import time
from typing import Optional, Sequence

DISPLAY_OFF_AFTER_SECONDS = 60
LOCK_READY_TIMEOUT_SECONDS = 15
DISPLAY_IDLE_RETRY_SECONDS = 2.0
DISPLAY_IDLE_STARTUP_GRACE_SECONDS = 0.2
POLL_INTERVAL_SECONDS = 0.2

LOG = logging.getLogger("workstation-lock-session")
_ACTIVE_PROCESSES: dict[str, Optional[subprocess.Popen]] = {"lock": None, "idle": None}
_STOP_REQUESTED = False


def swaylock_arguments(ready_fd: int, color: str) -> list[str]:
    """Use swaylock's readiness FD, emitted only after the session is locked."""
    return ["swaylock", "--ready-fd", str(ready_fd), "--color", color]


def display_idle_arguments(timeout: int = DISPLAY_OFF_AFTER_SECONDS) -> list[str]:
    """Build the lock-scoped idle observer and its input/resume actions."""
    if timeout <= 0:
        raise ValueError("display power timeout must be positive")
    return [
        "swayidle", "-w",
        "timeout", str(timeout), 'swaymsg "output * power off"',
        "resume", 'swaymsg "output * power on"',
        "after-resume", 'swaymsg "output * power on"',
    ]


def notify_systemd_ready() -> None:
    """Mark the Type=notify service ready after swaylock has locked the session."""
    address = os.environ.get("NOTIFY_SOCKET")
    if not address:
        raise RuntimeError("NOTIFY_SOCKET is not set for the lock service")
    if address.startswith("@"):
        address = "\0" + address[1:]
    payload = b"READY=1\nSTATUS=Sway session is locked"
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as notification:
        notification.connect(address)
        notification.sendall(payload)


def set_displays_power(state: str) -> bool:
    """Power all Sway outputs without disabling them or moving their workspaces."""
    if state not in {"on", "off"}:
        raise ValueError("display power state must be 'on' or 'off'")
    try:
        result = subprocess.run(
            ["swaymsg", f"output * power {state}"],
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        LOG.warning("Could not power displays %s: %s", state, error)
        return False
    if result.returncode != 0:
        LOG.warning(
            "Sway rejected display power %s (exit %s): %s",
            state, result.returncode, result.stderr.strip(),
        )
        return False
    return True


def terminate_process(process: Optional[subprocess.Popen], name: str) -> None:
    if process is None or process.poll() is not None:
        return
    LOG.debug("Stopping %s helper", name)
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        LOG.warning("%s helper did not stop; sending SIGKILL", name)
        process.kill()
        process.wait(timeout=2)


def wait_for_lock_ready(process: subprocess.Popen, read_fd: int, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while not _STOP_REQUESTED:
        if process.poll() is not None:
            raise RuntimeError(
                f"swaylock exited before locking (status {process.returncode})"
            )
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("swaylock did not confirm the lock before timeout")
        try:
            readable, _, _ = select.select(
                [read_fd], [], [], min(remaining, POLL_INTERVAL_SECONDS)
            )
        except InterruptedError:
            continue
        if not readable:
            continue
        notification = os.read(read_fd, 1)
        if notification == b"\n":
            return
        if notification == b"":
            raise RuntimeError("swaylock closed its readiness pipe before locking")
        raise RuntimeError(f"unexpected swaylock readiness data: {notification!r}")
    raise InterruptedError("lock startup was interrupted")


def start_swaylock(color: str) -> subprocess.Popen:
    read_fd, write_fd = os.pipe()
    try:
        try:
            process = subprocess.Popen(
                swaylock_arguments(write_fd, color),
                pass_fds=(write_fd,),
                close_fds=True,
            )
            _ACTIVE_PROCESSES["lock"] = process
        except Exception:
            os.close(read_fd)
            raise
    finally:
        os.close(write_fd)

    try:
        wait_for_lock_ready(process, read_fd, LOCK_READY_TIMEOUT_SECONDS)
    except Exception:
        terminate_process(process, "swaylock")
        raise
    finally:
        os.close(read_fd)

    LOG.info("swaylock confirmed that the session is locked")
    return process


def start_display_idle_manager() -> subprocess.Popen:
    process = subprocess.Popen(display_idle_arguments(), close_fds=True)
    time.sleep(DISPLAY_IDLE_STARTUP_GRACE_SECONDS)
    if process.poll() is not None:
        raise RuntimeError(f"swayidle exited during startup (status {process.returncode})")
    LOG.info(
        "Display power observer active: off after %s seconds without input",
        DISPLAY_OFF_AFTER_SECONDS,
    )
    return process


def handle_stop_signal(signum: int, _frame: object) -> None:
    global _STOP_REQUESTED
    _STOP_REQUESTED = True
    LOG.info("Received signal %s; stopping the lock session", signum)
    for name in ("idle", "lock"):
        process = _ACTIVE_PROCESSES.get(name)
        if process is not None and process.poll() is None:
            process.terminate()


def run(color: str) -> int:
    signal.signal(signal.SIGTERM, handle_stop_signal)
    signal.signal(signal.SIGINT, handle_stop_signal)
    lock_process: Optional[subprocess.Popen] = None
    idle_process: Optional[subprocess.Popen] = None
    retry_at = 0.0

    try:
        lock_process = start_swaylock(color)

        # Start the lock-scoped idle observer before reporting READY. This is
        # important for a pre-suspend request: systemctl must not return to
        # swayidle until the post-lock 60-second timer is listening for input.
        try:
            idle_process = start_display_idle_manager()
            _ACTIVE_PROCESSES["idle"] = idle_process
        except (OSError, RuntimeError) as error:
            LOG.error("Could not start swayidle display observer: %s", error)
            retry_at = time.monotonic() + DISPLAY_IDLE_RETRY_SECONDS

        # Keep the lock fail-safe even if the optional display observer failed:
        # retry it in the loop, but do not unlock the session or block forever.
        notify_systemd_ready()

        while lock_process.poll() is None and not _STOP_REQUESTED:
            now = time.monotonic()
            if idle_process is not None and idle_process.poll() is not None:
                LOG.error(
                    "swayidle exited with status %s; restarting the display observer",
                    idle_process.returncode,
                )
                idle_process = None
                _ACTIVE_PROCESSES["idle"] = None
                set_displays_power("on")
                retry_at = now

            if idle_process is None and now >= retry_at:
                try:
                    idle_process = start_display_idle_manager()
                    _ACTIVE_PROCESSES["idle"] = idle_process
                except (OSError, RuntimeError) as error:
                    LOG.error("Could not start swayidle display observer: %s", error)
                    idle_process = None
                    _ACTIVE_PROCESSES["idle"] = None
                    retry_at = time.monotonic() + DISPLAY_IDLE_RETRY_SECONDS

            time.sleep(POLL_INTERVAL_SECONDS)

        if _STOP_REQUESTED and lock_process.poll() is None:
            terminate_process(lock_process, "swaylock")
        return lock_process.wait()
    finally:
        terminate_process(idle_process, "swayidle")
        if lock_process is not None and lock_process.poll() is None:
            terminate_process(lock_process, "swaylock")
        _ACTIVE_PROCESSES["idle"] = None
        _ACTIVE_PROCESSES["lock"] = None
        # The final on command also covers logout or an unexpected service stop.
        set_displays_power("on")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--color", required=True, help="Six hex digits, without #")
    args = parser.parse_args(argv)
    if len(args.color) != 6 or any(
        character not in "0123456789abcdefABCDEF" for character in args.color
    ):
        parser.error("--color must be exactly six hexadecimal digits")

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    try:
        return run(args.color)
    except (OSError, RuntimeError, TimeoutError, InterruptedError) as error:
        LOG.error("%s", error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
