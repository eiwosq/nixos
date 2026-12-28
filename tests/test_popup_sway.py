"""Tests for Sway workspace geometry consumed by the popup manager."""

from __future__ import annotations

import io
import subprocess
import sys
import threading
from pathlib import Path
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "waybar"))

from popup_geometry import Rect  # noqa: E402
from popup_sway import (  # noqa: E402
    PopupSwayError,
    parse_workspace_area,
    query_workspace_area,
    watch_workspace_geometry,
)


class PopupSwayWorkAreaTests(unittest.TestCase):
    def setUp(self):
        self.output = Rect(-1920, 0, 1920, 1080)
        self.workspace = {
            "name": "2:2",
            "output": "DP-1",
            "visible": True,
            "rect": {"x": -1920, "y": 24, "width": 1920, "height": 1031},
        }

    def test_parses_visible_workspace_area_for_exact_output(self):
        result = parse_workspace_area(
            [self.workspace],
            "DP-1",
            self.output,
        )

        self.assertEqual(result, Rect(-1920, 24, 1920, 1031))

    def test_ignores_invisible_workspaces_on_the_same_output(self):
        invisible = {
            **self.workspace,
            "visible": False,
            "rect": {"x": -1920, "y": 0, "width": 1920, "height": 1080},
        }
        result = parse_workspace_area(
            [invisible, self.workspace],
            "DP-1",
            self.output,
        )

        self.assertEqual(result, Rect(-1920, 24, 1920, 1031))

    def test_rejects_missing_or_ambiguous_visible_workspace(self):
        with self.assertRaisesRegex(PopupSwayError, "found 0"):
            parse_workspace_area([], "DP-1", self.output)
        with self.assertRaisesRegex(PopupSwayError, "found 2"):
            parse_workspace_area([self.workspace, self.workspace], "DP-1", self.output)

    def test_rejects_invalid_or_out_of_bounds_rectangles(self):
        invalid = {**self.workspace, "rect": {"x": False, "y": 0, "width": 100, "height": 100}}
        outside = {**self.workspace, "rect": {"x": -1921, "y": 0, "width": 1920, "height": 1080}}
        for payload in (invalid, outside):
            with self.subTest(payload=payload):
                with self.assertRaises(PopupSwayError):
                    parse_workspace_area([payload], "DP-1", self.output)

    def test_query_uses_sway_workspace_ipc_with_a_timeout(self):
        runner = Mock()
        runner.return_value = subprocess.CompletedProcess(
            args=["swaymsg"],
            returncode=0,
            stdout='[{"output":"DP-1","visible":true,"rect":{"x":-1920,"y":24,"width":1920,"height":1031}}]',
            stderr="",
        )

        result = query_workspace_area(
            "DP-1",
            self.output,
            runner=runner,
            timeout=0.4,
        )

        self.assertEqual(result, Rect(-1920, 24, 1920, 1031))
        runner.assert_called_once()
        self.assertEqual(
            runner.call_args.args[0],
            ["swaymsg", "-t", "get_workspaces", "-r"],
        )
        self.assertEqual(runner.call_args.kwargs["timeout"], 0.4)

    def test_query_reports_missing_sway_session(self):
        runner = Mock(side_effect=FileNotFoundError("swaymsg"))
        with self.assertRaisesRegex(PopupSwayError, "cannot query Sway"):
            query_workspace_area("DP-1", self.output, runner=runner)

    def test_query_preserves_sway_stderr_on_nonzero_exit(self):
        runner = Mock(return_value=subprocess.CompletedProcess(
            args=["swaymsg"],
            returncode=1,
            stdout="",
            stderr="ipc socket unavailable",
        ))

        with self.assertRaisesRegex(PopupSwayError, "ipc socket unavailable"):
            query_workspace_area("DP-1", self.output, runner=runner)


    def test_event_watcher_dispatches_changes_and_reports_unexpected_eof(self):
        class FakeProcess:
            def __init__(self):
                self.stdout = io.StringIO('{"change":"unspecified"}\n')
                self.terminated = False

            def poll(self):
                return 0

            def terminate(self):
                self.terminated = True

            def wait(self, timeout=None):
                return 0

        process = FakeProcess()
        changes = []
        registered = []

        with self.assertRaisesRegex(PopupSwayError, "ended unexpectedly"):
            watch_workspace_geometry(
                threading.Event(),
                lambda: changes.append("change"),
                on_process=registered.append,
                popen=lambda *_args, **_kwargs: process,
            )

        self.assertEqual(changes, ["change"])
        self.assertEqual(registered, [process])
        self.assertTrue(process.stdout.closed)
        self.assertFalse(process.terminated)

    def test_event_watcher_stops_cleanly_when_requested(self):
        class FakeProcess:
            def __init__(self):
                self.stdout = io.StringIO('{"change":"unspecified"}\n')

            def poll(self):
                return 0

            def terminate(self):
                raise AssertionError("already exited")

            def wait(self, timeout=None):
                return 0

        stop_event = threading.Event()
        stop_event.set()
        changes = []

        watch_workspace_geometry(
            stop_event,
            lambda: changes.append("change"),
            popen=lambda *_args, **_kwargs: FakeProcess(),
        )

        self.assertEqual(changes, [])



if __name__ == "__main__":
    unittest.main()
