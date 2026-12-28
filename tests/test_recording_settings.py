"""Focused tests for persistent Wayland recording settings and command construction."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "wayland"))

import recording  # noqa: E402


class RecordingSettingsTests(unittest.TestCase):
    def test_defaults_match_the_approved_recording_presets(self):
        settings = recording.default_settings()
        self.assertEqual(settings["quality"], "1080p30")
        self.assertFalse(settings["record_microphone"])
        self.assertFalse(settings["record_system_audio"])
        self.assertFalse(settings["countdown"])
        self.assertEqual(
            set(recording.QUALITY_PRESETS),
            {"720p30", "1080p30", "1080p60", "1440p30"},
        )

    def test_settings_validation_rejects_unknown_presets_relative_paths_and_wrong_types(self):
        base = recording.default_settings()
        invalid = [
            {**base, "quality": "2160p60"},
            {**base, "output_dir": "Videos"},
            {**base, "record_microphone": "yes"},
            {**base, "countdown": 1},
            {**base, "output_dir": ""},
        ]
        for value in invalid:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    recording.validate_settings(value)

    def test_settings_round_trip_uses_private_atomic_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "workstation" / "recording.json"
            with patch.object(recording, "settings_path", return_value=path):
                saved = recording.save_settings({
                    **recording.default_settings(),
                    "record_microphone": True,
                    "record_system_audio": True,
                    "quality": "1080p60",
                    "countdown": True,
                    "output_dir": str(Path(temporary) / "Videos"),
                })
                loaded = recording.load_settings()

            self.assertEqual(loaded, saved)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
            self.assertTrue(path.read_text(encoding="utf-8").endswith("\n"))
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), saved)

    def test_geometry_accepts_negative_compositor_origins(self):
        self.assertEqual(recording.parse_geometry("-1920,0 1919x1079"), (-1920, 0, 1918, 1078))
        with self.assertRaises(ValueError):
            recording.parse_geometry("invalid")

    def test_output_directory_is_created_and_checked(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "nested" / "recordings"
            result = recording.ensure_output_directory(str(directory))
            self.assertEqual(result, directory)
            self.assertTrue(directory.is_dir())

    def test_audio_sources_are_resolved_independently(self):
        settings = {
            **recording.default_settings(),
            "record_microphone": True,
            "record_system_audio": True,
        }
        outputs = [
            subprocess.CompletedProcess(
                ["pactl"], 0,
                stdout="0 alsa_input.usb-mic.analog-stereo module 0\n"
                       "1 alsa_output.pci-speakers.monitor module 0\n",
                stderr="",
            ),
            subprocess.CompletedProcess(["pactl"], 0, stdout="alsa_input.usb-mic.analog-stereo\n", stderr=""),
            subprocess.CompletedProcess(["pactl"], 0, stdout="alsa_output.pci-speakers\n", stderr=""),
        ]
        with patch.object(recording, "run", side_effect=outputs) as run:
            self.assertEqual(
                recording.audio_capture_sources(settings),
                ["alsa_input.usb-mic.analog-stereo", "alsa_output.pci-speakers.monitor"],
            )
        self.assertEqual(run.call_count, 3)

    def test_missing_requested_audio_source_fails_closed(self):
        settings = {
            **recording.default_settings(),
            "record_microphone": True,
        }
        outputs = [
            subprocess.CompletedProcess(["pactl"], 0, stdout="0 other.input module 0\n", stderr=""),
            subprocess.CompletedProcess(["pactl"], 0, stdout="missing.input\n", stderr=""),
        ]
        with patch.object(recording, "run", side_effect=outputs):
            with self.assertRaisesRegex(RuntimeError, "default microphone"):
                recording.audio_capture_sources(settings)

    def test_video_segment_uses_requested_quality_preset(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            with patch.object(recording.subprocess, "Popen") as popen:
                recording.start_segment(
                    "region", work, 2, "-1920,0 1280x720", "DP-1",
                    {**recording.default_settings(), "quality": "720p30"},
                )
            args = popen.call_args.args[0]
            self.assertIn("-r", args)
            self.assertEqual(args[args.index("-r") + 1], "30")
            self.assertIn("scale=-2:720", args)
            self.assertEqual(args[args.index("-g") + 1], "-1920,0 1280x720")

    def test_audio_segment_mix_contains_both_selected_sources(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            with patch.object(recording.subprocess, "Popen") as popen:
                recording.start_audio_segment(
                    ["mic.source", "speakers.monitor"], work, 4
                )
            args = popen.call_args.args[0]
            self.assertEqual(args.count("-i"), 2)
            self.assertIn("mic.source", args)
            self.assertIn("speakers.monitor", args)
            self.assertIn("amix=inputs=2", args)


if __name__ == "__main__":
    unittest.main()
