"""Tests for the BlueZ command backend and its declarative integration."""

from __future__ import annotations

import sys
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "waybar"))
import bluetooth_control as bluetooth  # noqa: E402


class BluetoothParsingTests(unittest.TestCase):
    def test_powered_state_is_parsed(self):
        self.assertTrue(bluetooth.parse_powered("Controller AA:BB:CC:DD:EE:FF (public)\n\tPowered: yes"))
        self.assertFalse(bluetooth.parse_powered("Controller AA:BB:CC:DD:EE:FF (public)\n\tPowered: no"))

    def test_missing_controller_is_distinguished(self):
        with self.assertRaises(bluetooth.NoControllerError):
            bluetooth.parse_powered("No default controller available")

    def test_missing_power_property_is_an_error(self):
        with self.assertRaises(bluetooth.BluetoothError):
            bluetooth.parse_powered("Controller AA:BB:CC:DD:EE:FF (public)")

    def test_only_paired_device_rows_are_parsed(self):
        devices = bluetooth.parse_paired_devices(
            "Device AA:BB:CC:DD:EE:01 Keyboard\n"
            "Device AA:BB:CC:DD:EE:02 Wireless Mouse\n"
            "Controller AA:BB:CC:DD:EE:FF (public)\n"
            "Device AA:BB:CC:DD:EE:01 Duplicate"
        )
        self.assertEqual(
            devices,
            [
                {"address": "AA:BB:CC:DD:EE:01", "name": "Keyboard"},
                {"address": "AA:BB:CC:DD:EE:02", "name": "Wireless Mouse"},
            ],
        )

    def test_connection_property_is_parsed(self):
        self.assertTrue(bluetooth.parse_device_info("Device AA:BB:CC:DD:EE:01\n\tConnected: yes")["connected"])
        self.assertFalse(bluetooth.parse_device_info("Device AA:BB:CC:DD:EE:01\n\tConnected: no")["connected"])

    def test_alias_is_preferred_to_generic_name(self):
        info = bluetooth.parse_device_info("Name: Generic\nAlias: My Keyboard\nConnected: yes")
        self.assertEqual(info["name"], "My Keyboard")

    def test_icon_and_battery_properties_are_read_when_available(self):
        info = bluetooth.parse_device_info(
            "Device AA:BB:CC:DD:EE:01\n"
            "Name: Generic\n"
            "Alias: My Keyboard\n"
            "Icon: input-keyboard\n"
            "Connected: yes\n"
            "Battery Percentage: 0x4b (75)"
        )
        self.assertEqual(info["icon"], "input-keyboard")
        self.assertEqual(info["battery_percent"], 75)

    def test_missing_battery_is_not_fabricated(self):
        info = bluetooth.parse_device_info("Device AA:BB:CC:DD:EE:01\nConnected: no")
        self.assertIsNone(info["battery_percent"])

    def test_mac_validation_normalizes_case(self):
        self.assertEqual(bluetooth.validate_address("aa:bb:cc:dd:ee:ff"), "AA:BB:CC:DD:EE:FF")
        with self.assertRaises(bluetooth.BluetoothError):
            bluetooth.validate_address("not-a-device")


class BluetoothStatusTests(unittest.TestCase):
    def test_unavailable_controller_uses_off_glyph_and_error_tooltip(self):
        result = bluetooth.status_payload(
            {"available": False, "powered": False, "devices": [], "error": "No controller"}
        )
        self.assertEqual(result["text"], bluetooth.ICON_OFF)
        self.assertEqual(result["tooltip"], "No controller")
        self.assertEqual(result["class"], "unavailable")

    def test_powered_idle_controller_uses_single_glyph(self):
        result = bluetooth.status_payload({"available": True, "powered": True, "devices": []})
        self.assertEqual(result["text"], bluetooth.ICON_ON)
        self.assertEqual(result["tooltip"], "0 connected\nNo connected devices")

    def test_connected_device_names_and_known_battery_appear_only_in_tooltip(self):
        result = bluetooth.status_payload(
            {
                "available": True,
                "powered": True,
                "devices": [
                    {"address": "AA:BB:CC:DD:EE:01", "name": "Keyboard", "connected": True, "battery_percent": 75},
                    {"address": "AA:BB:CC:DD:EE:02", "name": "Mouse", "connected": True, "battery_percent": None},
                    {"address": "AA:BB:CC:DD:EE:03", "name": "Headphones", "connected": False, "battery_percent": 100},
                ],
            }
        )
        self.assertEqual(result["text"], bluetooth.ICON_CONNECTED)
        self.assertEqual(result["tooltip"], "2 connected\nKeyboard (75%)\nMouse")
        self.assertNotIn("Keyboard", result["text"])
        self.assertNotIn("2", result["text"])


class BluetoothNixIntegrationTests(unittest.TestCase):
    def test_system_blueman_service_is_enabled_with_existing_bluez(self):
        services = (ROOT / "modules" / "services.nix").read_text(encoding="utf-8")
        self.assertIn("hardware.bluetooth.enable = true;", services)
        self.assertIn("services.blueman.enable = true;", services)

    def test_home_module_hides_duplicate_blueman_applet_autostart(self):
        module = (ROOT / "home" / "bluetooth.nix").read_text(encoding="utf-8")
        self.assertIn('xdg.configFile."autostart/blueman.desktop".text', module)
        self.assertIn("Hidden=true", module)
        self.assertIn("pkgs.bluez", module)

    def test_waybar_indicator_and_popup_are_in_the_network_group(self):
        waybar = (ROOT / "home" / "waybar.nix").read_text(encoding="utf-8")
        self.assertIn('"custom/network-rate"\n      "custom/bluetooth"\n      "pulseaudio"', waybar)
        self.assertIn('exec = "workstation-bluetooth status --waybar";', waybar)
        self.assertIn('"on-click" = "${bluetoothPopup}/bin/workstation-bluetooth-popup";', waybar)

    def test_bluetooth_and_tray_popups_share_one_runtime_lock(self):
        tray = (ROOT / "scripts" / "waybar" / "tray_overflow.py").read_text(encoding="utf-8")
        manager = (ROOT / "scripts" / "waybar" / "popup_manager.py").read_text(encoding="utf-8")
        waybar = (ROOT / "home" / "waybar.nix").read_text(encoding="utf-8")
        self.assertIn("workstation-waybar-popup.lock", tray)
        self.assertIn("workstation-waybar-popup.lock", manager)
        self.assertIn("def _acquire_popup_lock(", manager)
        self.assertIn("def _release_popup_lock(", manager)
        self.assertIn("signal.SIGWINCH", tray)
        self.assertIn("SIGWINCH workstation-waybar-tray.service", waybar)

    def test_popup_uses_approved_geometry_and_paired_device_scope(self):
        view = (ROOT / "scripts" / "waybar" / "bluetooth_view.py").read_text(encoding="utf-8")
        manager = (ROOT / "scripts" / "waybar" / "popup_manager.py").read_text(encoding="utf-8")
        shim = (ROOT / "scripts" / "waybar" / "bluetooth_popup.py").read_text(encoding="utf-8")
        self.assertIn("bluetooth.set_power(desired)", view)
        self.assertIn("bluetooth.set_connection(action, address)", view)
        self.assertIn("Open Bluetooth Manager", view)
        self.assertIn('"bluetooth": self._build_bluetooth_view', manager)
        self.assertNotIn("Gtk.Window", view)
        self.assertNotIn("flock", view)
        self.assertNotIn("calculate_placement", view)
        self.assertIn('main(["bluetooth"])', shim)
        self.assertNotIn("bluetoothctl pair", view.lower())
        self.assertNotIn("add device", view.lower())
        self.assertNotIn("discover", view.lower())

    def test_home_module_is_imported(self):
        workstation = (ROOT / "home" / "workstation.nix").read_text(encoding="utf-8")
        self.assertIn("./bluetooth.nix", workstation)


if __name__ == "__main__":
    unittest.main()
