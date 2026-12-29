"""Regression tests for Chrome and Firefox Workstation configuration."""

from __future__ import annotations

import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
HOME_BROWSERS = (ROOT / "home/browsers.nix").read_text(encoding="utf-8")
HOME_INTERNET = (ROOT / "home/internet.nix").read_text(encoding="utf-8")
HOME_WORKSTATION = (ROOT / "home/workstation.nix").read_text(encoding="utf-8")
HOME_BOOTSTRAP = (ROOT / "home/bootstrap.nix").read_text(encoding="utf-8")
SYSTEM_BROWSERS = (ROOT / "modules/browsers.nix").read_text(encoding="utf-8")
SYSTEM_WORKSTATION = (ROOT / "modules/workstation.nix").read_text(encoding="utf-8")
SYSTEM_BOOTSTRAP = (ROOT / "modules/bootstrap.nix").read_text(encoding="utf-8")
UI_STATE = json.loads(
    (ROOT / "home/firefox/ui-customization.json").read_text(encoding="utf-8")
)


class BrowserConfigurationTests(unittest.TestCase):
    def test_browser_modules_are_workstation_only(self):
        self.assertIn("./browsers.nix", HOME_WORKSTATION)
        self.assertIn("./browsers.nix", SYSTEM_WORKSTATION)
        self.assertNotIn("browsers.nix", HOME_BOOTSTRAP)
        self.assertNotIn("browsers.nix", SYSTEM_BOOTSTRAP)
        self.assertIn("google-chrome", HOME_BOOTSTRAP)

    def test_chrome_is_installed_once_and_remains_default(self):
        self.assertIn("pkgs.google-chrome", HOME_BROWSERS)
        self.assertNotIn("    google-chrome\n", HOME_INTERNET)
        self.assertIn('BROWSER = "google-chrome-stable";', HOME_INTERNET)
        self.assertIn('"x-scheme-handler/https" = [ "google-chrome.desktop" ];', HOME_INTERNET)

    def test_firefox_profile_and_requested_preferences(self):
        self.assertIn("programs.firefox = {", HOME_BROWSERS)
        self.assertIn("id = 0;", HOME_BROWSERS)
        self.assertIn("isDefault = true;", HOME_BROWSERS)
        self.assertIn('extensions.settings."FirefoxColor@mozilla.com".force = true;', HOME_BROWSERS)
        for setting in (
            '"browser.uidensity" = 1;',
            '"browser.startup.page" = 3;',
            '"browser.download.useDownloadDir" = false;',
            '"browser.download.autohideButton" = false;',
            '"signon.rememberSignons" = false;',
            '"privacy.sanitize.sanitizeOnShutdown" = false;',
            '"privacy.clearOnShutdown.history" = false;',
            '"privacy.clearOnShutdown_v2.browsingHistoryAndDownloads" = false;',
        ):
            with self.subTest(setting=setting):
                self.assertIn(setting, HOME_BROWSERS)

    def test_firefox_uses_the_central_stylix_color_theme(self):
        self.assertIn("stylix.targets.firefox", HOME_BROWSERS)
        self.assertIn("colorTheme.enable = true;", HOME_BROWSERS)
        self.assertIn('profileNames = [ "default" ];', HOME_BROWSERS)

    def test_toolbar_layout_is_migrated_without_bookmark_bar_changes(self):
        placements = UI_STATE["placements"]
        self.assertIn("nav-bar", placements)
        self.assertIn("TabsToolbar", placements)
        self.assertIn("vertical-tabs", placements)
        self.assertNotIn("PersonalToolbar", placements)
        self.assertNotIn("browser.toolbars.bookmarks.visibility", HOME_BROWSERS)
        self.assertIn("downloads-button", placements["nav-bar"])
        self.assertEqual(placements["nav-bar"][-1], "floccus_handmadeideas_org-browser-action")
        self.assertEqual(UI_STATE["currentVersion"], 28)

    def test_chrome_policy_uses_central_theme_and_browser_defaults(self):
        self.assertIn("theme = import ../home/theme.nix;", SYSTEM_BROWSERS)
        self.assertIn("BrowserThemeColor = theme.panel;", SYSTEM_BROWSERS)
        self.assertIn("PromptForDownloadLocation = true;", SYSTEM_BROWSERS)
        self.assertIn("PasswordManagerEnabled = false;", SYSTEM_BROWSERS)
        self.assertIn("RestoreOnStartup = 1;", SYSTEM_BROWSERS)
        # Chrome cannot reliably perform both actions: restore-last-session
        # disables the exit-time browsing-data cleanup policy.
        self.assertNotIn("ClearBrowsingDataOnExitList", SYSTEM_BROWSERS)

    def test_firefox_keeps_history_to_preserve_session_restore(self):
        self.assertIn('"browser.startup.page" = 3;', HOME_BROWSERS)
        self.assertIn('"privacy.sanitize.sanitizeOnShutdown" = false;', HOME_BROWSERS)
        self.assertIn('"privacy.clearOnShutdown.history" = false;', HOME_BROWSERS)
        self.assertIn(
            '"privacy.clearOnShutdown_v2.browsingHistoryAndDownloads" = false;',
            HOME_BROWSERS,
        )


if __name__ == "__main__":
    unittest.main()
