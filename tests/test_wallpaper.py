"""Tests for mutable Sway wallpaper state and default recovery."""

import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("wallpaper", ROOT / "scripts/sway/wallpaper.py")
wallpaper = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(wallpaper)


class WallpaperStateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"XDG_STATE_HOME": self.temp.name})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def test_missing_state_uses_the_supplied_theme_background(self):
        self.assertEqual(
            wallpaper.load("#282C34"),
            {"kind": "solid", "color": "#282C34"},
        )

    def test_invalid_json_shape_uses_safe_default(self):
        wallpaper.state_path().parent.mkdir(parents=True)
        wallpaper.state_path().write_text(json.dumps(["not", "a", "mapping"]), encoding="utf-8")
        self.assertEqual(
            wallpaper.load("#282C34"),
            {"kind": "solid", "color": "#282C34"},
        )

    def test_invalid_solid_color_uses_safe_default(self):
        wallpaper.state_path().parent.mkdir(parents=True)
        wallpaper.state_path().write_text(json.dumps({"kind": "solid", "color": "red"}), encoding="utf-8")
        self.assertEqual(
            wallpaper.load("#282C34"),
            {"kind": "solid", "color": "#282C34"},
        )

    def test_valid_solid_color_is_restored(self):
        wallpaper.save({"kind": "solid", "color": "#1E2127"})
        self.assertEqual(
            wallpaper.load("#282C34"),
            {"kind": "solid", "color": "#1E2127"},
        )


if __name__ == "__main__":
    unittest.main()
