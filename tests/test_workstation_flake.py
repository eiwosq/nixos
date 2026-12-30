"""Static regression checks for the standalone Workstation Flake outputs."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class WorkstationFlakeTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_root_flake_exports_only_workstation_profiles_and_audit(self):
        source = self.read("flake.nix")
        self.assertIn("nixosModules.workstation", source)
        self.assertIn("homeManagerModules.workstation", source)
        self.assertIn("nixosConfigurations.audit", source)
        self.assertNotIn("bootstrap", source.lower())

    def test_workstation_profile_owns_shared_system_support(self):
        source = self.read("modules/workstation.nix")
        self.assertIn("./hardware-support.nix", source)
        self.assertNotIn("bootstrap", source.lower())
        support = self.read("modules/hardware-support.nix")
        for setting in (
            'boot.kernelModules = [ "tun" ];',
            "hardware.graphics.enable = true;",
            "hardware.enableRedistributableFirmware = true;",
            "security.polkit.enable = true;",
            "programs.dconf.enable = true;",
            "programs.amnezia-vpn.enable = true;",
        ):
            with self.subTest(setting=setting):
                self.assertIn(setting, support)

    def test_machine_wrapper_targets_only_workstation(self):
        source = self.read("hosts/workstation/flake.nix")
        self.assertIn('workstation.url = "path:./workstation";', source)
        self.assertIn("nixosConfigurations.workstation", source)
        self.assertIn("./hardware-configuration.nix", source)
        self.assertIn("./workstation/hosts/workstation/boot.nix", source)
        self.assertIn("workstation.nixosModules.workstation", source)
        self.assertIn("workstation.homeManagerModules.workstation", source)
        self.assertNotIn("bootstrap", source.lower())

    def test_physical_boot_policy_preserves_windows_efi_and_nixos_grub(self):
        source = self.read("hosts/workstation/boot.nix")
        self.assertIn('device = "nodev";', source)
        self.assertIn('efiSysMountPoint = "/boot";', source)
        self.assertIn("BDF5-6166", source)
        self.assertIn("EFI/Microsoft/Boot/bootmgfw.efi", source)
        self.assertIn("--id windows", source)
        self.assertIn('default = "saved";', source)
        self.assertIn("boot.loader.timeout = 3;", source)

    def test_audit_remains_evaluation_only_and_uses_placeholder_hardware(self):
        source = self.read("flake.nix")
        hardware = self.read("hosts/audit/placeholder-hardware.nix")
        self.assertIn("nixosConfigurations.audit", source)
        self.assertIn("./hosts/audit/placeholder-hardware.nix", source)
        self.assertIn('fileSystems."/"', hardware)
        self.assertNotIn("/dev/disk/by-uuid", hardware)


if __name__ == "__main__":
    unittest.main()
