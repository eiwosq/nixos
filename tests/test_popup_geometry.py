"""Tests for the pure Waybar-to-popup geometry calculation."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "popup_geometry", ROOT / "scripts" / "waybar" / "popup_geometry.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load popup_geometry.py")
popup_geometry = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = popup_geometry
SPEC.loader.exec_module(popup_geometry)

Rect = popup_geometry.Rect
AnchorContext = popup_geometry.AnchorContext
calculate_placement = popup_geometry.calculate_placement
context_from_env = popup_geometry.context_from_env
rebase_context_to_output = popup_geometry.rebase_context_to_output


class ContextParsingTests(unittest.TestCase):
    def test_reads_output_and_module_geometry(self):
        context = context_from_env({
            "WAYBAR_OUTPUT_NAME": "DP-1",
            "WAYBAR_MODULE_NAME": "custom/timer",
            "WAYBAR_OUTPUT_X": "-1920",
            "WAYBAR_OUTPUT_Y": "0",
            "WAYBAR_OUTPUT_WIDTH": "1920",
            "WAYBAR_OUTPUT_HEIGHT": "1080",
            "WAYBAR_MODULE_X": "-1840",
            "WAYBAR_MODULE_Y": "1048",
            "WAYBAR_MODULE_WIDTH": "64",
            "WAYBAR_MODULE_HEIGHT": "25",
        })
        self.assertEqual(context.output_name, "DP-1")
        self.assertEqual(context.module_name, "custom/timer")
        self.assertEqual(context.output, Rect(-1920, 0, 1920, 1080))
        self.assertEqual(context.module, Rect(-1840, 1048, 64, 25))

    def test_missing_and_malformed_fields_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "WAYBAR_OUTPUT_NAME"):
            context_from_env({})
        env = {
            "WAYBAR_OUTPUT_NAME": "DP-1",
            "WAYBAR_MODULE_NAME": "clock",
            "WAYBAR_OUTPUT_X": "0",
            "WAYBAR_OUTPUT_Y": "0",
            "WAYBAR_OUTPUT_WIDTH": "1920",
            "WAYBAR_OUTPUT_HEIGHT": "1080",
            "WAYBAR_MODULE_X": "not-an-int",
            "WAYBAR_MODULE_Y": "20",
            "WAYBAR_MODULE_WIDTH": "40",
            "WAYBAR_MODULE_HEIGHT": "25",
        }
        with self.assertRaisesRegex(ValueError, "WAYBAR_MODULE_X"):
            context_from_env(env)

    def test_module_must_intersect_its_reported_output(self):
        env = {
            "WAYBAR_OUTPUT_NAME": "DP-1",
            "WAYBAR_MODULE_NAME": "clock",
            "WAYBAR_OUTPUT_X": "0",
            "WAYBAR_OUTPUT_Y": "0",
            "WAYBAR_OUTPUT_WIDTH": "1920",
            "WAYBAR_OUTPUT_HEIGHT": "1080",
            "WAYBAR_MODULE_X": "1920",
            "WAYBAR_MODULE_Y": "20",
            "WAYBAR_MODULE_WIDTH": "40",
            "WAYBAR_MODULE_HEIGHT": "25",
        }
        with self.assertRaisesRegex(ValueError, "does not intersect"):
            context_from_env(env)


class PlacementTests(unittest.TestCase):
    def test_places_popup_above_and_centers_caret_on_module(self):
        context = AnchorContext(
            "HDMI-A-1", Rect(0, 0, 1920, 1080), Rect(700, 700, 80, 25), "timer"
        )
        result = calculate_placement(context, 360, 200)
        self.assertEqual(
            (result.x, result.y, result.width, result.height),
            (560, 494, 360, 200),
        )
        self.assertEqual(result.side, "above")
        self.assertEqual(result.caret_x, 180)

    def test_uses_output_local_coordinates_on_negative_origin_monitor(self):
        context = AnchorContext(
            "DP-1", Rect(-1920, 0, 1920, 1080), Rect(-1900, 100, 70, 25), "network"
        )
        result = calculate_placement(context, 400, 180)
        self.assertEqual(result.side, "below")
        self.assertGreaterEqual(result.x, 8)
        self.assertEqual(result.caret_x, 47)

    def test_falls_below_when_there_is_not_enough_space_above(self):
        context = AnchorContext(
            "DP-1", Rect(0, 0, 1280, 720), Rect(610, 10, 60, 25), "workspaces"
        )
        result = calculate_placement(context, 300, 180)
        self.assertEqual(result.side, "below")
        self.assertEqual(result.y, 41)

    def test_shrinks_popup_to_the_roomier_side_if_neither_side_fits(self):
        context = AnchorContext(
            "DP-1", Rect(0, 0, 800, 300), Rect(370, 140, 60, 20), "clock"
        )
        result = calculate_placement(context, 400, 250)
        self.assertEqual(result.side, "above")
        self.assertEqual(result.y, 8)
        self.assertEqual(result.height, 126)

    def test_clamps_width_and_keeps_caret_inside_window(self):
        context = AnchorContext(
            "DP-1", Rect(0, 0, 320, 240), Rect(285, 100, 35, 25), "network"
        )
        result = calculate_placement(context, 600, 120)
        self.assertEqual(result.width, 304)
        self.assertEqual(result.x, 8)
        self.assertGreaterEqual(result.caret_x, 8)
        self.assertLessEqual(result.caret_x, result.width - 8)

    def test_rejects_invalid_popup_dimensions_and_no_vertical_room(self):
        context = AnchorContext(
            "DP-1", Rect(0, 0, 800, 300), Rect(0, 0, 800, 300), "full"
        )
        with self.assertRaisesRegex(ValueError, "no vertical space"):
            calculate_placement(context, 200, 100)
        with self.assertRaisesRegex(ValueError, "dimensions must be positive"):
            calculate_placement(context, 0, 100)

    def test_rejects_too_small_output(self):
        context = AnchorContext(
            "DP-1", Rect(0, 0, 10, 10), Rect(1, 1, 3, 3), "tiny"
        )
        with self.assertRaisesRegex(ValueError, "too small"):
            calculate_placement(context, 200, 100)


class UsableAreaPlacementTests(unittest.TestCase):
    def test_clamps_popup_to_workspace_area_excluding_bottom_panel(self):
        context = AnchorContext(
            "DP-1",
            Rect(0, 0, 1920, 1080),
            Rect(900, 1055, 60, 25),
            "clock",
        )
        usable = Rect(0, 0, 1920, 1055)

        result = calculate_placement(
            context,
            380,
            210,
            usable_area=usable,
        )

        self.assertEqual(result.side, "above")
        self.assertEqual(result.x, 740)
        self.assertEqual(result.y, 837)
        self.assertEqual(result.height, 210)
        self.assertLessEqual(result.y + result.height, usable.height - 8)

    def test_clamps_horizontal_position_to_nonzero_work_area_origin(self):
        context = AnchorContext(
            "DP-1",
            Rect(-1920, 0, 1920, 1080),
            Rect(-1915, 500, 60, 25),
            "network",
        )
        usable = Rect(-1900, 24, 1880, 1040)

        result = calculate_placement(
            context,
            500,
            180,
            usable_area=usable,
        )

        self.assertEqual(result.x, 28)
        self.assertGreaterEqual(result.x, usable.x - context.output.x + 8)
        self.assertGreaterEqual(result.caret_x, 8)

    def test_uses_below_area_when_top_panel_reduces_space_above(self):
        context = AnchorContext(
            "DP-1",
            Rect(0, 0, 1280, 720),
            Rect(600, 120, 80, 25),
            "clock",
        )
        usable = Rect(0, 40, 1280, 680)

        result = calculate_placement(
            context,
            300,
            180,
            usable_area=usable,
        )

        self.assertEqual(result.side, "below")
        self.assertGreaterEqual(result.y, usable.y + 8)

    def test_constrains_to_roomier_side_inside_usable_area(self):
        context = AnchorContext(
            "DP-1",
            Rect(0, 0, 800, 300),
            Rect(370, 140, 60, 20),
            "clock",
        )
        usable = Rect(0, 30, 800, 240)

        result = calculate_placement(
            context,
            400,
            250,
            usable_area=usable,
        )

        self.assertEqual(result.side, "above")
        self.assertEqual(result.height, 96)
        self.assertEqual(result.y, 38)

    def test_rejects_work_area_outside_output(self):
        context = AnchorContext(
            "DP-1",
            Rect(0, 0, 800, 600),
            Rect(300, 500, 50, 25),
            "clock",
        )
        with self.assertRaisesRegex(ValueError, "does not intersect"):
            calculate_placement(
                context,
                300,
                180,
                usable_area=Rect(900, 0, 100, 100),
            )

    def test_rebases_module_position_when_output_moves_and_resizes(self):
        context = AnchorContext(
            "DP-1",
            Rect(-1920, 0, 1920, 1080),
            Rect(-500, 1055, 60, 25),
            "clock",
        )

        rebased = rebase_context_to_output(
            context,
            Rect(0, -100, 2560, 1440),
        )

        self.assertEqual(rebased.output, Rect(0, -100, 2560, 1440))
        self.assertEqual(rebased.module, Rect(1903, 1315, 60, 25))
        self.assertEqual(rebased.module_name, "clock")



if __name__ == "__main__":
    unittest.main()
