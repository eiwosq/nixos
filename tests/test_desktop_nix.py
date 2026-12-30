"""Static regression checks for the Wayland desktop Home Manager modules."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
KITTY = (ROOT / "home" / "kitty.nix").read_text(encoding="utf-8")
DESKTOP = (ROOT / "home" / "desktop-wayland.nix").read_text(encoding="utf-8")
SWAY = (ROOT / "home" / "sway.nix").read_text(encoding="utf-8")
ZSH = (ROOT / "home" / "zsh.nix").read_text(encoding="utf-8")
YAZI = (ROOT / "home" / "yazi.nix").read_text(encoding="utf-8")


class ThemeFrameworkRemovalTests(unittest.TestCase):
    def test_stylix_is_not_an_active_dependency_or_module_reference(self):
        paths = (
            ROOT / "flake.nix",
            ROOT / "modules" / "workstation.nix",
            ROOT / "modules" / "theme.nix",
            ROOT / "home" / "workstation.nix",
            ROOT / "home" / "browsers.nix",
            ROOT / "home" / "editor.nix",
            ROOT / "home" / "vscode" / "settings.json",
        )
        for path in paths:
            with self.subTest(path=path.name):
                self.assertNotIn("stylix", path.read_text(encoding="utf-8").lower())

    def test_system_theme_resources_remain_available_without_stylix(self):
        theme = (ROOT / "modules" / "theme.nix").read_text(encoding="utf-8")
        desktop = (ROOT / "modules" / "desktop" / "wayland.nix").read_text(encoding="utf-8")
        self.assertIn("nerd-fonts.fira-code", theme)
        self.assertIn("noto-fonts-color-emoji", desktop)
        self.assertIn("noto-fonts", desktop)
        self.assertIn('environment.etc."workstation/theme".text', theme)

    def test_sway_and_dunst_keep_their_local_configuration(self):
        self.assertIn('separator_color = "frame";', SWAY)
        self.assertIn("colors = {", SWAY)
        self.assertNotIn("colors = lib.mkForce {", SWAY)
        self.assertIn("size = 10.0;", SWAY)


class KittyConfigurationTests(unittest.TestCase):
    def test_kitty_is_part_of_the_wayland_profile(self):
        self.assertIn("./kitty.nix", DESKTOP)
        self.assertIn("programs.kitty = {", KITTY)
        self.assertIn("enable = true;", KITTY)

    def test_kitty_uses_the_shared_one_dark_palette_and_font(self):
        self.assertIn('theme = import ./theme.nix;', KITTY)
        self.assertIn('name = "FiraCode Nerd Font Mono";', KITTY)
        self.assertIn('background = theme.background;', KITTY)
        self.assertIn('foreground = theme.foreground;', KITTY)
        self.assertIn('active_border_color = theme.activeBorder;', KITTY)

    def test_kitty_uses_explicit_font_size_without_a_theme_framework(self):
        workstation = (ROOT / "home" / "workstation.nix").read_text(encoding="utf-8")
        self.assertNotIn("stylix", workstation.lower())
        self.assertIn("size = 10;", KITTY)

    def test_kitty_background_opacity_is_explicit_and_opaque(self):
        self.assertIn('background_opacity = "1.000000";', KITTY)

    def test_kitty_terminal_behavior_is_configured(self):
        for setting in (
            'linux_display_server = "wayland";',
            'disable_ligatures = "always";',
            'cursor_shape = "beam";',
            'cursor_blink_interval = 0;',
            'scrollback_lines = 100000;',
            'scrollbar = "never";',
            'copy_on_select = "no";',
            'confirm_os_window_close = -1;',
            'enabled_layouts = "splits,tall,grid,stack";',
            'tab_bar_min_tabs = 2;',
        ):
            with self.subTest(setting=setting):
                self.assertIn(setting, KITTY)

    def test_required_kitty_keybindings_are_present(self):
        for binding in (
            '"ctrl+n" = "new_tab_with_cwd";',
            '"ctrl+w" = "close_tab";',
            '"ctrl+tab" = "next_tab";',
            '"ctrl+shift+tab" = "previous_tab";',
            '"ctrl+c" = "copy_or_interrupt";',
            '"ctrl+v" = "paste_from_clipboard";',
            '"ctrl+f" = "search_scrollback";',
            '"ctrl+alt+v" = "launch --location=vsplit --cwd=current";',
            '"ctrl+alt+h" = "launch --location=hsplit --cwd=current";',
            '"ctrl+alt+left" = "neighboring_window left";',
            '"ctrl+alt+down" = "neighboring_window down";',
        ):
            with self.subTest(binding=binding):
                self.assertIn(binding, KITTY)

    def test_codex_opens_in_new_os_window_at_current_cwd(self):
        self.assertIn(
            '"ctrl+alt+shift+c" = "launch --type=os-window --cwd=current --title=Codex codex";',
            KITTY,
        )

    def test_zsh_shell_integration_uses_the_no_cursor_mode(self):
        self.assertIn('mode = "no-cursor";', KITTY)
        self.assertIn("enableZshIntegration = true;", KITTY)

    def test_sway_does_not_duplicate_home_manager_owned_packages(self):
        package_block = SWAY.split("home.packages = with pkgs; [", 1)[1].split("];", 1)[0]
        self.assertNotIn("kitty", package_block)
        self.assertNotIn("yazi", package_block)
        self.assertNotIn("workstation-recording", package_block)


    def test_kitty_yields_yazi_native_keybindings(self):
        for key in ("ctrl+c", "ctrl+n", "ctrl+w", "ctrl+f"):
            with self.subTest(key=key):
                self.assertIn(
                    f"map --when-focus-on var:in_yazi {key}",
                    KITTY,
                )


class YaziKittyIntegrationTests(unittest.TestCase):
    def test_yazi_wrapper_sets_and_clears_kitty_user_variable(self):
        self.assertIn("SetUserVar=in_yazi=MQ==", YAZI)
        self.assertIn("SetUserVar=in_yazi", YAZI)
        self.assertIn('if [ -n "$KITTY_WINDOW_ID" ]; then', YAZI)
        self.assertIn("trap 'printf", YAZI)
        self.assertIn("' EXIT", YAZI)

    def test_yazi_wrapper_keeps_the_selected_runtime_dependencies(self):
        for package in ("exiftool", "ouch", "wl-clipboard", "nsxiv", "mpv"):
            with self.subTest(package=package):
                self.assertIn(package, YAZI)
        self.assertIn('name = "yazi-workstation";', YAZI)
        self.assertIn('substituteInPlace "$out/bin/yazi"', YAZI)


class ZshWaylandHelperTests(unittest.TestCase):
    def test_reveal_uses_yazi_in_kitty_not_a_second_file_manager(self):
        self.assertIn('kitty --directory "$directory" yazi', ZSH)
        self.assertNotIn("thunar", ZSH)

    def test_clipboard_helper_uses_wayland_clipboard(self):
        self.assertIn("wl-copy < \"$1\"", ZSH)
        self.assertIn("wl-copy", ZSH)
        self.assertNotIn("xclip", ZSH)




class PointerDisplayWallpaperConfigurationTests(unittest.TestCase):
    def test_window_switcher_uses_pointer_aware_wayland_client(self):
        self.assertIn("pkgs.wl-find-cursor", SWAY)
        switcher = (ROOT / "scripts" / "sway" / "window_switcher.py").read_text(encoding="utf-8")
        self.assertIn('["wl-find-cursor", "-p"]', switcher)
        self.assertIn("output_at_position(outputs, x, y)", switcher)

    def test_waybar_keeps_panel_off_when_explicit_main_output_is_missing(self):
        runner = (ROOT / "scripts" / "waybar" / "runner.py").read_text(encoding="utf-8")
        self.assertIn("configured main output is unavailable or ambiguous", runner)
        self.assertIn("return None", runner)

    def test_sway_includes_mutable_output_config(self):
        self.assertIn("sway/outputs.conf", SWAY)
        self.assertIn("ensureSwayOutputConfig", SWAY)

    def test_wallpaper_service_is_independent_of_stylix(self):
        self.assertIn("workstation-wallpaper.service", SWAY)
        self.assertIn("pkgs.swaybg", SWAY)
        self.assertIn("WORKSTATION_DEFAULT_WALLPAPER_COLOR", SWAY)

    def test_cursor_profile_uses_generated_one_dark_theme(self):
        self.assertIn('name = "Simp1e-One-Dark";', WORKSTATION)
        self.assertIn("simp1eOneDark", WORKSTATION)


WORKSTATION = (ROOT / "home" / "workstation.nix").read_text(encoding="utf-8")

if __name__ == "__main__":
    unittest.main()
