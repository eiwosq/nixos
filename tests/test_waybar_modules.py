"""Regression tests for Waybar device helpers and tray state."""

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


def load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {relative}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


audio = load("waybar_audio_test", "scripts/waybar/audio.py")
brightness = load("waybar_brightness_test", "scripts/waybar/brightness.py")
tray_state = load("waybar_tray_state_test", "scripts/waybar/tray_state.py")


class AudioTests(unittest.TestCase):
    def test_volume_parser_reads_normal_level(self):
        self.assertEqual(audio.parse_volume("Volume: 0.57\n"), (57, False))

    def test_volume_parser_reads_muted_state(self):
        self.assertEqual(audio.parse_volume("Volume: 0.45 [MUTED]\n"), (45, True))

    def test_volume_parser_rejects_non_finite_or_malformed_values(self):
        self.assertIsNone(audio.parse_volume("Volume: nan\n"))
        self.assertIsNone(audio.parse_volume("not a volume"))

    def test_output_icon_identifies_transport(self):
        self.assertEqual(audio.output_icon('device.bus = "bluetooth"'), "󰥰")
        self.assertEqual(audio.output_icon("device.api = hdmi"), "󰍹")
        self.assertEqual(audio.output_icon('device.bus = "usb"'), "󰕓")


class BrightnessTests(unittest.TestCase):
    def test_percent_is_clamped(self):
        self.assertEqual(brightness.clamp_percent(-5), 0)
        self.assertEqual(brightness.clamp_percent(106), 100)
        self.assertEqual(brightness.clamp_percent(42.4), 42)

    def test_non_finite_percent_is_rejected(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    brightness.clamp_percent(value)

    def test_backlight_apply_uses_selected_device_and_percentage(self):
        result = type("Result", (), {"returncode": 0})()
        with patch.object(brightness, "run", return_value=result) as mocked:
            self.assertTrue(brightness.apply(
                {"kind": "backlight", "key": "intel_backlight"}, 73
            ))
        mocked.assert_called_once_with(
            "brightnessctl", "--device", "intel_backlight", "set", "73%"
        )

    def test_ddc_apply_uses_selected_display(self):
        result = type("Result", (), {"returncode": 0})()
        with patch.object(brightness, "run", return_value=result) as mocked:
            self.assertTrue(brightness.apply(
                {"kind": "ddc", "key": "2"}, 64
            ))
        mocked.assert_called_once_with(
            "ddcutil", "--display", "2", "setvcp", "10", "64"
        )


class TrayStateTests(unittest.TestCase):
    def test_item_key_prefers_sni_id(self):
        self.assertEqual(
            tray_state.item_key({"Id": "org.telegram.desktop", "Title": "Telegram"}, ":1.42"),
            "org.telegram.desktop",
        )

    def test_item_key_falls_back_to_title_and_service(self):
        self.assertEqual(tray_state.item_key({"Title": "Sync"}, ":1.42"), "Sync")
        self.assertEqual(tray_state.item_key({}, ":1.42"), ":1.42")

    def test_hidden_assignment_persists_with_private_permissions(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(
            os.environ, {"XDG_STATE_HOME": temporary}
        ):
            tray_state.save_hidden({"telegram", "syncthing"})
            self.assertEqual(tray_state.load_hidden(), {"telegram", "syncthing"})
            path = Path(temporary) / "workstation-panel/tray.json"
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)

    def test_invalid_assignment_file_falls_back_to_empty(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(
            os.environ, {"XDG_STATE_HOME": temporary}
        ):
            path = tray_state.state_path()
            path.parent.mkdir(parents=True)
            path.write_text("{", encoding="utf-8")
            self.assertEqual(tray_state.load_hidden(), set())

    def test_overflow_count_is_saved_and_loaded_privately(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(
            os.environ, {"XDG_RUNTIME_DIR": temporary}
        ):
            tray_state.save_overflow_count(4)
            self.assertEqual(tray_state.load_overflow_count(), 4)
            path = Path(temporary) / "workstation-waybar/overflow-count"
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)

    def test_invalid_overflow_count_is_rejected(self):
        for value in (-1, True, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                tray_state.save_overflow_count(value)

    def test_corrupt_overflow_count_falls_back_to_zero(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(
            os.environ, {"XDG_RUNTIME_DIR": temporary}
        ):
            path = Path(temporary) / "workstation-waybar/overflow-count"
            path.parent.mkdir(parents=True)
            path.write_text("invalid", encoding="ascii")
            self.assertEqual(tray_state.load_overflow_count(), 0)


if __name__ == "__main__":
    unittest.main()
