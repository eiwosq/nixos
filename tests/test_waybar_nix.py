"""Static regression checks for the Waybar Nix module."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "home" / "waybar.nix").read_text(encoding="utf-8")
MANAGER_SOURCE = (ROOT / "scripts" / "waybar" / "popup_manager.py").read_text(encoding="utf-8")
SWAY_SOURCE = (ROOT / "scripts" / "waybar" / "popup_sway.py").read_text(encoding="utf-8")
GEOMETRY_SOURCE = (ROOT / "scripts" / "waybar" / "popup_geometry.py").read_text(encoding="utf-8")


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
        self.assertNotIn("trayHost", services)
        self.assertNotIn("workstation-waybar-tray.service", services)
        self.assertNotIn(r"\${runner}", services)
        self.assertNotIn(r"\${trayHost}", services)

    def test_shell_parameter_expansion_remains_literal_for_the_shell(self):
        self.assertIn("''\\${1:-}", SOURCE)
        self.assertIn("''\\${PYTHONPATH:+:$PYTHONPATH}", SOURCE)

    def test_empty_hardware_modules_are_hidden(self):
        config_start = SOURCE.index("  config = {")
        config_end = SOURCE.index("\nin\n{", config_start)
        config = SOURCE[config_start:config_end]

        for name in (
            "custom/docker",
            "custom/gpu",
            "custom/camera",
            "custom/brightness",
            "custom/battery",
        ):
            with self.subTest(module=name):
                start = config.index('"' + name + '" = {')
                end = config.index("\n    };", start)
                self.assertIn('"hide-empty-text" = true;', config[start:end])

    def test_battery_widget_opens_available_power_profiles(self):
        config_start = SOURCE.index("  config = {")
        config_end = SOURCE.index("\nin\n{", config_start)
        config = SOURCE[config_start:config_end]
        start = config.index('"custom/battery" = {')
        end = config.index("\n    };", start)

        self.assertIn('workstation-popup power-profile', config[start:end])

    def test_waybar_uses_the_approved_module_order(self):
        self.assertIn('"custom/syncthing"\n      "custom/phone"\n      "cpu"', SOURCE)
        self.assertIn('"custom/timer"\n      "custom/stopwatch"\n      "custom/music"', SOURCE)
        self.assertIn('"custom/recording"\n      "custom/microphone"\n      "custom/camera"', SOURCE)

    def test_waybar_click_interactions_follow_the_approved_owners(self):
        self.assertIn('"on-click" = "wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle";', SOURCE)
        self.assertIn('"on-click-right" = "workstation-popup microphone";', SOURCE)
        self.assertIn('"on-click" = "workstation-popup calendar";', SOURCE)
        self.assertIn('"on-click" = "kdeconnect-app";', SOURCE)

    def test_workspace_module_is_a_single_noninteractive_current_indicator(self):
        config_start = SOURCE.index("  config = {")
        config_end = SOURCE.index("\nin\n{", config_start)
        config = SOURCE[config_start:config_end]
        start = config.index('"sway/workspaces" = {')
        end = config.index("\n    };", start)
        workspace = config[start:end]

        self.assertIn('"all-outputs" = true;', workspace)
        self.assertIn('"current-only" = true;', workspace)
        self.assertIn('"disable-click" = true;', workspace)
        self.assertIn('"disable-scroll" = true;', workspace)

    def test_music_module_has_a_persistent_no_track_state(self):
        self.assertIn('"custom/music" = {', SOURCE)
        self.assertIn('exec = "${music}/bin/workstation-music";', SOURCE)
        self.assertNotIn('"format-stopped" = "";', SOURCE)

    def test_waybar_group_dividers_use_the_shared_muted_color(self):
        self.assertIn('border-left: 1px solid ${theme.muted};', SOURCE)


class WaybarPopupIntegrationTests(unittest.TestCase):
    def test_pinned_waybar_build_includes_module_geometry_patch(self):
        self.assertIn('assert pkgs.waybar.version == "0.16.0";', SOURCE)
        self.assertIn(
            "../patches/waybar/0001-export-module-geometry-to-event-commands.patch",
            SOURCE,
        )
        self.assertIn(
            "../patches/waybar/0004-auto-width-tray-overflow.patch",
            SOURCE,
        )
        runner_start = SOURCE.index('  runner = pkgs.writeShellApplication {')
        runner_end = SOURCE.index('\n  # GTK4 is used for popup windows and the SNI model', runner_start)
        runner = SOURCE[runner_start:runner_end]
        self.assertIn("waybarWithPopupContext", runner)
        self.assertNotIn("      waybar\n", runner)

    def test_bluetooth_popup_is_registered_after_network_rate(self):
        config_start = SOURCE.index("  config = {")
        config_end = SOURCE.index("\nin\n{", config_start)
        config = SOURCE[config_start:config_end]
        self.assertIn(
            '"custom/network-rate"\n      "custom/bluetooth"\n      "pulseaudio"',
            config,
        )
        self.assertIn('"custom/bluetooth" = {', config)
        self.assertIn('exec = "workstation-bluetooth status --waybar";', config)
        self.assertIn('"on-click" = "workstation-popup bluetooth";', config)
        self.assertNotIn("bluetoothPopup", SOURCE)

    def test_popup_client_is_packaged_without_rewiring_existing_modules(self):
        self.assertIn('name = "workstation-popup";', SOURCE)
        self.assertIn("../scripts/waybar/popup_client.py", SOURCE)
        packages = SOURCE.split("  home.packages = [", 1)[1].split("  ];", 1)[0]
        self.assertIn("popupClient", packages)
        client = (ROOT / "scripts" / "waybar" / "popup_client.py").read_text(encoding="utf-8")
        self.assertIn('"audio-output", "microphone", "brightness", "power-profile", "timer", "calendar"', client)
        self.assertIn('"on-click" = "workstation-popup bluetooth";', SOURCE)

    def test_popup_client_and_manager_allowlists_match(self):
        client = (ROOT / "scripts" / "waybar" / "popup_client.py").read_text(encoding="utf-8")
        for view in (
            "diagnostic", "bluetooth", "audio-output", "microphone",
            "brightness", "power-profile", "timer", "calendar", "recording", "music", "network", "tray",
        ):
            with self.subTest(view=view):
                self.assertIn(f'"{view}"', client)
                self.assertIn(f'"{view}"', MANAGER_SOURCE)

    def test_music_manager_uses_the_shared_popup_manager(self):
        self.assertIn('"music": lambda request, context, notify:', MANAGER_SOURCE)
        self.assertIn("build_music_view", MANAGER_SOURCE)
        self.assertIn('"on-click-right" = "workstation-popup music";', SOURCE)
        system_views = (ROOT / "scripts" / "waybar" / "system_views.py").read_text(encoding="utf-8")
        self.assertIn("class MusicView(", system_views)

    def test_network_manager_uses_the_shared_popup(self):
        self.assertIn('"network": lambda request, context, notify:', MANAGER_SOURCE)
        self.assertIn("build_network_view", MANAGER_SOURCE)
        self.assertIn('"on-click" = "workstation-popup network";', SOURCE)
        self.assertIn("pkgs.networkmanager", SOURCE)
        self.assertIn("class NetworkView(", (ROOT / "scripts" / "waybar" / "system_views.py").read_text(encoding="utf-8"))

    def test_tray_is_owned_by_the_shared_gtk4_popup_manager(self):
        self.assertIn('"tray": lambda request, context, notify:', MANAGER_SOURCE)
        self.assertIn('build_tray_view', MANAGER_SOURCE)
        self.assertIn('SUPPORTED_VIEWS', (ROOT / "scripts" / "waybar" / "popup_client.py").read_text(encoding="utf-8"))
        self.assertIn('"on-click" = "workstation-popup tray";', SOURCE)
        self.assertIn('"custom/tray-overflow"\n      "tray"', SOURCE)
        self.assertIn('color: ${theme.muted};', SOURCE)
        self.assertNotIn('"custom/power-profile"', SOURCE)
        self.assertIn("../patches/waybar/0002-match-tray-ignore-identities-exactly.patch", SOURCE)
        self.assertIn("../patches/waybar/0003-tray-drag-and-drop.patch", SOURCE)
        self.assertIn("../patches/waybar/0004-auto-width-tray-overflow.patch", SOURCE)
        overflow_patch = (ROOT / "patches" / "waybar" / "0004-auto-width-tray-overflow.patch").read_text(encoding="utf-8")
        self.assertIn("getAvailableWidthForModule", overflow_patch)
        self.assertIn("updateOverflow", overflow_patch)
        self.assertIn("auto-hidden.json", overflow_patch)
        self.assertIn("isAvailableForTray", overflow_patch)
        tray_view = (ROOT / "scripts" / "waybar" / "tray_view.py").read_text(encoding="utf-8")
        tray_menu = (ROOT / "scripts" / "waybar" / "tray_menu.py").read_text(encoding="utf-8")
        self.assertIn("load_auto_hidden(self.output_name)", tray_view)
        self.assertIn("is_menu_update_signal(signal_name)", tray_view)
        self.assertIn('"LayoutUpdated"', tray_menu)
        self.assertIn('"ItemsPropertiesUpdated"', tray_menu)
        self.assertIn("trayStateCommand", SOURCE)
        self.assertNotIn("trayHost", SOURCE)
        self.assertNotIn("workstation-waybar-tray.service", SOURCE)
        self.assertIn("save_overflow_count(len(hidden))", (ROOT / "scripts" / "waybar" / "tray_view.py").read_text(encoding="utf-8"))

    def test_system_controls_use_shared_gtk4_popup_views(self):
        for view in (
            "audio-output", "microphone", "brightness",
            "power-profile", "timer", "calendar", "recording",
        ):
            with self.subTest(view=view):
                self.assertIn(f'"{view}": lambda request, context, notify:', MANAGER_SOURCE)
        self.assertIn("system_views", MANAGER_SOURCE)
        self.assertIn("pkgs.wireplumber", SOURCE)
        self.assertIn("pkgs.pulseaudio", SOURCE)
        microphone_meter = (ROOT / "scripts" / "waybar" / "microphone_meter.py").read_text(encoding="utf-8")
        self.assertIn('"parec"', microphone_meter)
        self.assertIn("pcm_rms_percent", microphone_meter)
        system_views = (ROOT / "scripts" / "waybar" / "system_views.py").read_text(encoding="utf-8")
        self.assertIn("Gtk.LevelBar.new_for_interval", system_views)
        self.assertIn("MicrophoneLevelMonitor", system_views)
        self.assertIn("pkgs.brightnessctl", SOURCE)
        self.assertIn("pkgs.ddcutil", SOURCE)
        self.assertIn("pkgs.power-profiles-daemon", SOURCE)
        self.assertIn('"on-click-right" = "${panel}/bin/workstation-panel timer popup";', SOURCE)
        self.assertIn('"on-click" = "workstation-popup audio-output";', SOURCE)
        self.assertIn('"on-click" = "workstation-popup brightness";', SOURCE)
        self.assertIn('"on-click-right" = "workstation-recording right-click";', SOURCE)

    def test_gtk4_layer_shell_probe_is_packaged(self):
        self.assertIn("pkgs.gtk4-layer-shell", SOURCE)
        self.assertIn("pkgs.gtk4", SOURCE)
        self.assertIn("name = \"workstation-popup-probe\";", SOURCE)
        packages = SOURCE.split("  home.packages = [", 1)[1].split("  ];", 1)[0]
        self.assertIn("popupProbe", packages)


    def test_popup_manager_is_packaged_and_started_with_sway(self):
        self.assertIn('name = "workstation-waybar-popup-manager";', SOURCE)
        self.assertIn("../scripts/waybar/popup_manager.py", SOURCE)
        self.assertIn('export WORKSTATION_THEME_BACKGROUND="${theme.background}"', SOURCE)

        packages = SOURCE.split("  home.packages = [", 1)[1].split("  ];", 1)[0]
        self.assertIn("popupManager", packages)

        services = SOURCE.split("  systemd.user.services = {", 1)[1]
        popup_service = services.split("    workstation-waybar = {", 1)[0]
        self.assertIn('ExecStart = "${popupManager}/bin/workstation-waybar-popup-manager";', popup_service)
        self.assertIn('PartOf = [ "sway-session.target" ];', popup_service)
        self.assertIn('Install.WantedBy = [ "sway-session.target" ];', popup_service)
        self.assertIn('"bluetooth": self._build_bluetooth_view', MANAGER_SOURCE)
        self.assertIn('"on-click" = "workstation-popup bluetooth";', SOURCE)

    def test_popup_manager_uses_measured_content_and_sway_work_area(self):
        self.assertIn("content.measure(", MANAGER_SOURCE)
        self.assertIn("notify_content_changed", MANAGER_SOURCE)
        self.assertIn("def _queue_content_layout(", MANAGER_SOURCE)
        self.assertIn("def _relayout_active_content(", MANAGER_SOURCE)
        self.assertIn("generation != self._view_generation", MANAGER_SOURCE)
        self.assertIn("self._view_generation = next_view_generation", MANAGER_SOURCE)
        self.assertIn("# Invalidate any work-area query started against the previous", MANAGER_SOURCE)
        self.assertIn("Gtk4LayerShell.set_exclusive_zone(window, -1)", MANAGER_SOURCE)
        self.assertIn('window.connect("map", self._on_window_mapped', MANAGER_SOURCE)
        self.assertIn("set_max_content_height", MANAGER_SOURCE)
        self.assertIn("query_workspace_area(", MANAGER_SOURCE)
        self.assertIn("watch_workspace_geometry(", MANAGER_SOURCE)
        self.assertIn("rebase_context_to_output(", MANAGER_SOURCE)
        self.assertIn("parse_workspace_area(", SWAY_SOURCE)
        self.assertIn('check=False,', SWAY_SOURCE)
        self.assertIn("Sway event subscription ended unexpectedly", SWAY_SOURCE)
        self.assertIn("will retry in 2 seconds", MANAGER_SOURCE)
        self.assertIn("usable_area=usable_area", MANAGER_SOURCE)
        self.assertIn("def rebase_context_to_output(", GEOMETRY_SOURCE)
        self.assertIn("monitor.is_valid()", MANAGER_SOURCE)
        self.assertIn("self._active_usable_area == usable_area", MANAGER_SOURCE)
        self.assertIn("self._reposition_gate.begin(generation)", MANAGER_SOURCE)
        self.assertIn("self._reposition_gate.finish(generation)", MANAGER_SOURCE)
        self.assertIn("if any(existing is monitor for existing in self._connected_monitors)", MANAGER_SOURCE)
        self.assertIn("same_view_owner(self._active_request, request)", MANAGER_SOURCE)
        self.assertIn("def _reposition_active_surface(", MANAGER_SOURCE)
        self.assertIn("Gtk4LayerShell.set_monitor(self._surface.window, monitor)", MANAGER_SOURCE)
        self.assertIn("surface.window.set_default_size(placement.width, placement.height)", MANAGER_SOURCE)
        self.assertIn("surface.resize_retries >= 5", MANAGER_SOURCE)
        self.assertIn("allocated popup width is below the content's minimum width", MANAGER_SOURCE)
        self.assertIn("allocated popup cannot satisfy the minimum shell height", MANAGER_SOURCE)
        self.assertIn("self._surface.requested_size is not None", MANAGER_SOURCE)
        self.assertIn("self._allocation_watch_window is not window", MANAGER_SOURCE)
        self.assertIn("GLib.idle_add(self._schedule_reposition)", MANAGER_SOURCE)
        self.assertIn("class PopupView:", MANAGER_SOURCE)
        self.assertIn("def _close_view(", MANAGER_SOURCE)
        self.assertIn("self._close_view(old_surface.view)", MANAGER_SOURCE)
        self.assertIn("self._close_view(surface.view)", MANAGER_SOURCE)

        manager_start = SOURCE.index("  popupManager = pkgs.writeShellApplication {")
        manager_end = SOURCE.index("\n  config = {", manager_start)
        manager = SOURCE[manager_start:manager_end]
        self.assertIn("pkgs.sway", manager)
        self.assertIn("pkgs.bluez", manager)
        self.assertIn("pkgs.blueman", manager)



if __name__ == "__main__":
    unittest.main()
