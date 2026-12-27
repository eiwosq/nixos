from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


recording = load_module("wayland_recording", ROOT / "scripts/wayland/recording.py")
selector = load_module("selection_overlay", ROOT / "scripts/wayland/selection_overlay.py")


class RecordingGeometryTests(unittest.TestCase):
    def test_parse_geometry_normalizes_even_dimensions(self) -> None:
        self.assertEqual(recording.parse_geometry("1920,0 1279x719"), (1920, 0, 1278, 718))

    def test_parse_geometry_rejects_invalid_or_tiny_rectangle(self) -> None:
        for value in ("bad", "0,0 1x1", "0 0 100x100"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                recording.parse_geometry(value)

    def test_region_must_be_contained_by_exactly_one_output(self) -> None:
        displays = [
            {"name": "DP-1", "rect": {"x": 0, "y": 0, "width": 1920, "height": 1080}},
            {"name": "DP-2", "rect": {"x": 1920, "y": 0, "width": 2560, "height": 1440}},
        ]
        self.assertEqual(recording.validate_single_output((100, 100, 800, 600), displays), "DP-1")
        self.assertEqual(recording.validate_single_output((2000, 100, 800, 600), displays), "DP-2")
        with self.assertRaises(ValueError):
            recording.validate_single_output((1800, 100, 400, 600), displays)

    def test_duration_format_matches_waybar_width(self) -> None:
        self.assertEqual(recording.format_duration(65), "01:05")
        self.assertEqual(recording.format_duration(6001), "01h40")
        self.assertEqual(recording.format_duration(360000), "100h+")


class SelectionGeometryTests(unittest.TestCase):
    def test_drag_is_normalized_and_small_drag_is_ignored(self) -> None:
        self.assertEqual(selector.normalize_drag((90, 70), (10, 20)), (10, 20, 80, 50))
        self.assertIsNone(selector.normalize_drag((1, 1), (2, 2)))

    def test_drag_coordinates_map_to_sway_logical_output_geometry(self) -> None:
        output = {
            "name": "DP-2",
            "rect": {"x": 1920, "y": -100, "width": 2560, "height": 1440},
        }
        result = selector.geometry_for_drag(output, (10, 20, 100, 50), (1280, 720))
        self.assertEqual(result, {"output": "DP-2", "x": 1940, "y": -60, "width": 200, "height": 100})

    def test_enter_without_selection_returns_main_display(self) -> None:
        output = {
            "name": "DP-1",
            "rect": {"x": 0, "y": 0, "width": 1920, "height": 1080},
        }
        self.assertEqual(
            selector.entire_output(output),
            {"output": "DP-1", "x": 0, "y": 0, "width": 1920, "height": 1080},
        )



class MainDisplayRestrictionTests(unittest.TestCase):
    outputs = [
        {
            "name": "DP-1", "make": "PanelCo", "model": "Side", "serial": "SIDE-01",
            "rect": {"x": 0, "y": 0, "width": 1920, "height": 1080},
        },
        {
            "name": "DP-2", "make": "PanelCo", "model": "Primary", "serial": "MAIN-02",
            "rect": {"x": 1920, "y": 0, "width": 2560, "height": 1440},
        },
    ]

    def set_main(self, root: Path, main: dict[str, object]) -> None:
        directory = root / "workstation"
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "displays.json").write_text(
            json.dumps({"version": 1, "main": main, "outputs": []}),
            encoding="utf-8",
        )

    def test_edid_identity_selects_configured_main_not_first_connector(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.set_main(root, {
                "kind": "edid",
                "identity": {"make": "PanelCo", "model": "Primary", "serial": "MAIN-02"},
            })
            with patch.dict(os.environ, {"XDG_CONFIG_HOME": str(root)}):
                self.assertEqual(recording.choose_main_output(self.outputs)["name"], "DP-2")
                self.assertEqual(selector.choose_main_output(self.outputs)["name"], "DP-2")

    def test_explicit_connector_fallback_selects_only_that_connector(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.set_main(root, {"kind": "connector", "connector": "DP-2"})
            with patch.dict(os.environ, {"XDG_CONFIG_HOME": str(root)}):
                self.assertEqual(recording.choose_main_output(self.outputs)["name"], "DP-2")
                self.assertEqual(selector.choose_main_output(self.outputs)["name"], "DP-2")

    def test_missing_main_display_configuration_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with patch.dict(os.environ, {"XDG_CONFIG_HOME": temporary}):
                with self.assertRaisesRegex(RuntimeError, "workstation-display select-main"):
                    recording.choose_main_output(self.outputs)
                with self.assertRaisesRegex(RuntimeError, "workstation-display select-main"):
                    selector.choose_main_output(self.outputs)

    def test_disconnected_or_ambiguous_edid_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.set_main(root, {
                "kind": "edid",
                "identity": {"make": "PanelCo", "model": "Primary", "serial": "MAIN-02"},
            })
            duplicate = self.outputs + [dict(self.outputs[1])]
            with patch.dict(os.environ, {"XDG_CONFIG_HOME": str(root)}):
                with self.assertRaisesRegex(RuntimeError, "not connected or is ambiguous"):
                    recording.choose_main_output(self.outputs[:1])
                with self.assertRaisesRegex(RuntimeError, "not connected or is ambiguous"):
                    selector.choose_main_output(self.outputs[:1])
                with self.assertRaisesRegex(RuntimeError, "not connected or is ambiguous"):
                    recording.choose_main_output(duplicate)
                with self.assertRaisesRegex(RuntimeError, "not connected or is ambiguous"):
                    selector.choose_main_output(duplicate)

    def test_region_capture_rejects_secondary_display(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.set_main(root, {
                "kind": "edid",
                "identity": {"make": "PanelCo", "model": "Primary", "serial": "MAIN-02"},
            })
            with patch.dict(os.environ, {"XDG_CONFIG_HOME": str(root)}):
                self.assertEqual(
                    recording.validate_main_output((2000, 100, 800, 600), self.outputs),
                    "DP-2",
                )
                with self.assertRaisesRegex(ValueError, "restricted to the configured main display"):
                    recording.validate_main_output((100, 100, 800, 600), self.outputs)
                with self.assertRaisesRegex(ValueError, "exactly one connected output"):
                    recording.validate_main_output((1800, 100, 400, 600), self.outputs)


if __name__ == "__main__":
    unittest.main()
