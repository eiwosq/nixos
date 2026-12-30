"""Unit tests for persisted input-action state and bounded keyd changes."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "sway" / "scroll_action.py"
SPEC = importlib.util.spec_from_file_location("scroll_action", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
scroll_action = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(scroll_action)


class InputActionStateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.environment = mock.patch.dict(
            os.environ,
            {
                "XDG_STATE_HOME": self.temp.name,
                "XDG_RUNTIME_DIR": str(Path(self.temp.name) / "runtime"),
            },
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def test_default_state_enables_every_independent_action(self):
        state = scroll_action.read_state()

        self.assertEqual(set(state["enabled"]), set(scroll_action.ACTIONS))
        self.assertTrue(all(state["enabled"].values()))

    def test_existing_state_is_extended_with_new_actions_enabled(self):
        state_path = scroll_action.state_dir() / "input-actions.json"
        state_path.write_text(
            json.dumps({"version": 1, "enabled": {"super-a": False}}),
            encoding="utf-8",
        )

        state = scroll_action.read_state()

        self.assertFalse(state["enabled"]["super-a"])
        self.assertTrue(state["enabled"]["right-alt-control"])
        self.assertTrue(state["enabled"]["menu-nav"])
        self.assertTrue(state["enabled"]["help-nav"])

    def test_keyd_toggle_is_applied_before_state_is_persisted(self):
        completed = subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")
        with mock.patch.object(scroll_action.subprocess, "run", return_value=completed) as run:
            scroll_action.set_enabled("menu-nav", False)

        run.assert_called_once()
        args, kwargs = run.call_args
        self.assertEqual(
            args[0],
            [
                "sudo",
                "-n",
                scroll_action.KEYD_CONTROL,
                "menu-nav",
                "disable",
            ],
        )
        self.assertIs(kwargs["stdin"], subprocess.DEVNULL)
        self.assertEqual(scroll_action.read_state()["enabled"]["menu-nav"], False)

    def test_failed_keyd_change_does_not_persist_a_false_state(self):
        failed = subprocess.CompletedProcess(
            args=[],
            returncode=1,
            stdout="",
            stderr="keyd is not running",
        )
        with mock.patch.object(scroll_action.subprocess, "run", return_value=failed):
            with self.assertRaisesRegex(RuntimeError, "keyd is not running"):
                scroll_action.set_enabled("right-alt-control", False)

        self.assertTrue(scroll_action.read_state()["enabled"]["right-alt-control"])

    def test_disabling_a_held_scroll_direction_stops_its_worker(self):
        with mock.patch.object(scroll_action, "stop") as stop:
            scroll_action.set_enabled("super-a", False)

        stop.assert_called_once_with("super-a")
        self.assertFalse(scroll_action.read_state()["enabled"]["super-a"])

    def test_unknown_keyd_action_is_rejected_before_running_a_command(self):
        with mock.patch.object(scroll_action.subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "unknown input action"):
                scroll_action.set_enabled("not-a-real-action", False)

        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
