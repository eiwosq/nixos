from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


capture = load_module("wayland_capture", ROOT / "scripts/wayland/capture.py")


class ScreenshotWorkflowTests(unittest.TestCase):
    def test_region_geometry_parser_rejects_invalid_selection(self) -> None:
        self.assertEqual(capture.parse_geometry("100,200 800x600"), (100, 200, 800, 600))
        for value in ("", "bad", "0,0 1x1", "0,0 640x"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                capture.parse_geometry(value)

    def test_save_as_path_always_uses_png_extension(self) -> None:
        self.assertEqual(str(capture.normalize_png_path("/tmp/image")), "/tmp/image.png")
        self.assertEqual(str(capture.normalize_png_path("/tmp/image.jpg")), "/tmp/image.png")
        self.assertEqual(str(capture.normalize_png_path("/tmp/image.PNG")), "/tmp/image.PNG")

    def test_ocr_uses_russian_and_english_trained_data(self) -> None:
        self.assertEqual(
            capture.ocr_command(Path("/tmp/region.png")),
            ["tesseract", "/tmp/region.png", "stdout", "-l", "eng+rus", "--psm", "3"],
        )


if __name__ == "__main__":
    unittest.main()
