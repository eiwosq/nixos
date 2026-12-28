"""Pure helper tests for the registered Bluetooth content view."""

from __future__ import annotations

import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "waybar"))

from bluetooth_view import device_glyph, friendly_error  # noqa: E402
import bluetooth_control as bluetooth  # noqa: E402


class BluetoothViewHelperTests(unittest.TestCase):
    def test_known_device_types_use_specific_glyphs(self):
        self.assertEqual(device_glyph("input-keyboard"), "󰌌")
        self.assertEqual(device_glyph("audio-headphones"), "󰋋")

    def test_unknown_device_type_uses_generic_glyph(self):
        self.assertEqual(device_glyph("custom-device"), "󰂯")

    def test_missing_controller_has_a_specific_error(self):
        error = bluetooth.NoControllerError("No default controller available")
        self.assertEqual(friendly_error("power", error), "Bluetooth controller not found")

    def test_refresh_error_is_user_facing(self):
        self.assertEqual(
            friendly_error("refresh", bluetooth.BluetoothError("backend failed")),
            "Could not read Bluetooth state",
        )

    def test_connection_errors_are_user_facing(self):
        error = bluetooth.BluetoothError("backend failed")
        self.assertEqual(friendly_error("connect", error), "Device is not responding")
        self.assertEqual(friendly_error("disconnect", error), "Could not disconnect device")


if __name__ == "__main__":
    unittest.main()
