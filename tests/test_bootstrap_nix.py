"""Static regression checks for the minimal Bootstrap NixOS profile."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class BootstrapNixTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_flake_exports_reusable_bootstrap_modules_without_changing_audit(self):
        source = self.read("flake.nix")

        self.assertIn("nixosModules.bootstrap = import ./modules/bootstrap.nix;", source)
        self.assertIn("homeManagerModules.bootstrap = import ./home/bootstrap.nix;", source)
        self.assertIn("nixosConfigurations.audit = nixpkgs.lib.nixosSystem", source)
        self.assertNotIn("nixosConfigurations.bootstrap =", source)

    def test_bootstrap_check_is_evaluation_only_and_uses_synthetic_hardware(self):
        source = self.read("flake.nix")
        hardware = self.read("hosts/bootstrap/check-hardware.nix")

        self.assertIn(
            "nixosConfigurations.bootstrap-check = nixpkgs.lib.nixosSystem",
            source,
        )
        self.assertIn("./hosts/bootstrap/check-hardware.nix", source)
        self.assertIn('fileSystems."/"', hardware)
        self.assertIn('fsType = "tmpfs";', hardware)
        self.assertIn('fileSystems."/boot"', hardware)
        self.assertIn('fileSystems."/efi"', hardware)
        self.assertIn('fsType = "vfat";', hardware)
        self.assertIn('options = [ "noauto" ];', hardware)
        self.assertIn("Never boot or activate", hardware)
        self.assertNotIn("/dev/disk/by-uuid", hardware)

    def test_bootstrap_system_reuses_only_the_minimal_base_modules(self):
        source = self.read("modules/bootstrap.nix")

        for module in (
            "./base/default.nix",
            "./desktop/wayland.nix",
        ):
            with self.subTest(module=module):
                self.assertIn(module, source)

        self.assertNotIn("./boot.nix", source)
        self.assertNotIn("./workstation.nix", source)
        self.assertNotIn("./development.nix", source)
        base_services = self.read("modules/base/services.nix")
        boot = self.read("modules/boot.nix")
        host = self.read("modules/host.nix")
        self.assertIn("programs.amnezia-vpn.enable = true;", base_services)
        self.assertIn("hardware.enableRedistributableFirmware = true;", base_services)
        self.assertIn("boot.loader.grub = {", boot)
        self.assertIn('device = "nodev";', boot)
        self.assertIn("efiSupport = true;", boot)
        self.assertIn("useOSProber = false;", boot)
        self.assertIn('default = "saved";', boot)
        self.assertIn('timeoutStyle = "hidden";', boot)
        self.assertIn('efiSysMountPoint = "/boot";', boot)
        self.assertIn("configurationLimit = 5;", boot)
        self.assertIn("grub-editenv", boot)
        self.assertIn("--id windows", boot)
        self.assertIn('windows_entry_id="windows"', boot)
        self.assertIn("grep -q '^saved_entry='", boot)
        self.assertIn('if [ -z "$windows_entry_id" ]; then', boot)
        self.assertIn('saved_entry=', boot)
        self.assertIn("boot.loader.timeout = 3;", boot)
        self.assertNotIn("systemd-boot", boot)
        self.assertIn('system.stateVersion = "26.11";', host)
        self.assertIn('networking.hostName = "nixos";', host)
        self.assertNotIn('fileSystems."/"', source)
        self.assertNotIn("system.stateVersion", source)

    def test_profiles_compose_shared_layers_independently(self):
        bootstrap = self.read("modules/bootstrap.nix")
        workstation = self.read("modules/workstation.nix")
        wrapper = self.read("hosts/bootstrap/flake.nix")

        for module in ("./base/default.nix", "./desktop/wayland.nix"):
            with self.subTest(module=module):
                self.assertIn(module, bootstrap)
                self.assertIn(module, workstation)

        self.assertNotIn("./boot.nix", bootstrap)
        self.assertNotIn("./boot.nix", workstation)

        self.assertNotIn("./bootstrap.nix", workstation)
        self.assertIn("nixosModules.boot = import ./modules/boot.nix;", self.read("flake.nix"))
        self.assertEqual(wrapper.splitlines().count("        workstation.nixosModules.boot"), 2)
        self.assertIn("workstation.nixosModules.boot", wrapper.split("nixosConfigurations.bootstrap =", 1)[1].split("nixosConfigurations.workstation =", 1)[0])
        self.assertIn("workstation.nixosModules.boot", wrapper.split("nixosConfigurations.workstation =", 1)[1])
        self.assertNotIn("./development.nix", bootstrap)
        self.assertIn("./development.nix", workstation)

        workstation_target = wrapper.split("nixosConfigurations.workstation =", 1)[1]
        self.assertIn("workstation.nixosModules.host", workstation_target)
        self.assertIn("workstation.nixosModules.workstation", workstation_target)
        self.assertNotIn("workstation.nixosModules.bootstrap", workstation_target)

    def test_bootstrap_home_profile_contains_only_the_required_gui_apps(self):
        source = self.read("home/bootstrap.nix")

        for package in (
            "google-chrome",
            "fuzzel",
            "python3",
            "nixfmt",
            "jq",
            "ripgrep",
            "rsync",
            "programs.kitty",
            "programs.yazi",
        ):
            with self.subTest(package=package):
                self.assertIn(package, source)

        for excluded in (
            "firefox",
            "programs.waybar",
            "pkgs.waybar",
            "vicinae",
            "popup_manager",
            "telegram",
            "pkgs.gh",
            "github-cli",
        ):
            with self.subTest(excluded=excluded):
                self.assertNotIn(excluded, source.lower())

    def test_amnezia_vpn_uses_nixos_system_integration_not_a_user_package(self):
        system = self.read("modules/base/services.nix")
        home = self.read("home/bootstrap.nix")

        self.assertIn("programs.amnezia-vpn.enable = true;", system)
        self.assertNotIn("amnezia-vpn", home)

    def test_bootstrap_workspaces_and_shortcuts_are_declared(self):
        source = self.read("home/bootstrap.nix")

        for workspace in (
            "1: CHATGPT",
            "2: TERMINAL",
            "3: FILES",
            "4: EXPERIMENT",
        ):
            with self.subTest(workspace=workspace):
                self.assertIn(workspace, source)

        for shortcut in (
            "Mod4+1",
            "Mod4+2",
            "Mod4+3",
            "Mod4+4",
            "Ctrl+Mod1+t",
            "Mod4+space",
        ):
            with self.subTest(shortcut=shortcut):
                self.assertIn(shortcut, source)

        self.assertIn('trayOutput = "none";', source)
        self.assertIn("size = 10.0;", source)
        self.assertIn("workspaceNumbers = true;", source)
        self.assertIn('menu = "fuzzel";', source)
        self.assertNotIn("fuzzel --dmenu", source)
        self.assertIn('for_window [app_id="google-chrome"]', source)
        self.assertIn('for_window [app_id="bootstrap-terminal"]', source)
        self.assertIn('for_window [app_id="bootstrap-yazi"]', source)
        self.assertNotIn("statusCommand", source)
        self.assertNotIn("Mod1+Tab", source)

    def test_bootstrap_keeps_windows_efi_separate_from_the_grub_target(self):
        source = self.read("modules/boot.nix")
        self.assertIn('efiSysMountPoint = "/boot";', source)
        self.assertIn('device = "nodev";', source)
        self.assertNotIn('fileSystems."/efi"', source)
        self.assertNotIn('fileSystems."/boot"', source)
        self.assertNotIn("systemd-boot", source)

    def test_bootstrap_installation_uses_luks2_root(self):
        guide = self.read("docs/bootstrap.md")
        preflight = self.read("scripts/bootstrap/preflight.py")

        self.assertIn("cryptsetup luksFormat --type luks2", guide)
        self.assertIn('/dev/mapper/cryptroot', guide)
        self.assertIn('boot.initrd.luks.devices."cryptroot"', guide)
        self.assertIn('root.device_type != "crypt"', preflight)
        self.assertIn('"crypto_luks"', preflight)
        self.assertIn('"/dev/mapper/cryptroot"', preflight)
        self.assertIn("The current Bootstrap installation design uses LUKS2", guide)
        self.assertNotIn("The current root filesystem baseline is plain ext4", guide)

    def test_machine_local_flake_includes_installer_generated_hardware(self):
        source = self.read("hosts/bootstrap/flake.nix")

        self.assertIn("./hardware-configuration.nix", source)
        self.assertIn("nixosConfigurations.bootstrap", source)
        self.assertIn("workstation.nixosModules.host", source)
        self.assertIn("workstation.nixosModules.boot", source)
        self.assertIn("workstation.nixosModules.bootstrap", source)
        self.assertIn("workstation.homeManagerModules.bootstrap", source)

    def test_machine_local_flake_uses_the_preinstalled_private_clone(self):
        source = self.read("hosts/bootstrap/flake.nix")

        self.assertIn(
            'workstation.url = "path:./workstation";',
            source,
        )
        self.assertNotIn("github:eiwosq/nixos", source)

    def test_bootstrap_has_an_independent_build_workflow(self):
        workflow = self.read(".github/workflows/bootstrap.yml")

        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("push:", workflow)
        self.assertIn("name: Bootstrap build", workflow)
        self.assertIn("test_bootstrap_*.py", workflow)
        self.assertIn("nixosConfigurations.bootstrap-check", workflow)
        self.assertIn("Prepare a machine-local wrapper fixture", workflow)
        self.assertIn('git clone --no-hardlinks "$GITHUB_WORKSPACE" "$repo"', workflow)
        self.assertIn("Verify the user-facing project path", workflow)
        self.assertIn("readlink -f", workflow)
        self.assertIn("hardware-configuration.nix", workflow)
        self.assertIn("nixosConfigurations.bootstrap.config.system.build.toplevel", workflow)
        self.assertIn("nix build --no-link", workflow)
        self.assertNotIn("nixosConfigurations.audit", workflow)
        self.assertNotIn("Full repository Python test suite", workflow)

    def test_full_workstation_workflow_remains_manual_and_does_not_gate_bootstrap_build(self):
        workflow = self.read(".github/workflows/check.yml")

        self.assertIn("workflow_dispatch:", workflow)
        self.assertNotIn("- name: Build Bootstrap validation system", workflow)
        self.assertIn("- name: Build audit system", workflow)

    def test_workstation_is_available_as_a_hardware_backed_profile(self):
        flake = self.read("flake.nix")
        wrapper = self.read("hosts/bootstrap/flake.nix")
        sway = self.read("home/sway.nix")

        self.assertIn("nixosModules.host", flake)
        self.assertIn("nixosModules.boot", flake)
        self.assertIn("nixosModules.workstation", flake)
        self.assertIn("homeManagerModules.workstation", flake)
        self.assertIn("nixosConfigurations.workstation", wrapper)
        self.assertIn("workstation.nixosModules.host", wrapper)
        self.assertIn("workstation.nixosModules.workstation", wrapper)
        self.assertIn("workstation.homeManagerModules.workstation", wrapper)
        workstation_profile = wrapper.split("nixosConfigurations.workstation =", 1)[1]
        self.assertNotIn("workstation.nixosModules.bootstrap", workstation_profile)
        self.assertIn('"Mod1+F4" = "kill";', sway)
        self.assertIn('"Mod4+space" = "exec vicinae toggle";', sway)
        self.assertIn('"Mod4+z" = "exec workstation-scroll start super-z";', sway)
        self.assertIn('"XF86MonBrightnessUp"', sway)
        self.assertIn('"XF86MonBrightnessDown"', sway)
        self.assertIn('"XF86AudioRaiseVolume"', sway)
        self.assertIn('"XF86AudioLowerVolume"', sway)

    def test_workstation_profile_does_not_install_firefox(self):
        source = self.read("home/internet.nix")
        self.assertNotIn("programs.firefox", source)
