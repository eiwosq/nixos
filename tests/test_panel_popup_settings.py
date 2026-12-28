"""Tests for the shared GTK4 timer/audio popup backend contracts."""

from __future__ import annotations

import json
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "waybar"))

import audio  # noqa: E402
import panel  # noqa: E402


class TimerPopupSettingsTests(unittest.TestCase):
    def test_mm_ss_parser_accepts_more_than_one_hour(self):
        self.assertEqual(panel.parse_timer_duration("42:00"), 2520)
        self.assertEqual(panel.parse_timer_duration("1440:00"), 86400)

    def test_mm_ss_parser_rejects_invalid_seconds_and_zero(self):
        for value in ("", "0:00", "1:60", "-1:20", "1:2", "12:99", "1440:01", "x:20"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    panel.parse_timer_duration(value)

    def test_saving_default_does_not_restart_or_replace_running_countdown(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "timer.json").write_text(
                json.dumps({
                    "version": 1,
                    "value": 417,
                    "preset": 2100,
                    "started_at": 1234.5,
                }),
                encoding="utf-8",
            )
            with patch.object(panel, "state_root", return_value=root):
                panel.save_timer_default(3600)

            state = json.loads((root / "timer.json").read_text(encoding="utf-8"))
            self.assertEqual(state["preset"], 3600)
            self.assertEqual(state["value"], 417)
            self.assertEqual(state["started_at"], 1234.5)
            history = [
                json.loads(line)
                for line in (root / "history.log").read_text(encoding="utf-8").splitlines()
            ]
            self.assertEqual(history[-1]["action"], "default-change")
            self.assertEqual(history[-1]["seconds"], 3600)


class MicrophoneGainTests(unittest.TestCase):
    def setUp(self):
        self.device = audio.Device(7, "serial-7", "input.node", "USB microphone")

    def test_mic_gain_allows_150_percent_and_uses_matching_pipewire_limit(self):
        with (
            patch.object(audio, "devices", return_value=[self.device]),
            patch.object(audio, "current_device", return_value=self.device),
            patch.object(audio, "execute", return_value=True) as execute,
        ):
            error = audio.apply(
                "mic", self.device, self.device, "gain", 150, maximum=150
            )
        self.assertIsNone(error)
        execute.assert_called_once_with("wpctl", "set-volume", "-l", "1.50", "7", "150%")

    def test_mic_gain_rejects_values_above_150_percent(self):
        with (
            patch.object(audio, "devices", return_value=[self.device]),
            patch.object(audio, "current_device", return_value=self.device),
            patch.object(audio, "execute") as execute,
        ):
            error = audio.apply(
                "mic", self.device, self.device, "gain", 151, maximum=150
            )
        self.assertEqual(error, "Invalid volume or gain.")
        execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
