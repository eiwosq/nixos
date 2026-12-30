"""Tests for the deterministic Simp1e Xcursor recoloring transform."""

import importlib.util
from pathlib import Path
import struct
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("recolor_xcursor", ROOT / "scripts/theme/recolor_xcursor.py")
recolor = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(recolor)


def sample_xcursor():
    toc = struct.pack("<3I", recolor.IMAGE_TYPE, 24, 28)
    pixels = [0xFF101010, 0xFFF0F0F0, 0xFFFF0000, 0x00FFFFFF]
    image = struct.pack("<9I", 36, recolor.IMAGE_TYPE, 24, 1, 2, 2, 0, 0, 0)
    image += struct.pack("<4I", *pixels)
    return struct.pack("<4I", recolor.MAGIC, 16, 1, 1) + toc + image


class XcursorRecolorTests(unittest.TestCase):
    def test_outline_fill_accent_and_transparency(self):
        converted, count = recolor.recolor_xcursor(sample_xcursor())
        self.assertEqual(count, 3)
        pixels = struct.unpack_from("<4I", converted, 16 + 12 + 36)
        self.assertEqual(pixels[0], 0xFF282C34)
        self.assertEqual(pixels[1], 0xFFABB2BF)
        self.assertEqual(pixels[2], 0xFFE06C75)
        self.assertEqual(pixels[3], 0x00FFFFFF)

    def test_non_xcursor_file_is_rejected(self):
        with self.assertRaises(ValueError):
            recolor.recolor_xcursor(b"not an Xcursor")

    def test_transparent_cursor_file_is_valid_and_unchanged(self):
        toc = struct.pack("<3I", recolor.IMAGE_TYPE, 24, 28)
        image = struct.pack("<9I", 36, recolor.IMAGE_TYPE, 24, 1, 1, 1, 0, 0, 0)
        image += struct.pack("<I", 0)
        source = struct.pack("<4I", recolor.MAGIC, 16, 1, 1) + toc + image
        converted, count = recolor.recolor_xcursor(source)
        self.assertEqual(converted, source)
        self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
