"""Tests for Waybar system indicator output."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "waybar_status_test", ROOT / "scripts/waybar/status.py"
)
if spec is None or spec.loader is None:
    raise RuntimeError("cannot load Waybar status module")
status = importlib.util.module_from_spec(spec)
spec.loader.exec_module(status)


class StatusTests(unittest.TestCase):

    def test_battery_average_uses_all_devices_and_charging_state(self):
        data = status.battery_payload([(40, "Discharging"), (60, "Charging")])
        self.assertEqual(data["text"], "󰂄 50%")
        self.assertEqual(data["class"], "charging")
        self.assertIn("2 device(s)", data["tooltip"])

    def test_battery_hides_when_no_devices_exist(self):
        data = status.battery_payload([])
        self.assertEqual(data["text"], "")
        self.assertEqual(data["class"], "unknown")

    def test_tray_manager_remains_available_with_no_hidden_icons(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(
            os.environ, {"XDG_RUNTIME_DIR": temporary}
        ):
            from contextlib import redirect_stdout
            from io import StringIO
            output = StringIO()
            with redirect_stdout(output):
                status.tray()
        data = json.loads(output.getvalue())
        self.assertEqual(data["text"], "›")
        self.assertEqual(data["class"], "idle")

    def test_tray_status_reports_hidden_icon_count(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(
            os.environ, {"XDG_RUNTIME_DIR": temporary}
        ):
            path = Path(temporary) / "workstation-waybar"
            path.mkdir()
            (path / "overflow-count").write_text("4", encoding="ascii")
            from contextlib import redirect_stdout
            from io import StringIO
            output = StringIO()
            with redirect_stdout(output):
                status.tray()
        data = json.loads(output.getvalue())
        self.assertIn("4 currently hidden", data["tooltip"])
        self.assertEqual(data["class"], "active")


if __name__ == "__main__":
    unittest.main()
