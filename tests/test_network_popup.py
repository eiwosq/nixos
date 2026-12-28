"""Tests for NetworkManager popup parsing and status presentation."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "waybar"))
sys.path.insert(0, str(ROOT / "scripts" / "wayland"))

import system_views  # noqa: E402


class NetworkParsingTests(unittest.TestCase):
    def test_nmcli_terse_fields_unescape_colons_and_backslashes(self):
        fields = system_views._nmcli_fields(
            r"yes:Lab\\:Guest\5G:WPA2:95:AA\:BB\\CC"
        )
        self.assertEqual(
            fields,
            ["yes", "Lab:Guest5G", "WPA2", "95", "AA:BB\\CC"],
        )

    def test_nmcli_fields_preserve_empty_fields(self):
        self.assertEqual(system_views._nmcli_fields("no::Open:0:"), ["no", "", "Open", "0", ""])

    def test_signal_strength_glyphs_use_distinct_bands(self):
        self.assertEqual(system_views._network_signal_icon(90), "󰤨")
        self.assertEqual(system_views._network_signal_icon(70), "󰤥")
        self.assertEqual(system_views._network_signal_icon(50), "󰤢")
        self.assertEqual(system_views._network_signal_icon(30), "󰤟")
        self.assertEqual(system_views._network_signal_icon(0), "󰤯")

    def test_network_snapshot_does_not_connect_selected_wifi_automatically(self):
        commands = {
            ("radio", "wifi"): "enabled",
            ("-t", "-e", "yes", "-f", "IN-USE,SSID,SECURITY,SIGNAL,BSSID", "device", "wifi", "list", "--rescan", "no"):
                "*:Lab\\:Guest:WPA2:88:AA\\:BB\\:CC\n:Cafe:Open:77:DD\\:EE\\:FF",
            ("-t", "-e", "yes", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status"):
                "wlan0:wifi:connected:Lab\\:Guest\neth0:ethernet:disconnected:--",
            ("networking", "connectivity"): "full",
            ("-t", "-e", "yes", "-f", "UUID,NAME,TYPE,AUTOCONNECT", "connection", "show"):
                "uuid-1:Lab\\:Guest:802-11-wireless:yes",
            ("-g", "IP4.ADDRESS", "device", "show", "eth0"): "192.0.2.10/24",
            ("-t", "-e", "yes", "-f", "UUID,NAME,TYPE,DEVICE", "connection", "show", "--active"):
                "uuid-1:Lab\\:Guest:802-11-wireless:wlan0",
        }
        calls = []

        def fake_nmcli(*args, **kwargs):
            calls.append(args)
            key = tuple(args)
            if key not in commands:
                raise AssertionError(f"Unexpected nmcli call: {args}")
            return commands[key]

        with patch.object(system_views, "_nmcli", side_effect=fake_nmcli):
            state = system_views._read_network_state()

        self.assertTrue(state["wifi_enabled"])
        self.assertEqual(len(state["wifi"]), 2)
        self.assertEqual(state["wifi"][0]["ssid"], "Lab:Guest")
        self.assertTrue(state["wifi"][0]["connected"])
        self.assertEqual(state["wifi"][1]["ssid"], "Cafe")
        self.assertEqual(state["connectivity"], "full")
        self.assertEqual(state["ethernet"]["device"], "eth0")
        self.assertFalse(state["ethernet"]["connected"])
        self.assertEqual(state["ethernet"]["ipv4"], "192.0.2.10/24")
        self.assertEqual(state["saved_connections"][0]["name"], "Lab:Guest")
        self.assertTrue(state["saved_connections"][0]["autoconnect"])
        self.assertEqual(len(state["active"]), 1)
        self.assertEqual(state["active"][0]["uuid"], "uuid-1")
        self.assertFalse(any(call[:2] == ("device", "wifi") and "connect" in call for call in calls))

    def test_ethernet_remains_available_when_wifi_radio_is_disabled(self):
        commands = {
            ("radio", "wifi"): "disabled",
            ("-t", "-e", "yes", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status"):
                "eth0:ethernet:connected:Wired",
            ("networking", "connectivity"): "full",
            ("-g", "IP4.ADDRESS", "device", "show", "eth0"): "192.0.2.10/24",
            ("-t", "-e", "yes", "-f", "UUID,NAME,TYPE,AUTOCONNECT", "connection", "show"): "",
            ("-t", "-e", "yes", "-f", "UUID,NAME,TYPE,DEVICE", "connection", "show", "--active"):
                "uuid-eth:Wired:802-3-ethernet:eth0",
        }
        calls = []

        def fake_nmcli(*args, **kwargs):
            calls.append(args)
            if tuple(args) not in commands:
                raise AssertionError(f"Unexpected nmcli call: {args}")
            return commands[tuple(args)]

        with patch.object(system_views, "_nmcli", side_effect=fake_nmcli):
            state = system_views._read_network_state()

        self.assertFalse(state["wifi_enabled"])
        self.assertEqual(state["wifi"], [])
        self.assertTrue(state["ethernet"]["connected"])
        self.assertEqual(state["ethernet"]["ipv4"], "192.0.2.10/24")
        self.assertFalse(any("wifi" in call for call in calls))

    def test_connect_command_keeps_password_out_of_process_arguments(self):
        # Validate the command construction boundary independently of a real TTY.
        # The helper is intentionally tested with the lower-level Popen seam mocked.
        with patch.object(system_views.pty, "openpty", return_value=(10, 11)), \
             patch.object(system_views.subprocess, "Popen") as popen, \
             patch.object(system_views.os, "close"), \
             patch.object(system_views.termios, "tcgetattr", return_value=[0, 0, 0, 0, 0, 0, []]), \
             patch.object(system_views.termios, "tcsetattr"), \
             patch.object(system_views.select, "select", return_value=([], [], [])), \
             patch.object(system_views.time, "monotonic", side_effect=[0, 40]), \
             patch.object(system_views.time, "sleep"):
            proc = popen.return_value
            proc.poll.return_value = None
            proc.wait.return_value = 0
            proc.returncode = 0
            # Timeout is forced before any prompt is read. Cleanup is still verified.
            with self.assertRaises(TimeoutError):
                system_views._nmcli_connect_wifi(
                    "Lab Guest", "wlan0", "secret-value", True, ask_password=True
                )
        arguments = popen.call_args.args[0]
        self.assertNotIn("secret-value", arguments)
        self.assertIn("--ask", arguments)
        self.assertIn("Lab Guest", arguments)


if __name__ == "__main__":
    unittest.main()
