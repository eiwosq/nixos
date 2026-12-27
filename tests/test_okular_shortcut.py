"""Regression checks for the Okular package shortcut and reading defaults."""

from __future__ import annotations

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE = (ROOT / "home/documents.nix").read_text(encoding="utf-8")
PATCH = (ROOT / "home/okular/shift-i.patch").read_text(encoding="utf-8")
PREFERENCES = (ROOT / "home/okular/okularpartrc").read_text(encoding="utf-8")
APPLICATION_DOCS = (ROOT / "docs/application-migration.md").read_text(encoding="utf-8")


class OkularShortcutTests(unittest.TestCase):
    def test_shift_i_is_bound_to_the_invert_color_mode_action(self):
        self.assertIn("--- a/part/part.rc", PATCH)
        self.assertIn("+++ b/part/part.rc", PATCH)
        self.assertIn('<ActionProperties scheme="Default">', PATCH)
        self.assertIn('<Action name="color_mode_inverted" shortcut="Shift+I"/>', PATCH)

    def test_patched_okular_build_is_used_by_gui_and_document_viewer(self):
        self.assertIn("pkgs.kdePackages.okular.overrideAttrs", MODULE)
        self.assertIn("./okular/shift-i.patch", MODULE)
        self.assertIn("runtimeInputs = [ pkgs.python3 pkgs.libreoffice okular pkgs.libnotify ];", MODULE)
        self.assertIn("home.packages = with pkgs; [ obsidian okular", MODULE)

    def test_initial_preferences_select_inverted_colors_and_fit_page(self):
        self.assertIn("[Document]\nChangeColors=true\nRenderMode=Inverted", PREFERENCES)
        self.assertIn("[Zoom]", PREFERENCES)
        self.assertIn("ZoomMode=2", PREFERENCES)

    def test_documentation_keeps_shortcut_application_local(self):
        self.assertIn("`Shift+I` toggles the `color_mode_inverted` action", APPLICATION_DOCS)
        self.assertIn("not a compositor/global binding", APPLICATION_DOCS)


if __name__ == "__main__":
    unittest.main()
