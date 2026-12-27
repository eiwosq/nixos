"""Static regression checks for configuration-management tool integration."""

from __future__ import annotations

from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SYSTEM = (ROOT / "modules/configuration-management.nix").read_text(encoding="utf-8")
SYSTEM_PROFILE = (ROOT / "modules/workstation.nix").read_text(encoding="utf-8")
HOME = (ROOT / "home/configuration-management.nix").read_text(encoding="utf-8")
HOME_PROFILE = (ROOT / "home/workstation.nix").read_text(encoding="utf-8")


class ConfigurationManagementNixTests(unittest.TestCase):
    def test_nh_module_is_imported_by_active_system_profile(self):
        imports = re.search(r"imports\s*=\s*\[(.*?)\];", SYSTEM_PROFILE, re.S)
        self.assertIsNotNone(imports)
        self.assertIn("./configuration-management.nix", imports.group(1))

    def test_native_nixos_nh_module_is_enabled(self):
        self.assertRegex(SYSTEM, r"programs\.nh\s*=\s*\{")
        self.assertRegex(SYSTEM, r"enable\s*=\s*true")
        self.assertRegex(SYSTEM, r"clean\.enable\s*=\s*false")

    def test_nh_does_not_receive_a_machine_specific_flake_path(self):
        self.assertNotRegex(SYSTEM, r"(?m)^\s*flake\s*=")
        self.assertNotIn("NH_FLAKE", SYSTEM)

    def test_chezmoi_and_tomlkit_are_in_a_dedicated_home_module(self):
        self.assertIn("pkgs.chezmoi", HOME)
        self.assertIn("pkgs.python3.withPackages", HOME)
        self.assertIn("pythonPackages.tomlkit", HOME)
        self.assertIn("pkgs.writeShellApplication", HOME)
        self.assertIn("name = \"workstation\"", HOME)
        self.assertNotIn("programs.nh", HOME)

    def test_tool_module_is_imported_by_active_home_profile(self):
        imports = re.search(r"imports\s*=\s*\[(.*?)\];", HOME_PROFILE, re.S)
        self.assertIsNotNone(imports)
        self.assertIn("./configuration-management.nix", imports.group(1))


if __name__ == "__main__":
    unittest.main()
