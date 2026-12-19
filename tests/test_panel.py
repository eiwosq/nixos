"""Hardware-independent tests for Polybar label formatting and visibility."""
import importlib
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


class PanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = tempfile.TemporaryDirectory()
        cls.env = patch.dict(os.environ, {"XDG_RUNTIME_DIR": cls.runtime.name})
        cls.env.start()
        cls.script_dir = str(Path(__file__).resolve().parents[1] / "scripts/polybar")
        sys.path.insert(0, cls.script_dir)
        cls.panel = importlib.import_module("panel")

    @classmethod
    def tearDownClass(cls):
        sys.path.remove(cls.script_dir)
        cls.env.stop()
        cls.runtime.cleanup()

    def test_short_name_padded_to_fixed_width(self):
        self.assertEqual(self.panel.fixed_name("Wi", 5), "Wi\u00a0\u00a0\u00a0")

    def test_exact_length_unchanged(self):
        self.assertEqual(self.panel.fixed_name("ABCDE", 5), "ABCDE")

    def test_long_name_uses_single_ellipsis(self):
        self.assertEqual(self.panel.fixed_name("abcdef", 5), "abcd…")

    def test_wide_character_padding(self):
        self.assertEqual(self.panel.fixed_name("界界界", 6), "界界界")
        self.assertEqual(self.panel.fixed_name("界界界", 4), "界…\u00a0")

    def test_format_tag_sanitized(self):
        self.assertNotIn("%", self.panel.fixed_name("%{A}", 5))

    def test_no_player_or_stopped_hides_music(self):
        for status in ("", "Stopped"):
            with self.subTest(status=status), patch.object(self.panel, "run", return_value=status):
                self.assertEqual(self.panel.music(), "")

    def test_paused_player_stays_visible(self):
        with patch.object(self.panel, "run", side_effect=["Paused", "Track"]):
            self.assertEqual(self.panel.music(), "Ⅱ Track" + "\u00a0" * 7)

    def test_no_battery_hides_battery_module(self):
        with patch.object(self.panel.Path, "glob", return_value=[]):
            self.assertEqual(self.panel.battery(), "")


if __name__ == "__main__":
    unittest.main()
