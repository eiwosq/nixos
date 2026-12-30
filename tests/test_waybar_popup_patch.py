"""Static checks for the pinned Waybar geometry patch."""

from __future__ import annotations

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = (
    ROOT / "patches" / "waybar" / "0001-export-module-geometry-to-event-commands.patch"
).read_text(encoding="utf-8")
TRAY_DND_PATCH = (
    ROOT / "patches" / "waybar" / "0003-tray-drag-and-drop.patch"
).read_text(encoding="utf-8")


class WaybarPopupPatchTests(unittest.TestCase):
    def test_patch_is_scoped_to_expected_upstream_files(self):
        for path in (
            "include/util/command.hpp",
            "include/AModule.hpp",
            "src/bar.cpp",
            "src/AModule.cpp",
        ):
            with self.subTest(path=path):
                self.assertIn(f"diff --git a/{path} b/{path}", PATCH)

    def test_patch_exports_output_and_module_rectangles(self):
        for name in (
            "WAYBAR_OUTPUT_NAME",
            "WAYBAR_OUTPUT_X",
            "WAYBAR_OUTPUT_Y",
            "WAYBAR_OUTPUT_WIDTH",
            "WAYBAR_OUTPUT_HEIGHT",
            "WAYBAR_MODULE_NAME",
            "WAYBAR_MODULE_X",
            "WAYBAR_MODULE_Y",
            "WAYBAR_MODULE_WIDTH",
            "WAYBAR_MODULE_HEIGHT",
            "WAYBAR_MODULE_LOCAL_X",
            "WAYBAR_MODULE_LOCAL_Y",
            "WAYBAR_BAR_X",
            "WAYBAR_BAR_Y",
            "WAYBAR_BAR_WIDTH",
            "WAYBAR_BAR_HEIGHT",
            "WAYBAR_BAR_POSITION",
        ):
            with self.subTest(name=name):
                self.assertIn(f'"{name}"', PATCH)

    def test_environment_is_set_in_forked_child_and_not_parent(self):
        self.assertIn("for (const auto& [key, value] : extra_env)", PATCH)
        self.assertIn("setenv(key.c_str(), value.c_str(), 1);", PATCH)
        self.assertIn('forkExec(command, "", context)', PATCH)

    def test_click_and_scroll_commands_use_module_context(self):
        self.assertIn("pid_children_.push_back(forkExecWithPopupContext(cmd));", PATCH)
        self.assertIn(
            "pid_children_.push_back(forkExecWithPopupContext(config_[eventName].asString()));",
            PATCH,
        )

    def test_falls_back_to_unmodified_execution_without_bar_context(self):
        self.assertIn("return util::command::forkExec(command);", PATCH)

    def test_tray_drag_uses_the_pinned_gtkmm_action_enum(self):
        self.assertEqual(TRAY_DND_PATCH.count("Gdk::ACTION_MOVE"), 2)
        self.assertNotIn("Gdk::DragAction::MOVE", TRAY_DND_PATCH)

    def test_gtk4_probe_uses_glistmodel_monitor_enumeration(self):
        probe = (
            ROOT / "scripts" / "waybar" / "popup_geometry_probe.py"
        ).read_text(encoding="utf-8")
        self.assertIn("display.get_monitors()", probe)
        self.assertIn("monitors.get_n_items()", probe)
        self.assertIn("monitors.get_item(index)", probe)
        self.assertNotIn("display.get_n_monitors()", probe)
        self.assertNotIn("display.get_monitor(index)", probe)


if __name__ == "__main__":
    unittest.main()
