"""Tests for bounded StatusNotifier DBusMenu payload parsing."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "waybar"))

from tray_menu import (  # noqa: E402
    is_menu_update_signal,
    parse_menu_layout,
    parse_menu_node,
)


class TrayMenuParsingTests(unittest.TestCase):
    def test_nested_layout_preserves_supported_properties(self):
        reply = (
            7,
            (
                0,
                {"visible": True},
                [
                    (1, {"label": "Open", "enabled": True}, []),
                    (
                        2,
                        {"label": "Options", "children-display": "submenu"},
                        [(3, {"label": "Checked", "toggle-type": "checkmark", "toggle-state": 1}, [])],
                    ),
                ],
            ),
        )
        revision, root = parse_menu_layout(reply)
        self.assertEqual(revision, 7)
        self.assertEqual([node.ident for node in root.children], [1, 2])
        self.assertEqual(root.children[0].properties["label"], "Open")
        self.assertEqual(root.children[1].children[0].properties["toggle-state"], 1)

    def test_unsupported_properties_are_not_forwarded_to_widgets(self):
        node = parse_menu_node(
            (5, {"label": "Safe", "icon-data": b"large", "unknown": "value"}, [])
        )
        self.assertEqual(node.properties, {"label": "Safe"})

    def test_rejects_invalid_root_response(self):
        for reply in ((), (1,), (True, (0, {}, [])), ("1", (0, {}, []))):
            with self.subTest(reply=reply):
                with self.assertRaises(ValueError):
                    parse_menu_layout(reply)

    def test_rejects_invalid_node_fields(self):
        invalid = [
            (True, {}, []),
            ("1", {}, []),
            (1, [], []),
            (1, {}, {}),
            (1, {}, [] , "extra"),
        ]
        for value in invalid:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    parse_menu_node(value)

    def test_rejects_tree_exceeding_item_budget(self):
        children = [(index, {"label": str(index)}, []) for index in range(1000)]
        with self.assertRaises(ValueError):
            parse_menu_node((0, {}, children))

    def test_rejects_tree_exceeding_depth_limit(self):
        node = (1, {}, [])
        for index in range(14):
            node = (index, {}, [node])
        with self.assertRaises(ValueError):
            parse_menu_node(node)

    def test_dynamic_layout_and_property_signals_are_recognized(self):
        self.assertTrue(is_menu_update_signal("LayoutUpdated"))
        self.assertTrue(is_menu_update_signal("ItemsPropertiesUpdated"))
        self.assertFalse(is_menu_update_signal("AboutToShow"))
        self.assertFalse(is_menu_update_signal(""))
        self.assertFalse(is_menu_update_signal(None))


if __name__ == "__main__":
    unittest.main()
