from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace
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

    def test_parse_geometry_accepts_negative_monitor_coordinates(self) -> None:
        self.assertEqual(
            recording.parse_geometry("-1920,0 960x540"),
            (-1920, 0, 960, 540),
        )

    def test_region_must_be_contained_by_exactly_one_output(self) -> None:
        displays = [
            {"name": "DP-1", "rect": {"x": 0, "y": 0, "width": 1920, "height": 1080}},
            {"name": "DP-2", "rect": {"x": 1920, "y": 0, "width": 2560, "height": 1440}},
        ]
        self.assertEqual(recording.validate_single_output((100, 100, 800, 600), displays), "DP-1")
        self.assertEqual(recording.validate_single_output((2000, 100, 800, 600), displays), "DP-2")
        with self.assertRaises(ValueError):
            recording.validate_single_output((1800, 100, 400, 600), displays)

    def test_region_validation_accepts_negative_monitor_origin(self) -> None:
        displays = [
            {
                "name": "HDMI-A-1",
                "rect": {"x": -1920, "y": 0, "width": 1920, "height": 1080},
            },
        ]
        self.assertEqual(
            recording.validate_single_output((-1700, 100, 800, 600), displays),
            "HDMI-A-1",
        )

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


    def test_drag_coordinates_map_to_secondary_display_with_negative_origin(self) -> None:
        output = {
            "name": "HDMI-A-1",
            "rect": {"x": -1920, "y": 0, "width": 1920, "height": 1080},
        }
        result = selector.geometry_for_drag(output, (100, 50, 400, 200), (960, 540))
        self.assertEqual(
            result,
            {"output": "HDMI-A-1", "x": -1720, "y": 100, "width": 800, "height": 400},
        )

    def test_drag_endpoint_is_clamped_to_the_current_output(self) -> None:
        self.assertEqual(selector.clamp_point((-10, 600), (960, 540)), (0.0, 540.0))
        self.assertEqual(selector.clamp_point((1000, 10), (960, 540)), (960.0, 10))

    def test_selector_accepts_drag_and_keyboard_focus_on_secondary_display(self) -> None:
        class Area:
            def get_width(self):
                return 960

            def get_height(self):
                return 540

        secondary = {
            "name": "HDMI-A-1",
            "rect": {"x": -1920, "y": 0, "width": 1920, "height": 1080},
        }
        main = {
            "name": "DP-1",
            "rect": {"x": 0, "y": 0, "width": 1920, "height": 1080},
        }
        secondary_window, main_window = object(), object()
        keyboard_modes = []
        instance = selector.Selector.__new__(selector.Selector)
        instance.outputs = {"HDMI-A-1": secondary, "DP-1": main}
        instance.main = main
        instance.windows = {"HDMI-A-1": secondary_window, "DP-1": main_window}
        instance.areas = {"HDMI-A-1": Area()}
        instance.LayerShell = SimpleNamespace(
            KeyboardMode=SimpleNamespace(EXCLUSIVE="exclusive", NONE="none"),
            set_keyboard_mode=lambda window, mode: keyboard_modes.append((window, mode)),
        )
        instance.dragging = None
        instance.selected = None
        instance.redraw = lambda: None

        instance.drag_begin(None, 100, 50, "HDMI-A-1")
        instance.drag_update(None, 400, 200, "HDMI-A-1")
        instance.drag_end(None, 400, 200, "HDMI-A-1")

        self.assertEqual(
            instance.selected,
            {
                "output": "HDMI-A-1",
                "x": -1720,
                "y": 100,
                "width": 800,
                "height": 400,
                "local": (100, 50, 400, 200),
            },
        )
        self.assertIn((secondary_window, "exclusive"), keyboard_modes)
        self.assertIn((main_window, "none"), keyboard_modes)

        instance.Gdk = SimpleNamespace(KEY_Return=13, KEY_KP_Enter=14, KEY_Escape=15)
        instance.result = None
        instance.app = SimpleNamespace(quit=lambda: None)
        self.assertTrue(selector.Selector.key_pressed(instance, None, 13, 0, None, "HDMI-A-1"))
        self.assertEqual(instance.result["mode"], "region")

    def test_enter_without_selection_still_chooses_main_display(self) -> None:
        main = {
            "name": "DP-1",
            "rect": {"x": 0, "y": 0, "width": 1920, "height": 1080},
        }
        instance = selector.Selector.__new__(selector.Selector)
        instance.Gdk = SimpleNamespace(KEY_Return=13, KEY_KP_Enter=14, KEY_Escape=15)
        instance.selected = None
        instance.main = main
        instance.result = None
        instance.app = SimpleNamespace(quit=lambda: None)

        self.assertTrue(selector.Selector.key_pressed(instance, None, 13, 0, None, "HDMI-A-1"))
        self.assertEqual(instance.result, {**selector.entire_output(main), "mode": "screen"})

    def test_dimensions_label_is_part_of_selection_not_recording_outline(self) -> None:
        source = (ROOT / "scripts/wayland/selection_overlay.py").read_text(encoding="utf-8")
        selection_source = source.split("class Selector:", 1)[1].split("class Outline:", 1)[0]
        outline_source = source.split("class Outline:", 1)[1]
        self.assertIn("dimensions = geometry_for_drag(", selection_source)
        self.assertIn(" × ", selection_source)
        self.assertNotIn(" × ", outline_source)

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

    def test_select_region_accepts_a_secondary_output(self) -> None:
        rectangle = {"x": -1700, "y": 100, "width": 800, "height": 600}
        selected = SimpleNamespace(
            returncode=0,
            stdout=json.dumps({**rectangle, "output": "HDMI-A-1", "mode": "region"}),
            stderr="",
        )
        outputs = [{
            "name": "HDMI-A-1",
            "rect": {"x": -1920, "y": 0, "width": 1920, "height": 1080},
        }]
        with (
            patch.object(recording, "run", return_value=selected),
            patch.object(recording, "outputs", return_value=outputs),
        ):
            self.assertEqual(
                recording.select_region(),
                ((-1700, 100, 800, 600), "HDMI-A-1", "region"),
            )

    def test_start_passes_full_screen_mode_when_selector_uses_main_fallback(self) -> None:
        settings = recording.default_settings()
        with (
            patch.dict(os.environ, {
                "WAYLAND_DISPLAY": "wayland-1",
                "SWAYSOCK": "/run/user/1000/sway-ipc.sock",
                "XDG_RUNTIME_DIR": "/run/user/1000",
            }),
            patch.object(recording, "is_active", return_value=False),
            patch.object(recording, "load_settings", return_value=settings),
            patch.object(recording, "ensure_output_directory"),
            patch.object(recording, "audio_capture_sources", return_value=[]),
            patch.object(
                recording, "select_region",
                return_value=((1920, 0, 2560, 1440), "DP-2", "screen"),
            ),
            patch.object(recording, "run") as run,
        ):
            recording.start("region")

        command = run.call_args.args
        worker_index = command.index("worker")
        self.assertEqual(command[worker_index + 1:worker_index + 4], ("screen", "", "DP-2"))

    def test_select_region_preserves_main_screen_fallback_mode(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.set_main(root, {
                "kind": "edid",
                "identity": {"make": "PanelCo", "model": "Primary", "serial": "MAIN-02"},
            })
            selected = SimpleNamespace(
                returncode=0,
                stdout=json.dumps({
                    "x": 1920, "y": 0, "width": 2560, "height": 1440,
                    "output": "DP-2", "mode": "screen",
                }),
                stderr="",
            )
            with (
                patch.dict(os.environ, {"XDG_CONFIG_HOME": str(root)}),
                patch.object(recording, "run", return_value=selected),
                patch.object(recording, "outputs", return_value=self.outputs),
            ):
                self.assertEqual(
                    recording.select_region(),
                    ((1920, 0, 2560, 1440), "DP-2", "screen"),
                )

    def test_region_capture_allows_secondary_but_requires_one_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.set_main(root, {
                "kind": "edid",
                "identity": {"make": "PanelCo", "model": "Primary", "serial": "MAIN-02"},
            })
            with patch.dict(os.environ, {"XDG_CONFIG_HOME": str(root)}):
                # Full-display capture still resolves to the configured main monitor.
                self.assertEqual(recording.choose_main_output(self.outputs)["name"], "DP-2")

                # Region capture may use either monitor, but cannot cross their boundary.
                self.assertEqual(
                    recording.validate_single_output((100, 100, 800, 600), self.outputs),
                    "DP-1",
                )
                self.assertEqual(
                    recording.validate_single_output((2000, 100, 800, 600), self.outputs),
                    "DP-2",
                )
                with self.assertRaisesRegex(ValueError, "exactly one connected output"):
                    recording.validate_single_output((1800, 100, 400, 600), self.outputs)

                # Cloned/overlapping outputs are ambiguous and must fail closed.
                duplicate = self.outputs + [dict(self.outputs[0])]
                with self.assertRaisesRegex(ValueError, "exactly one connected output"):
                    recording.validate_single_output((100, 100, 800, 600), duplicate)


if __name__ == "__main__":
    unittest.main()
