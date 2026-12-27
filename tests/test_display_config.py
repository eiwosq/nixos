"""Tests for stable Sway display selection and generated output configuration."""

import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("display_config", ROOT / "scripts/waybar/display_config.py")
display = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(display)


class StableDisplayIdentityTests(unittest.TestCase):
    def test_complete_nonzero_edid_is_used(self):
        output = {"name": "DP-1", "make": "Dell Inc.", "model": "U2723QE", "serial": "0x00001234"}
        self.assertEqual(
            display.stable_identity(output),
            {"make": "Dell Inc.", "model": "U2723QE", "serial": "0x00001234"},
        )

    def test_unknown_identity_is_not_stable(self):
        output = {"name": "DP-1", "make": "Unknown", "model": "U2723QE", "serial": "0x00000000"}
        self.assertIsNone(display.stable_identity(output))

    def test_duplicate_edid_is_not_unique(self):
        outputs = [
            {"name": "DP-1", "active": True, "make": "Dell", "model": "U2723QE", "serial": "1234"},
            {"name": "HDMI-A-1", "active": True, "make": "Dell", "model": "U2723QE", "serial": "1234"},
        ]
        identity = display.stable_identity(outputs[0])
        self.assertEqual(sum(item.get("active") and display.identity_matches(item, identity) for item in outputs), 2)

    def test_connector_fallback_requires_opt_in(self):
        output = {"name": "DP-1", "make": "Unknown", "model": "Unknown", "serial": "0"}
        with self.assertRaises(ValueError):
            display.make_selector(output, False)
        self.assertEqual(display.make_selector(output, True)["kind"], "connector")


class OutputModeValidationTests(unittest.TestCase):
    def setUp(self):
        self.output = {
            "name": "DP-1",
            "modes": [
                {"width": 2560, "height": 1440, "refresh": 59951},
                {"width": 2560, "height": 1440, "refresh": 143998},
                {"width": 1920, "height": 1080, "refresh": 60000},
            ],
        }

    def test_requested_mode_matches_sway_reported_mode(self):
        self.assertEqual(display.validate_mode("2560x1440@144", self.output), "2560x1440@144Hz")
        self.assertEqual(display.validate_mode("1920x1080", self.output), "1920x1080")

    def test_unsupported_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            display.validate_mode("3840x2160@144", self.output)

    def test_invalid_scales_are_rejected(self):
        for value in (0, -1, float("inf"), float("nan"), 4.1):
            with self.subTest(value=value), self.assertRaises(ValueError):
                display.validate_scale(value)

    def test_negative_logical_position_is_valid(self):
        self.assertEqual(display.parse_position("-1920,120"), (-1920, 120))

    def test_output_config_uses_only_saved_values(self):
        rendered = display.render_output_config([{
            "selector": "Dell Inc. U2723QE 1234",
            "mode": "2560x1440@144Hz",
            "scale": 1.25,
            "position": {"x": 0, "y": 0},
        }])
        self.assertIn('output "Dell Inc. U2723QE 1234" mode 2560x1440@144Hz pos 0 0 scale 1.25', rendered)

    def test_duplicate_output_selectors_are_rejected(self):
        entry = {"selector": "DP-1", "position": {"x": 0, "y": 0}}
        with self.assertRaises(ValueError):
            display.render_output_config([entry, entry])


if __name__ == "__main__":
    unittest.main()
