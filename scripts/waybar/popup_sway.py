"""Sway IPC helpers for popup work-area bounds and geometry-change events."""

from __future__ import annotations

import json
import subprocess
import threading
from typing import Any, Callable, Mapping, Sequence

from popup_geometry import Rect


class PopupSwayError(RuntimeError):
    """Raised when Sway cannot provide trustworthy popup geometry."""


def parse_workspace_area(
    payload: str | bytes | Sequence[Mapping[str, Any]],
    output_name: str,
    output: Rect,
) -> Rect:
    """Return the visible workspace rectangle for one output.

    Sway reports workspace rects in compositor-global logical coordinates.
    Those rectangles exclude exclusive areas reserved by panels and docks.
    """

    if isinstance(payload, (str, bytes)):
        try:
            workspaces = json.loads(payload)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise PopupSwayError(f"Sway returned invalid workspace JSON: {error}") from error
    else:
        workspaces = payload

    if not isinstance(workspaces, list):
        raise PopupSwayError("Sway workspace response must be a JSON array")

    matches = [
        workspace
        for workspace in workspaces
        if isinstance(workspace, Mapping)
        and workspace.get("output") == output_name
        and workspace.get("visible") is True
    ]
    if len(matches) != 1:
        raise PopupSwayError(
            f"expected one visible workspace on {output_name!r}, found {len(matches)}"
        )

    raw_rect = matches[0].get("rect")
    if not isinstance(raw_rect, Mapping):
        raise PopupSwayError("Sway workspace response has no rectangle")

    values = {}
    for key in ("x", "y", "width", "height"):
        value = raw_rect.get(key)
        if type(value) is not int:
            raise PopupSwayError(f"Sway workspace rect.{key} must be an integer")
        values[key] = value

    try:
        area = Rect(**values)
    except ValueError as error:
        raise PopupSwayError(f"Sway workspace rectangle is invalid: {error}") from error

    if (
        area.x < output.x
        or area.y < output.y
        or area.right > output.right
        or area.bottom > output.bottom
    ):
        raise PopupSwayError("Sway workspace rectangle lies outside the reported monitor")
    return area


def query_workspace_area(
    output_name: str,
    output: Rect,
    *,
    timeout: float = 0.6,
    runner: Callable[..., Any] = subprocess.run,
) -> Rect:
    """Query Sway for the active work area without blocking the GTK thread."""

    try:
        result = runner(
            ["swaymsg", "-t", "get_workspaces", "-r"],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise PopupSwayError(f"cannot query Sway workspace geometry: {error}") from error

    if result.returncode != 0:
        diagnostic = (result.stderr or "").strip()[:240]
        raise PopupSwayError(
            "Sway workspace query failed" + (f": {diagnostic}" if diagnostic else "")
        )
    return parse_workspace_area(result.stdout, output_name, output)


def watch_workspace_geometry(
    stop_event: threading.Event,
    on_change: Callable[[], None],
    *,
    on_process: Callable[[Any], None] | None = None,
    popen: Callable[..., Any] = subprocess.Popen,
) -> None:
    """Watch output/workspace IPC events until stopped."""

    process = None
    try:
        process = popen(
            [
                "swaymsg",
                "-m",
                "-t",
                "subscribe",
                '[ "output", "workspace" ]',
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        if on_process is not None:
            on_process(process)
        if process.stdout is None:
            raise PopupSwayError("Sway event subscription has no output stream")

        for line in process.stdout:
            if stop_event.is_set():
                break
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(event, dict) and "change" in event:
                on_change()

        if not stop_event.is_set():
            return_code = process.poll()
            raise PopupSwayError(
                "Sway event subscription ended unexpectedly"
                + (f" (exit status {return_code})" if return_code is not None else "")
            )
    except (OSError, subprocess.SubprocessError) as error:
        if not stop_event.is_set():
            raise PopupSwayError(f"cannot monitor Sway geometry events: {error}") from error
    finally:
        if process is not None:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=0.5)
            if process.stdout is not None:
                process.stdout.close()
