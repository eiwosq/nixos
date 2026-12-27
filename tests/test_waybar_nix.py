"""Static regression checks for the Waybar Nix module."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "home" / "waybar.nix").read_text(encoding="utf-8")


class WaybarNixInterpolationTests(unittest.TestCase):
    def test_custom_module_commands_use_nix_store_interpolation(self):
        config_start = SOURCE.index("  config = {")
        config_end = SOURCE.index("\nin\n{", config_start)
        config = SOURCE[config_start:config_end]

        self.assertNotIn(r"\${", config)
        self.assertIn('exec = "${status}/bin/workstation-waybar-status battery";', config)
        self.assertIn('exec = "${panel}/bin/workstation-panel timer waybar";', config)

    def test_stylesheet_theme_colors_are_interpolated_without_backslashes(self):
        style_start = SOURCE.index('  xdg.configFile."waybar/style.css".text = \'\'')
        style_end = SOURCE.index("  systemd.user.services = {", style_start)
        style = SOURCE[style_start:style_end]

        self.assertNotIn(r"\${theme.", style)
        self.assertIn("${theme.panel}", style)
        self.assertIn("${theme.foreground}", style)

    def test_systemd_services_use_store_paths(self):
        services = SOURCE.split("  systemd.user.services = {", 1)[1]

        self.assertIn('ExecStart = "${runner}/bin/workstation-waybar";', services)
        self.assertIn('ExecStart = "${trayHost}/bin/workstation-waybar-tray";', services)
        self.assertNotIn(r"\${runner}", services)
        self.assertNotIn(r"\${trayHost}", services)

    def test_shell_parameter_expansion_remains_literal_for_the_shell(self):
        self.assertIn("''\\${1:-}", SOURCE)
        self.assertIn("''\\${PYTHONPATH:+:$PYTHONPATH}", SOURCE)

    def test_empty_hardware_modules_are_hidden(self):
        config_start = SOURCE.index("  config = {")
        config_end = SOURCE.index("\\nin\\n{", config_start)
        config = SOURCE[config_start:config_end]

        for name in (
            "custom/docker",
            "custom/gpu",
            "custom/camera",
            "custom/brightness",
            "custom/battery",
            "custom/power-profile",
        ):
            with self.subTest(module=name):
                start = config.index('"' + name + '" = {')
                end = config.index("\\n    };", start)
                self.assertIn('"hide-empty-text" = true;', config[start:end])

    def test_battery_widget_has_no_unrelated_power_profile_action(self):
        config_start = SOURCE.index("  config = {")
        config_end = SOURCE.index("\\nin\\n{", config_start)
        config = SOURCE[config_start:config_end]
        start = config.index('"custom/battery" = {')
        end = config.index("\\n    };", start)

        self.assertNotIn("power-profile menu", config[start:end])


if __name__ == "__main__":
    unittest.main()
