"""Hardware-independent tests for the Sway input and window handlers."""

import importlib.util
from pathlib import Path
import signal
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load_module(name, relative_path):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


scroll = load_module("scroll_action", "scripts/sway/scroll_action.py")
rules = load_module("window_rules", "scripts/sway/window_rules.py")
switcher = load_module("window_switcher", "scripts/sway/window_switcher.py")


class ScrollActionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict("os.environ", {"XDG_RUNTIME_DIR": self.temp.name})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def test_worker_cli_uses_supported_positional_command(self):
        self.assertEqual(scroll.worker_command("super-a")[-2:], ["worker", "super-a"])

    def test_worker_cli_dispatches_direction(self):
        with patch.object(sys, "argv", ["scroll_action.py", "worker", "super-a"]):
            with patch.object(scroll, "worker", return_value=0) as worker:
                self.assertEqual(scroll.main(), 0)
        worker.assert_called_once_with("super-a", "up")

    def test_session_start_writes_newline(self):
        with patch.object(sys, "argv", ["scroll_action.py", "session-start"]):
            self.assertEqual(scroll.main(), 0)
        self.assertEqual(scroll.speed_path().read_text(), "slow\n")

    def test_stop_signals_matching_worker_and_waits_for_owner_cleanup(self):
        path = scroll.pid_path("super-a")
        path.write_text("12345")
        with patch.object(scroll, "worker_process_matches", return_value=True):
            with patch.object(scroll.os, "kill") as kill:
                scroll.stop("super-a")
        kill.assert_called_once_with(12345, signal.SIGTERM)
        self.assertTrue(path.exists())

    def test_stale_pid_is_not_signalled(self):
        path = scroll.pid_path("super-a")
        path.write_text("12345")
        with patch.object(scroll, "worker_process_matches", return_value=False):
            with patch.object(scroll.os, "kill") as kill:
                scroll.stop("super-a")
        kill.assert_not_called()
        self.assertFalse(path.exists())

    def test_worker_removes_only_its_own_pid(self):
        path = scroll.pid_path("super-a")
        path.write_text("12345")
        with patch.object(scroll.os, "getpid", return_value=12345):
            scroll.clear_worker_pid("super-a")
        self.assertFalse(path.exists())


class WindowRuleTests(unittest.TestCase):
    def test_wayland_identity_uses_app_id(self):
        window = {"type": "con", "id": 1, "app_id": "org.example.Editor"}
        self.assertEqual(rules.identity(window)[0], "wayland:org.example.Editor")

    def test_xwayland_identity_uses_class_by_default(self):
        window = {"type": "con", "id": 1, "window_properties": {"class": "Browser", "instance": "profile"}}
        key, descriptor = rules.identity(window)
        self.assertEqual(key, "xwayland:Browser")
        self.assertNotIn("instance", descriptor)

    def test_distinct_same_class_instances_are_disambiguated(self):
        first = {"type": "con", "id": 1, "window_properties": {"class": "Browser", "instance": "one"}}
        second = {"type": "con", "id": 2, "window_properties": {"class": "Browser", "instance": "two"}}
        tree = {"type": "root", "nodes": [first, second], "floating_nodes": []}
        self.assertTrue(rules.needs_instance_disambiguation(tree, first))

    def test_specific_instance_rule_precedes_class_rule(self):
        window = {"type": "con", "id": 1, "window_properties": {"class": "Browser", "instance": "two"}}
        data = {"xwayland:Browser": {"mode": "tile"}, "xwayland:Browser:two": {"mode": "float"}}
        self.assertEqual(rules.matching_rule(window, data)["mode"], "float")

    def test_instance_without_specific_rule_uses_class_rule(self):
        window = {"type": "con", "id": 1, "window_properties": {"class": "Browser", "instance": "two"}}
        self.assertEqual(rules.matching_rule(window, {"xwayland:Browser": {"mode": "tile"}})["mode"], "tile")

    def test_transient_dialog_is_not_eligible(self):
        dialog = {"type": "con", "id": 1, "app_id": "org.example.Editor",
                  "window_properties": {"window_type": "dialog"}}
        self.assertFalse(rules.eligible(dialog))


class WindowSwitcherTests(unittest.TestCase):
    def test_next_window_wraps_both_directions(self):
        self.assertEqual(switcher.next_window_id([10, 20, 30], 30, 1), 10)
        self.assertEqual(switcher.next_window_id([10, 20, 30], 10, -1), 30)

    def test_unknown_or_single_window_does_not_switch(self):
        self.assertEqual(switcher.next_window_id([10, 20], 99, 1), 10)
        self.assertIsNone(switcher.next_window_id([10], 10, 1))

    def test_output_filter_excludes_other_monitor(self):
        a = {"type": "con", "id": 1, "app_id": "editor"}
        b = {"type": "con", "id": 2, "app_id": "browser"}
        self.assertEqual([n["id"] for n in switcher.application_windows([("DP-1", a), ("HDMI-A-1", b)], "DP-1")], [1])

    def test_floating_descendants_are_included(self):
        floating = {"type": "con", "id": 9, "app_id": "floating-app"}
        tree = {"type": "root", "nodes": [{
            "type": "output", "name": "DP-1", "nodes": [], "floating_nodes": [floating]
        }], "floating_nodes": []}
        entries = list(switcher.walk_focus_order(tree))
        self.assertEqual([n["id"] for n in switcher.application_windows(entries, "DP-1")], [9])

    def test_transient_dialogs_are_excluded(self):
        dialog = {"type": "con", "id": 1, "app_id": "editor",
                  "window_properties": {"window_type": "dialog"}}
        self.assertFalse(switcher.is_application_window(dialog))

    def test_pointer_coordinates_select_output_with_negative_origin(self):
        outputs = [
            {"name": "DP-1", "active": True, "rect": {"x": 0, "y": 0, "width": 1920, "height": 1080}},
            {"name": "HDMI-A-1", "active": True, "rect": {"x": -2560, "y": -200, "width": 2560, "height": 1440}},
        ]
        self.assertEqual(switcher.output_at_position(outputs, -100, 0), "HDMI-A-1")
        self.assertEqual(switcher.output_at_position(outputs, 1919, 1079), "DP-1")

    def test_pointer_outside_outputs_is_rejected(self):
        with self.assertRaises(RuntimeError):
            switcher.output_at_position(
                [{"name": "DP-1", "active": True, "rect": {"x": 0, "y": 0, "width": 100, "height": 100}}],
                110, 110,
            )

    def test_pointer_coordinate_parser_accepts_negative_values(self):
        with patch.object(
            switcher.subprocess,
            "run",
            return_value=type("Result", (), {"returncode": 0, "stdout": "-1920 120\n", "stderr": ""})(),
        ):
            self.assertEqual(switcher.pointer_position(), (-1920, 120))

    def test_no_current_window_on_pointer_output_uses_frontmost_candidate(self):
        self.assertEqual(switcher.next_window_id([90, 80, 70], None, 1), 90)
        self.assertEqual(switcher.next_window_id([90, 80, 70], None, -1), 90)


if __name__ == "__main__":
    unittest.main()
