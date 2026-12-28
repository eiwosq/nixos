"""Tests for the StatusNotifierItem service and identity helpers."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "waybar"))

from tray_sni import (  # noqa: E402
    TrayItem,
    is_sni_update_signal,
    split_service,
)


class TraySniIdentityTests(unittest.TestCase):
    def test_split_combined_service_name_and_object_path(self):
        self.assertEqual(
            split_service(":1.42/StatusNotifierItem"),
            (":1.42", "/StatusNotifierItem"),
        )
        self.assertEqual(
            split_service("org.example.Tray/Icon"),
            ("org.example.Tray", "/Icon"),
        )

    def test_split_service_uses_standard_item_path_when_omitted(self):
        self.assertEqual(
            split_service("org.example.Tray"),
            ("org.example.Tray", "/StatusNotifierItem"),
        )

    def test_rejects_invalid_or_oversized_service_names(self):
        for value in ("", "foo", "org.example//bad", "org.example/relative", "x" * 1025):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    split_service(value)

    def test_item_identity_prefers_sni_id_then_title_then_bus_name(self):
        item = TrayItem("service", ":1.2", "/StatusNotifierItem")
        self.assertEqual(item.key, ":1.2")
        item.properties["Title"] = "Chat"
        self.assertEqual(item.key, "Chat")
        item.properties["Id"] = "org.example.Chat"
        self.assertEqual(item.key, "org.example.Chat")

    def test_tooltip_uses_title_and_description_not_icon_payload(self):
        item = TrayItem("service", ":1.2", "/StatusNotifierItem")
        item.properties["ToolTip"] = ("", b"image", "Chat", "Unread messages")
        self.assertEqual(item.tooltip, "Chat\nUnread messages")

    def test_standard_sni_property_signals_are_recognized(self):
        for signal in (
            "NewIcon",
            "NewAttentionIcon",
            "NewOverlayIcon",
            "NewToolTip",
            "NewTitle",
            "NewStatus",
            "NewIconThemePath",
        ):
            with self.subTest(signal=signal):
                self.assertTrue(is_sni_update_signal(signal))
        self.assertFalse(is_sni_update_signal("UnknownSignal"))
        self.assertFalse(is_sni_update_signal(None))


if __name__ == "__main__":
    unittest.main()
