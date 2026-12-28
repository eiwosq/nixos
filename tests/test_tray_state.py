"""Regression tests for persisted tray visibility and ordering."""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "waybar"))

import tray_state  # noqa: E402


class TrayStateTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.state_root = Path(self.temporary.name) / "state"
        self.runtime_root = Path(self.temporary.name) / "runtime"
        self.environment = patch.dict(os.environ, {
            "XDG_STATE_HOME": str(self.state_root),
            "XDG_RUNTIME_DIR": str(self.runtime_root),
        })
        self.environment.start()

    def tearDown(self):
        self.environment.stop()
        self.temporary.cleanup()

    def test_empty_state_has_stable_v2_shape(self):
        self.assertEqual(
            tray_state.load_state(),
            {"version": 2, "hidden": [], "order": []},
        )

    def test_version_one_hidden_state_migrates_without_losing_items(self):
        path = tray_state.state_path()
        path.parent.mkdir(parents=True)
        path.write_text(
            json.dumps({"version": 1, "hidden": ["mail", "chat"]}),
            encoding="utf-8",
        )
        self.assertEqual(tray_state.load_hidden(), {"mail", "chat"})
        self.assertEqual(tray_state.load_order(), [])

    def test_visibility_and_order_are_saved_atomically_in_user_state(self):
        tray_state.set_visibility("org.example.Chat", False)
        tray_state.move_in_order("org.example.Chat")
        tray_state.set_visibility("org.example.Mail", False)
        tray_state.move_in_order("org.example.Mail", "org.example.Chat")

        state = tray_state.load_state()
        self.assertEqual(set(state["hidden"]), {"org.example.Chat", "org.example.Mail"})
        self.assertEqual(
            state["order"],
            ["org.example.Mail", "org.example.Chat"],
        )
        self.assertEqual(
            tray_state.state_path().stat().st_mode & 0o777,
            0o600,
        )
        self.assertEqual(
            tray_state.state_path().parent.stat().st_mode & 0o777,
            0o700,
        )

    def test_moving_previously_unordered_item_before_another_adds_both(self):
        tray_state.move_in_order("second", "first")
        self.assertEqual(tray_state.load_order(), ["second", "first"])

    def test_moving_item_to_end_removes_previous_duplicate(self):
        tray_state.move_in_order("a")
        tray_state.move_in_order("b")
        tray_state.move_in_order("a")
        self.assertEqual(tray_state.load_order(), ["b", "a"])

    def test_invalid_overflow_counts_are_rejected(self):
        for value in (-1, True, 1.5, "2"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    tray_state.save_overflow_count(value)

    def test_overflow_count_round_trips(self):
        tray_state.save_overflow_count(4)
        self.assertEqual(tray_state.load_overflow_count(), 4)

    def test_auto_hidden_items_are_scoped_to_the_requested_output(self):
        path = tray_state.auto_hidden_path()
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({
            "version": 1,
            "outputs": {
                "DP-1": ["mail", "chat"],
                "HDMI-A-1": ["music"],
            },
        }), encoding="utf-8")
        self.assertEqual(tray_state.load_auto_hidden("DP-1"), {"mail", "chat"})
        self.assertEqual(tray_state.load_auto_hidden("HDMI-A-1"), {"music"})

    def test_auto_hidden_without_output_returns_union(self):
        path = tray_state.auto_hidden_path()
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({
            "version": 1,
            "outputs": {"DP-1": ["mail"], "HDMI-A-1": ["music", "mail"]},
        }), encoding="utf-8")
        self.assertEqual(tray_state.load_auto_hidden(), {"mail", "music"})

    def test_auto_hidden_rejects_unknown_or_malformed_state(self):
        path = tray_state.auto_hidden_path()
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"version": 2, "outputs": {"DP-1": ["mail"]}}), encoding="utf-8")
        self.assertEqual(tray_state.load_auto_hidden("DP-1"), set())


if __name__ == "__main__":
    unittest.main()
