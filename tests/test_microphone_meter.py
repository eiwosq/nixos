"""Tests for real microphone PCM level calculation."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "waybar"))

from microphone_meter import pcm_rms_percent  # noqa: E402


class MicrophoneMeterTests(unittest.TestCase):
    def test_empty_and_silent_buffers_report_zero(self):
        self.assertEqual(pcm_rms_percent(b""), 0.0)
        self.assertEqual(pcm_rms_percent(b"\x00\x00" * 32), 0.0)

    def test_full_scale_signal_reports_one_hundred_percent(self):
        self.assertAlmostEqual(pcm_rms_percent(b"\xff\x7f" * 32), 100.0, delta=0.01)

    def test_negative_full_scale_is_supported(self):
        self.assertAlmostEqual(pcm_rms_percent(b"\x00\x80" * 32), 100.0)

    def test_level_is_rms_amplitude_not_peak_amplitude(self):
        self.assertAlmostEqual(pcm_rms_percent(b"\x00\x40" * 16), 50.0)

    def test_odd_trailing_byte_is_ignored(self):
        self.assertEqual(pcm_rms_percent(b"\x00\x40\xff"), 50.0)


if __name__ == "__main__":
    unittest.main()
