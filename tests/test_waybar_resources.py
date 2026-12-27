"""Hardware-independent regression tests for Waybar resource indicators."""

from __future__ import annotations

import sys
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "waybar"))

import status as waybar_status


class ResourceIndicatorTests(unittest.TestCase):
    def test_cpu_thresholds_start_warning_at_70_and_critical_at_90(self):
        self.assertEqual(waybar_status.resource_payload("󰻠", 69, 70, "CPU")["class"], "normal")
        self.assertEqual(waybar_status.resource_payload("󰻠", 70, 70, "CPU")["class"], "warning")
        self.assertEqual(waybar_status.resource_payload("󰻠", 89, 70, "CPU")["class"], "warning")
        self.assertEqual(waybar_status.resource_payload("󰻠", 90, 70, "CPU")["class"], "critical")

    def test_memory_warning_starts_at_75_percent(self):
        self.assertEqual(waybar_status.resource_payload("󰍛", 74, 75, "RAM")["class"], "normal")
        self.assertEqual(waybar_status.resource_payload("󰍛", 75, 75, "RAM")["class"], "warning")
        self.assertEqual(waybar_status.resource_payload("󰍛", 89, 75, "RAM")["class"], "warning")
        self.assertEqual(waybar_status.resource_payload("󰍛", 90, 75, "RAM")["class"], "critical")

    def test_resource_labels_have_a_fixed_five_character_suffix(self):
        for value in (0, 7, 65, 100):
            for icon in ("󰻠", "󰍛", "󰢮"):
                payload = waybar_status.resource_payload(icon, value, 70, "resource")
                self.assertEqual(len(payload["text"][len(icon) + 1:]), 5)

    def test_unavailable_resource_keeps_a_fixed_width_placeholder(self):
        payload = waybar_status.resource_payload("󰻠", None, 70, "CPU")
        self.assertEqual(payload["class"], "unavailable")
        self.assertEqual(len(payload["text"][len("󰻠") + 1:]), 5)

    def test_memory_parser_uses_available_memory(self):
        total, available = waybar_status.parse_memory_stats(
            "MemTotal: 16000000 kB\nMemFree: 2000000 kB\nMemAvailable: 6000000 kB\n"
        )
        self.assertEqual(total, 16000000)
        self.assertEqual(available, 6000000)

    def test_memory_parser_rejects_missing_totals(self):
        with self.assertRaises(ValueError):
            waybar_status.parse_memory_stats("MemFree: 1000 kB\n")

    def test_cpu_percentage_uses_idle_and_total_counter_deltas(self):
        with patch.object(
            waybar_status, "read_cpu_counters",
            side_effect=[(1000, 600), (1200, 680)],
        ), patch.object(waybar_status.time, "sleep"):
            self.assertAlmostEqual(waybar_status.cpu_percentage(), 60.0)

    def test_docker_payload_is_icon_only_for_all_states(self):
        unavailable = waybar_status.docker_payload(1, "")
        idle = waybar_status.docker_payload(0, "")
        active = waybar_status.docker_payload(0, "abc123\nxyz789\n")
        for payload in (unavailable, idle, active):
            self.assertEqual(payload["text"], "󰡨")
        self.assertEqual(unavailable["class"], "unavailable")
        self.assertEqual(idle["class"], "normal")
        self.assertEqual(active["class"], "active")
        self.assertIn("2 running", active["tooltip"])

    def test_default_route_uses_the_lowest_metric_up_route(self):
        route_table = (
            "Iface Destination Gateway Flags RefCnt Use Metric Mask MTU Window IRTT\n"
            "wlan0 00000000 0101A8C0 0003 0 0 100 00000000 0 0 0\n"
            "down0 00000000 0101A8C0 0000 0 0 1 00000000 0 0 0\n"
            "eth0 00000000 0101A8C0 0003 0 0 20 00000000 0 0 0\n"
            "eth0 0001A8C0 00000000 0001 0 0 5 00FFFFFF 0 0 0\n"
        )
        self.assertEqual(waybar_status.parse_default_route(route_table), "eth0")

    def test_ipv6_default_route_is_recognized_and_down_routes_are_ignored(self):
        down = " ".join([
            "0" * 32, "00", "0" * 32, "00", "0" * 32,
            "00000000", "00000000", "00000000", "00000000", "down0",
        ])
        up = " ".join([
            "0" * 32, "00", "0" * 32, "00", "0" * 32,
            "0000000a", "00000000", "00000000", "00000001", "wlan0",
        ])
        self.assertEqual(waybar_status.parse_ipv6_default_route(down + "\n" + up), "wlan0")

    def test_network_rate_uses_decimal_megabytes_without_units_in_bar(self):
        payload = waybar_status.network_rate_payload("enp2s0", 1500000, 250000)
        self.assertEqual(payload["text"], "↓ 1.50 ↑ 0.25")
        self.assertNotIn("MB/s", payload["text"])
        self.assertIn("MB/s", payload["tooltip"])
        self.assertIn("enp2s0", payload["tooltip"])

    def test_network_rate_sample_calculates_bytes_per_second(self):
        with patch.object(waybar_status, "default_route_interface", return_value="enp2s0"), \
             patch.object(
                 waybar_status, "read_network_counters",
                 side_effect=[(1000, 2000), (1501000, 1002000)],
             ), patch.object(waybar_status.time, "monotonic", side_effect=[10.0, 10.5]), \
             patch.object(waybar_status.time, "sleep"):
            sample = waybar_status.network_rate_sample()
        self.assertEqual(sample, ("enp2s0", 3000000.0, 2000000.0))


if __name__ == "__main__":
    unittest.main()
