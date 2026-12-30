"""Static regression checks for the minimal Bootstrap NixOS profile."""

from __future__ import annotations

from pathlib import Path
import re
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
        home = self.read("home/bootstrap.nix")
        sway = self.read("home/bootstrap-sway.nix")
        waybar = self.read("home/bootstrap-waybar.nix")
        kitty = self.read("home/kitty.nix")
        zsh = self.read("home/zsh.nix")

        for module in (
            "./bootstrap-sway.nix",
            "./bootstrap-waybar.nix",
            "./kitty.nix",
            "./zsh.nix",
        ):
            with self.subTest(module=module):
                self.assertIn(module, home)

        for package in (
            "google-chrome",
            "vicinae",
            "thunar",
            "python3",
            "nixfmt",
            "jq",
            "ripgrep",
            "curl",
            "wget",
            "rsync",
            "nerd-fonts.fira-code",
        ):
            with self.subTest(package=package):
                self.assertIn(package, home)

        self.assertIn("pkgs.waybar", waybar)
        self.assertIn("pkgs.networkmanagerapplet", waybar)
        self.assertIn("programs.kitty", kitty)
        self.assertIn("programs.zsh", zsh)
        self.assertIn('name = "Simp1e-One-Dark";', home)
        self.assertIn("size = 48;", home)
        self.assertIn("reveal()", home)
        self.assertIn('thunar "$directory"', home)

        for excluded in (
            "firefox",
            "fuzzel",
            "programs.yazi",
            "pkgs.yazi",
            "pkgs.vim",
            "vim",
            "docker",
            "gcc",
            "popup_manager",
            "home/waybar.nix",
        ):
            with self.subTest(excluded=excluded):
                self.assertNotIn(excluded, (home + sway + waybar).lower())
    def test_amnezia_vpn_uses_nixos_system_integration_not_a_user_package(self):
        system = self.read("modules/base/services.nix")
        home = self.read("home/bootstrap.nix")

        self.assertIn("programs.amnezia-vpn.enable = true;", system)
        self.assertNotIn("amnezia-vpn", home)


    def test_bootstrap_workspaces_and_shortcuts_are_declared(self):
        source = self.read("home/bootstrap-sway.nix")
        waybar = self.read("home/bootstrap-waybar.nix")

        for workspace in ('workspace "1"', 'workspace "2"', 'workspace "3"', 'workspace "4"'):
            with self.subTest(workspace=workspace):
                self.assertIn(workspace, source)

        for shortcut in (
            '"Mod4+1"',
            '"Mod4+2"',
            '"Mod4+3"',
            '"Mod4+4"',
            '"Mod4+Shift+1"',
            '"Mod4+Shift+4"',
            '"Ctrl+Mod1+t"',
            '"Mod4+b"',
            '"Mod4+e"',
            '"Mod4+space"',
            '"Mod1+F4" = "kill";',
            '"Mod4+t" = "floating toggle";',
            '"Mod4+h" = "splith";',
            '"Mod4+Shift+v" = "splitv";',
            '"Mod4+w" = "layout tabbed";',
            '"Mod4+Shift+c" = "reload";',
        ):
            with self.subTest(shortcut=shortcut):
                self.assertIn(shortcut, source)

        # No application-to-workspace routing: ordinary applications stay
        # in the active workspace. Only the utility control panel floats.
        self.assertIn(
            'for_window [app_id="org.workstation.BootstrapInputControls"] floating enable',
            source,
        )
        self.assertIsNone(
            re.search(
                r"for_window\\s+\\[[^\\]]+\\]\\s+(?:move|workspace)",
                source,
            )
        )
        self.assertNotIn("CHATGPT", source)
        self.assertNotIn("EXPERIMENT", source)

        self.assertIn('"49" = "input type:keyboard xkb_switch_layout next";', source)
        self.assertIn('"Mod4+49" = "fullscreen toggle";', source)
        self.assertIn('"type:touchpad"', source)
        self.assertIn('tap = "enabled";', source)
        self.assertIn('natural_scroll = "enabled";', source)
        self.assertIn('dwt = "enabled";', source)
        self.assertIn('scroll_factor = "2.0";', source)

        for binding in (
            '"XF86AudioRaiseVolume"',
            '"XF86AudioLowerVolume"',
            '"XF86AudioMute"',
            '"XF86AudioMicMute"',
            '"XF86MonBrightnessUp"',
            '"XF86MonBrightnessDown"',
            '"Ctrl+Mod1+m"',
            '"Mod4+a"',
            '"Mod4+z"',
            '"Mod4+Mod1+a"',
        ):
            with self.subTest(binding=binding):
                self.assertIn(binding, source)

        for command in (
            "workstation-scroll stop super-a",
            "workstation-scroll stop super-z",
            "workstation-scroll start xbutton1",
            "workstation-scroll start xbutton2",
            "nm-applet --indicator",
            "vicinae server",
            "waybar",
        ):
            with self.subTest(command=command):
                self.assertIn(command, source)

        self.assertIn('position = "top";', waybar)
        self.assertIn('"persistent-workspaces"', waybar)
        self.assertIn('"tray"', waybar)
        self.assertIn('"pulseaudio"', waybar)
        self.assertIn('"battery"', waybar)
        self.assertIn('"sway/language"', waybar)
        self.assertIn('"clock"', waybar)
        self.assertNotIn("popup_manager", waybar.lower())
        self.assertNotIn("workstation-popup", waybar)

    def test_bootstrap_sway_has_no_duplicate_keybinding_attributes(self):
        source = self.read("home/bootstrap-sway.nix")
        patterns = {
            "disabledDefaultBindings": (
                r"disabledDefaultBindings\s*=\s*\{(?P<body>.*?)\n\s*\};"
            ),
            "keybindings": (
                r"keybindings\s*=\s*disabledDefaultBindings\s*//\s*\{(?P<body>.*?)\n\s*\};"
            ),
            "keycodebindings": (
                r"keycodebindings\s*=\s*\{(?P<body>.*?)\n\s*\};"
            ),
        }

        for section, pattern in patterns.items():
            match = re.search(pattern, source, flags=re.DOTALL)
            self.assertIsNotNone(match, f"Missing Sway {section} block")
            bindings = re.findall(
                r'^\s*"([^"]+)"\s*=',
                match.group("body"),
                flags=re.MULTILINE,
            )
            duplicates = sorted(
                key for key in set(bindings) if bindings.count(key) > 1
            )
            self.assertEqual(
                duplicates,
                [],
                f"Duplicate {section} keys would make the generated Nix attrset invalid",
            )

    def test_bootstrap_disables_unrequested_home_manager_default_bindings(self):
        source = self.read("home/bootstrap-sway.nix")
        for key in (
            "Mod4+Return",
            "Mod4+Shift+q",
            "Mod4+d",
            "Mod4+5",
            "Mod4+6",
            "Mod4+7",
            "Mod4+8",
            "Mod4+9",
            "Mod4+0",
            "Mod4+Shift+5",
            "Mod4+Shift+6",
            "Mod4+Shift+7",
            "Mod4+Shift+8",
            "Mod4+Shift+9",
            "Mod4+Shift+0",
            "Mod4+Shift+e",
            "Mod4+r",
            "Mod4+Shift+space",
            "Mod4+minus",
            "Mod4+Shift+minus",
        ):
            with self.subTest(key=key):
                self.assertIn(f'"{key}" = null;', source)

    def test_bootstrap_input_controls_cover_every_independent_system_action(self):
        ui = self.read("scripts/sway/input_controls.py")
        backend = self.read("scripts/sway/scroll_action.py")
        system = self.read("modules/desktop/wayland.nix")
        sway = self.read("home/bootstrap-sway.nix")
        waybar = self.read("home/bootstrap-waybar.nix")

        ui_actions = set(re.findall(r'\("([a-z0-9-]+)",\s*"', ui))
        backend_actions = set(
            re.findall(
                r'^\s*"([a-z0-9-]+)",?\s*
        cursor = self.read("home/cursor-package.nix")
        bootstrap = self.read("home/bootstrap.nix")
        workstation = self.read("home/workstation.nix")

        self.assertIn("simp1e-cursors", cursor)
        self.assertIn("recolor_xcursor.py", cursor)
        self.assertIn("cursorPackage = import ./cursor-package.nix", bootstrap)
        self.assertIn("size = 48;", bootstrap)
        self.assertIn("simp1eOneDark = import ./cursor-package.nix", workstation)
        self.assertIn("size = 24;", workstation)

    def test_bootstrap_apply_helper_builds_tests_switches_and_rolls_back_only_bootstrap(self):
        helper = self.read("scripts/bootstrap/apply.sh")
        home = self.read("home/bootstrap.nix")
        docs = self.read("docs/bootstrap.md")

        self.assertIn('action="${1:-test}"', helper)
        self.assertIn('nixos-rebuild build --flake "${flake}#bootstrap"', helper)
        self.assertIn('nixos-rebuild test --flake "${flake}#bootstrap"', helper)
        self.assertIn('nixos-rebuild switch --flake "${flake}#bootstrap"', helper)
        self.assertIn("nixos-rebuild switch --rollback", helper)
        self.assertIn("bootstrapApply", home)
        self.assertIn("bootstrap-apply test", docs)
        self.assertIn("bootstrap-apply rollback", docs)

    def test_bootstrap_keeps_network_selection_in_the_standard_networkmanager_applet(self):
        sway = self.read("home/bootstrap-sway.nix")
        waybar = self.read("home/bootstrap-waybar.nix")

        self.assertIn("nm-applet --indicator", sway)
        self.assertIn("pkgs.networkmanagerapplet", waybar)
        self.assertIn('"tray"', waybar)
        self.assertNotIn('"network" = {', waybar)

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
,
                re.search(r"ACTIONS = \((.*?)\n\)", backend, re.DOTALL).group(1),
                re.MULTILINE,
            )
        )
        expected = {
            "right-alt-control",
            "menu-nav",
            "help-nav",
            "super-a",
            "super-z",
            "speed-toggle",
            "xbutton2",
            "xbutton1",
        }
        self.assertEqual(ui_actions, expected)
        self.assertTrue(expected.issubset(backend_actions))

        self.assertIn("KEYD_CONTROL = \\"/run/current-system/sw/bin/workstation-keyd-control\\"", backend)
        self.assertIn("sudo", backend)
        self.assertIn("KEYD_ACTIONS", backend)
        self.assertIn("apply_keyd_action(name, state[name])", backend)
        self.assertIn("users.groups.keyd = { };", system)
        self.assertIn("security.sudo.extraRules", system)
        self.assertIn('command = "/run/current-system/sw/bin/workstation-keyd-control";', system)
        self.assertIn('options = [ "NOPASSWD" ];', system)
        self.assertIn("Unsupported keyd action/state", system)
        self.assertNotIn('extraGroups = [ "keyd" ]', system)

        self.assertIn("pythonPackages.pygobject3", sway)
        self.assertIn("pkgs.gtk4", sway)
        self.assertIn('\"Mod4+i\" = \"exec bootstrap-input-controls\";', sway)
        self.assertIn('for_window [app_id="org.workstation.BootstrapInputControls"] floating enable', sway)
        self.assertIn('"custom/input-controls"', waybar)
        self.assertIn('"on-click" = "bootstrap-input-controls";', waybar)
        self.assertIn("Changes apply immediately", ui)
        self.assertIn("input-actions.json", backend)

    def test_bootstrap_cursor_package_is_shared_but_uses_larger_cursor_size(self):
        cursor = self.read("home/cursor-package.nix")
        bootstrap = self.read("home/bootstrap.nix")
        workstation = self.read("home/workstation.nix")

        self.assertIn("simp1e-cursors", cursor)
        self.assertIn("recolor_xcursor.py", cursor)
        self.assertIn("cursorPackage = import ./cursor-package.nix", bootstrap)
        self.assertIn("size = 48;", bootstrap)
        self.assertIn("simp1eOneDark = import ./cursor-package.nix", workstation)
        self.assertIn("size = 24;", workstation)

    def test_bootstrap_apply_helper_builds_tests_switches_and_rolls_back_only_bootstrap(self):
        helper = self.read("scripts/bootstrap/apply.sh")
        home = self.read("home/bootstrap.nix")
        docs = self.read("docs/bootstrap.md")

        self.assertIn('action="${1:-test}"', helper)
        self.assertIn('nixos-rebuild build --flake "${flake}#bootstrap"', helper)
        self.assertIn('nixos-rebuild test --flake "${flake}#bootstrap"', helper)
        self.assertIn('nixos-rebuild switch --flake "${flake}#bootstrap"', helper)
        self.assertIn("nixos-rebuild switch --rollback", helper)
        self.assertIn("bootstrapApply", home)
        self.assertIn("bootstrap-apply test", docs)
        self.assertIn("bootstrap-apply rollback", docs)

    def test_bootstrap_keeps_network_selection_in_the_standard_networkmanager_applet(self):
        sway = self.read("home/bootstrap-sway.nix")
        waybar = self.read("home/bootstrap-waybar.nix")

        self.assertIn("nm-applet --indicator", sway)
        self.assertIn("pkgs.networkmanagerapplet", waybar)
        self.assertIn('"tray"', waybar)
        self.assertNotIn('"network" = {', waybar)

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
