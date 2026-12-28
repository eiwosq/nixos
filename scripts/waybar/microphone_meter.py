"""Real microphone input-level sampling through the PipeWire PulseAudio server."""

from __future__ import annotations

import math
import os
import select
import subprocess
import threading
from collections.abc import Callable


def pcm_rms_percent(pcm: bytes) -> float:
    """Return signed 16-bit little-endian PCM RMS as a 0..100 amplitude value."""
    usable = len(pcm) & ~1
    if usable == 0:
        return 0.0
    total = 0
    count = usable // 2
    for offset in range(0, usable, 2):
        sample = int.from_bytes(pcm[offset:offset + 2], "little", signed=True)
        total += sample * sample
    rms = math.sqrt(total / count)
    value = rms * (100.0 / 32768.0)
    return min(100.0, max(0.0, value)) if math.isfinite(value) else 0.0


class MicrophoneLevelMonitor:
    """Capture the current default source without blocking the GTK main loop."""

    FRAME_BYTES = 640  # 20 ms at 16 kHz, mono, signed 16-bit PCM.
    REPORT_BYTES = FRAME_BYTES * 5

    def __init__(self, callback: Callable[[float | None, str | None], None]) -> None:
        self.callback = callback
        self._lock = threading.Lock()
        self._stop_event: threading.Event | None = None
        self._thread: threading.Thread | None = None
        self._process: subprocess.Popen[bytes] | None = None

    @property
    def running(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        self.stop()
        stop_event = threading.Event()
        thread = threading.Thread(
            target=self._capture,
            args=(stop_event,),
            name="workstation-microphone-meter",
            daemon=True,
        )
        with self._lock:
            self._stop_event = stop_event
            self._thread = thread
        thread.start()

    def stop(self) -> None:
        with self._lock:
            stop_event = self._stop_event
            process = self._process
            self._stop_event = None
            self._thread = None
        if stop_event is not None:
            stop_event.set()
        if process is not None and process.poll() is None:
            try:
                process.terminate()
            except OSError:
                pass

    def _capture(self, stop_event: threading.Event) -> None:
        command = [
            "parec",
            "--raw",
            "--format=s16le",
            "--rate=16000",
            "--channels=1",
            "--device=@DEFAULT_SOURCE@",
        ]
        process: subprocess.Popen[bytes] | None = None
        try:
            if stop_event.is_set():
                return
            process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                bufsize=0,
            )
            with self._lock:
                self._process = process
            if stop_event.is_set():
                process.terminate()
                return
            assert process.stdout is not None
            descriptor = process.stdout.fileno()
            pending = bytearray()
            while not stop_event.is_set():
                readable, _, _ = select.select([descriptor], [], [], 0.25)
                if not readable:
                    status = process.poll()
                    if status is not None:
                        raise RuntimeError(f"parec stopped with exit status {status}")
                    continue
                chunk = os.read(descriptor, 4096)
                if not chunk:
                    status = process.poll()
                    raise RuntimeError(
                        f"parec closed the audio stream (exit status {status})"
                    )
                pending.extend(chunk)
                while len(pending) >= self.REPORT_BYTES:
                    frame = bytes(pending[:self.REPORT_BYTES])
                    del pending[:self.REPORT_BYTES]
                    self.callback(pcm_rms_percent(frame), None)
        except FileNotFoundError:
            if not stop_event.is_set():
                self.callback(None, "parec is not installed")
        except (OSError, RuntimeError, ValueError) as error:
            if not stop_event.is_set():
                self.callback(None, str(error) or "Microphone capture failed")
        finally:
            if process is not None:
                if process.poll() is None:
                    try:
                        process.terminate()
                    except OSError:
                        pass
                try:
                    process.wait(timeout=1.0)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                if process.stdout is not None:
                    process.stdout.close()
            with self._lock:
                if self._process is process:
                    self._process = None
