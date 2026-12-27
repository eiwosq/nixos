"""Hardware-independent tests for the Waybar helpers."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "waybar"))


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


panel = load_module("waybar_panel", ROOT / "scripts/waybar/panel.py")
recording_status = load_module("recording_status", ROOT / "scripts/wayland/recording_status.py")
runner = load_module("waybar_runner", ROOT / "scripts/waybar/runner.py")


class WaybarPanelTests(unittest.TestCase):
    def test_duration_display_changes_to_hours_at_100_minutes(self):
        self.assertEqual(panel.format_duration(5999), "99:59")
        self.assertEqual(panel.format_duration(6000), "01h40")
        self.assertEqual(panel.format_duration(360000), "100h+")

    def test_timer_state_and_history_survive_reloads(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(
            os.environ, {"XDG_STATE_HOME": temporary}
        ):
            with patch.object(panel.time, "time", return_value=1000):
                panel.update("timer", "toggle")
            with patch.object(panel.time, "time", return_value=1015):
                panel.update("timer", "toggle")
            loaded = panel.load_state("timer")
            self.assertIsNone(loaded["started_at"])
            self.assertEqual(loaded["value"], 2085)
            records = [
                json.loads(line)
                for line in (Path(temporary) / "workstation-panel/history.log").read_text().splitlines()
            ]
            self.assertEqual([item["action"] for item in records], ["start", "pause"])

    def test_stopwatch_first_start_is_recorded_as_start(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(
            os.environ, {"XDG_STATE_HOME": temporary}
        ), patch.object(panel.time, "time", return_value=100):
            panel.update("stopwatch", "toggle")
            records = [
                json.loads(line)
                for line in (Path(temporary) / "workstation-panel/history.log").read_text().splitlines()
            ]
        self.assertEqual(records[0]["action"], "start")

    def test_waybar_timer_output_is_json(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(
            os.environ, {"XDG_STATE_HOME": temporary}
        ):
            from contextlib import redirect_stdout
            from io import StringIO
            output = StringIO()
            with redirect_stdout(output), patch.object(panel.time, "time", return_value=100):
                panel.show("timer", waybar=True)
        data = json.loads(output.getvalue())
        self.assertEqual(data["class"], "paused")
        self.assertIn("35:00", data["text"])

    def test_stopwatch_copy_uses_wayland_clipboard(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(
            os.environ, {"XDG_STATE_HOME": temporary}
        ), patch.object(
            panel.subprocess, "run",
            return_value=type("Result", (), {"returncode": 0, "stderr": ""})(),
        ) as run:
            panel.copy_stopwatch()
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0], ["wl-copy"])
        self.assertEqual(run.call_args.kwargs["input"], "00:00")

    def test_recording_indicator_remains_visible_when_idle(self):
        data = recording_status.status_payload(False, None)
        self.assertEqual(data["text"], "● REC")
        self.assertEqual(data["class"], "idle")

    def test_recording_startup_and_pause_states_are_distinct(self):
        starting = recording_status.status_payload(True, None)
        paused = recording_status.status_payload(
            True, {"elapsed": 65, "started": None, "paused": True, "saving": False}
        )
        self.assertEqual(starting["class"], "starting")
        self.assertEqual(paused["class"], "paused")
        self.assertEqual(paused["text"], "Ⅱ 01:05")

    def test_recording_elapsed_time_excludes_pauses(self):
        data = recording_status.status_payload(
            True, {"elapsed": 90, "started": None, "paused": True, "saving": False}
        )
        self.assertEqual(data["text"], "Ⅱ 01:30")

    def test_recording_and_saving_status_classes(self):
        recording = recording_status.status_payload(
            True, {"elapsed": 60, "started": None, "paused": False, "saving": False}
        )
        saving = recording_status.status_payload(
            True, {"elapsed": 60, "started": None, "paused": True, "saving": True}
        )
        self.assertEqual(recording["class"], "recording")
        self.assertEqual(saving["class"], "saving")
        self.assertEqual(saving["text"], "… 01:00")

    def test_runner_selects_configured_monitor_identity(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(
            os.environ, {"XDG_CONFIG_HOME": temporary}
        ):
            identity_dir = Path(temporary) / "workstation"
            identity_dir.mkdir()
            (identity_dir / "displays.json").write_text(
                json.dumps({"main": {"make": "Acme", "model": "Panel", "serial": "42"}})
            )
            outputs = [
                {"name": "DP-2", "active": True, "make": "Other", "model": "Display", "serial": "7"},
                {"name": "HDMI-A-1", "active": True, "make": "Acme", "model": "Panel", "serial": "42"},
            ]
            self.assertEqual(runner.choose_output(outputs), "HDMI-A-1")

    def test_runner_fallback_is_deterministic_and_ignores_inactive_outputs(self):
        outputs = [
            {"name": "DP-2", "active": True},
            {"name": "DP-1", "active": True},
            {"name": "HDMI-A-1", "active": False},
        ]
        with patch.object(runner, "config_home", return_value=Path("/missing")):
            self.assertEqual(runner.choose_output(outputs), "DP-1")


if __name__ == "__main__":
    unittest.main()
