"""Regression tests for Bootstrap's single-output Waybar runner."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "waybar"))
import runner  # noqa: E402


class WaybarOutputSelectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.environment = mock.patch.dict(
            os.environ,
            {"XDG_CONFIG_HOME": self.temp.name},
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def save_main(self, value: dict) -> None:
        path = Path(self.temp.name) / "workstation" / "displays.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")

    def test_prefers_internal_laptop_panel_when_no_identity_is_saved(self):
        outputs = [
            {"name": "HDMI-A-1", "active": True},
            {"name": "eDP-1", "active": True},
        ]

        self.assertEqual(runner.choose_output(outputs, prefer_internal=True), "eDP-1")

    def test_uses_external_output_when_only_external_is_active(self):
        outputs = [{"name": "HDMI-A-1", "active": True}]

        self.assertEqual(runner.choose_output(outputs), "HDMI-A-1")

    def test_saved_connector_identity_overrides_first_run_default(self):
        self.save_main({"main": {"kind": "connector", "connector": "HDMI-A-1"}})
        outputs = [
            {"name": "eDP-1", "active": True},
            {"name": "HDMI-A-1", "active": True},
        ]

        self.assertEqual(runner.choose_output(outputs), "HDMI-A-1")

    def test_missing_saved_connector_does_not_silently_choose_another_display(self):
        self.save_main({"main": {"kind": "connector", "connector": "DP-1"}})
        outputs = [
            {"name": "eDP-1", "active": True},
            {"name": "HDMI-A-1", "active": True},
        ]

        self.assertIsNone(runner.choose_output(outputs))

    def test_inactive_outputs_are_never_selected(self):
        outputs = [
            {"name": "eDP-1", "active": False},
            {"name": "HDMI-A-1", "active": True},
        ]

        self.assertEqual(runner.choose_output(outputs), "HDMI-A-1")


if __name__ == "__main__":
    unittest.main()
