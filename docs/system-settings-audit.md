# System settings coverage audit

**Review date:** 2026-12-28  
**Branch:** `main`  
**Reviewed HEAD:** `d876a3826446a408a5b4138ec686e2ba0c996fde`

This document maps the approved system-level settings requirements to the active NixOS and Home Manager configuration. It is an inventory, not a claim that the system has been built or runtime-tested.

## Scope and method

The exact labels of the previously discussed 13-category list were not preserved in the available project records. The 13 categories below are therefore reconstructed from the approved requirements and current desktop architecture. They cover system-wide settings, not application-specific preferences. Application settings remain owned by their respective application modules and are deliberately not collected into a global settings application.

The audit followed the active import graph:

`flake.nix` → `hosts/audit/configuration.nix` → `modules/workstation.nix` → `modules/common.nix` and `modules/desktop-wayland.nix`; Home Manager → `home/workstation.nix` → `home/desktop-wayland.nix`, `home/sway.nix`, `home/waybar.nix`, `home/internet.nix`, and `home/connect.nix`.

The current Flake exposes only the deliberately non-deployable `nixosConfigurations.audit`. No activation or physical runtime tests were performed.

## Coverage matrix

| # | Category | Owner / active implementation | Current graphical access | State and gaps |
|---:|---|---|---|---|
| 1 | Network and connections | NixOS NetworkManager; firewall policy in `modules/networking.nix` | Waybar network item opens `nm-connection-editor`; connection status and traffic are shown in the panel | **Partially covered.** Connection editing has a GUI entry point. Advanced NetworkManager settings are delegated to its editor. Firewall policy remains declarative; there is no general firewall GUI. Runtime behavior is unverified. |
| 2 | Sound and audio devices | PipeWire + WirePlumber in `modules/services.nix`; `scripts/waybar/audio.py`; `pavucontrol` | Waybar popup selects default output/input, mutes and sets level; `pavucontrol` provides advanced controls; Audacity is approved for microphone recording | **Partially covered.** Basic device controls are declared; Audacity is a new approved package requirement but is not yet declared in the active profile. PipeWire device discovery, recording source selection and actual capture remain runtime checks. Qpwgraph is optional only if advanced routing is later needed. |
| 3 | Bluetooth | `hardware.bluetooth.enable` in `modules/services.nix`; future Blueman manager | Approved Waybar Bluetooth module will show one glyph (`󰂯` on, `󰂱` connected, `󰂲` off/disabled/no-controller); click opens `blueman-manager`; tooltip shows connected count and device list | **Approved, not implemented.** Bluetooth is enabled, but Waybar has no Bluetooth module and Blueman is not active. Plan: native Waybar Bluetooth module plus `services.blueman.enable`; no separate tray applet and no connection count beside the single glyph. |
| 4 | Displays and monitors | Sway; `scripts/waybar/display_config.py`; per-device brightness in `scripts/waybar/brightness.py` | Existing CLI manages mode, scale, EDID identity and position. A future graphical editor will show draggable monitor rectangles and relative placement, like Windows Display Settings | **Partially covered; GUI gap.** Preserve the current `workstation-display` CLI and EDID-based state at `$XDG_CONFIG_HOME/workstation/displays.json`. The future GUI must edit this same backend/state, support logical relative positioning (thereby controlling where the pointer crosses between monitors), mode/refresh, scale, rotation and mirror/extend where supported, and offer apply/confirm with automatic rollback. `nwg-displays` is a candidate/reference, not a drop-in: its connector-based output-file workflow must not create a competing state source. Hardware identity still awaits the physical target. |
| 5 | Power, idle and screen lock | NixOS `power-profiles-daemon`; Sway + `swayidle`/`swaylock`; user systemd services | Waybar opens the available power-profile menu. Locking is available through Super+L; idle lock is automatic | **Partially covered.** Power-profile selection and the approved lock/idle behavior are represented. There is no comprehensive GUI for sleep, lid, battery or idle policy. Physical suspend/resume and display power behavior require runtime acceptance. |
| 6 | Keyboard, layouts and system remapping | `keyd` owns Right Alt and Menu/Help remaps; Sway owns global shortcuts, US/RU layout switching and held-scroll actions | Waybar displays the current keyboard layout. Shortcuts operate directly; no settings GUI edits their configuration | **Partially covered; planned panel deferred.** Most behavior is declarative. The separate panel with independent switches for the approved input actions is explicitly deferred until its backend handlers exist. Do not move Sway- or application-owned shortcuts into that panel. |
| 7 | Mouse and pointer | Sway pointer input configuration; Sway bindings and `workstation-scroll` helper | No general pointer-settings GUI is declared | **Gap / declarative-only.** Flat acceleration profile and zero pointer acceleration are configured. XButton held-scroll behavior is implemented through Sway/helper bindings. Sensitivity, button remapping and per-device adjustment have no general GUI. Hardware-specific validation is pending. |
| 8 | Windows, workspaces and focus behavior | Sway; `scripts/sway/window_rules.py`; `scripts/sway/window_switcher.py` | Waybar switches workspaces; keyboard shortcuts control tiling, floating, focus and the monitor-local window switcher | **Partially covered.** Core behavior is declarative and the custom window-rule state is mutable under `$XDG_STATE_HOME/sway/window-rules.json`. There is no full graphical editor for compositor/window behavior. The existing workflow is intentionally keyboard-first. |
| 9 | Appearance, theme, fonts, icons and cursor | Stylix + central palette in `home/theme.nix`; Home Manager GTK/Qt targets and cursor/icon declarations | No general appearance settings GUI. Current profile is Atom One Dark | **Declarative-only, with a planned CLI.** The palette and assets are centrally configured. Theme listing/selection and safe generation switching are requirements, but the `theme list/current/<theme-id>` command and Flake variants are not implemented. Do not create a second independent palette editor. |
| 10 | Wallpaper and background | Sway + `swaybg`; `scripts/sway/wallpaper.py` | CLI supports image/solid-color selection, current state and reset; no graphical picker is declared | **Partially covered; GUI gap.** Selection is independent from Stylix and persisted in `$XDG_STATE_HOME/workstation-wallpaper/selection.json`. A graphical image/color selector is not present. |
| 11 | Notifications and desktop alerts | Dunst is enabled in active `home/sway.nix`; helper scripts use `libnotify` | Dunst provides session notifications; detailed notification preferences do not have a dedicated settings GUI | **Declared in the active Home Manager module; runtime pending.** Earlier audit wording claiming Dunst was absent was incorrect. Verify styling, actions and behavior on the physical Wayland session. |
| 12 | Privacy, security and device access | NixOS firewall; Polkit integration and LXQt PolicyKit agent; PipeWire microphone state; Waybar camera status helper; Kamoso approved as camera UI | Waybar shows camera state/details and microphone controls; Kamoso will provide preview/photo/video capture | **Partially covered.** Kamoso is approved but not yet active. Camera status remains informational; safe block/unblock is still not implemented. Kamoso does not replace privacy controls and must not be described as a camera permission dashboard. |
| 13 | Panel, tray and quick system controls | Waybar; custom scripts under `scripts/waybar/`; user systemd services | The panel is the primary quick-control surface. Tray overflow has toggle/manage entry points; timer, stopwatch, network, audio, brightness, power, recording and device status are represented | **Substantial implementation, runtime pending.** This is a quick-control surface, not a settings center. User-managed tray placement, popup behavior, single-main-monitor placement and hardware-dependent modules still need physical runtime validation. |

| 14 | Removable storage | No active `services.udisks2` or `udiskie` declaration found | Approved future `udiskie` tray menu for explicit mount, unmount and safe eject; mounted volumes are browsed in Yazi | **Gap; solution selected, not implemented.** Add UDisks2 plus `udiskie`, with automatic mounting disabled initially, user notifications and Polkit authorization. Keep Yazi as the only file manager. Runtime-test USB and card-reader devices on the physical host. |

## Cross-cutting findings

1. **There is no general-purpose system settings center.** The active profile combines Sway, Waybar, specialized tools and declarative NixOS/Home Manager modules. Vicinae is a launcher/search surface, not a substitute for a system settings application.
2. **The strongest existing GUI coverage is network, audio, microphone, brightness and power-profile selection.** These are entry points for specific operations, not comprehensive settings pages. Audacity is approved for recording but is not yet installed; Qpwgraph remains optional.
3. **The clearest missing GUI areas are Bluetooth management, removable media and display layout/scaling.** Bluetooth and removable-media solutions are selected but not implemented. Wallpaper and general pointer/window/theme settings are also mostly CLI- or configuration-driven.
4. **Distinguish approved decisions from active declarations.** In particular, Blueman, UDisks2/udiskie, Kamoso and Audacity are approved additions but are not yet declared in the active profile. Dunst, in contrast, is already declared in active `home/sway.nix`; runtime acceptance remains pending.
5. **Do not build a monolithic custom settings application.** Prefer the owning subsystem's GUI where one exists; otherwise retain the declarative configuration or add a small, narrowly scoped control only when it fills a demonstrated gap.
6. **Keep mutable runtime choices outside the Nix Store.** Network connections, display selections, wallpaper selection, window rules and user-managed tray state should remain in their designated mutable locations. System policy and reproducible defaults remain in NixOS/Home Manager.
7. **Application-specific settings are out of scope for this matrix.** Chrome, Firefox, Crow Translate, OBS, Okular, VS Code and other applications retain their own settings interfaces and migration paths.

## Suggested order for the next audit/implementation pass

1. Add the Bluetooth Waybar module and Blueman manager; validate discovery, pairing and connect/disconnect.
2. Add UDisks2 and udiskie in manual-mount mode; validate mount, unmount, eject, notifications and access from Yazi.
3. Add Kamoso and Audacity as package-only applications; verify camera preview/capture and microphone recording on the physical host.
4. Design and implement the Windows-like display-layout GUI by integrating it with the existing EDID-based `workstation-display` state/backend; do not add a competing output configuration path.
5. Review camera privacy controls and the deferred input-control panel only after confirming that their underlying safe backends exist. Keep wallpaper, theme and other reproducible policy in their owning declarative/CLI systems.

## Validation limits

- Source and active imports were checked against HEAD `177dda5e06a98bfe6efddf242d51f80ac3797ae8`; the 31-commit range beyond `verified_code_revision` contains documentation, workflow and workstation-CLI/test changes, not changes to the active desktop modules.
- The new Bluetooth, removable-storage, camera, microphone-recording and display-GUI choices in this revision are requirements only; no Nix source was changed by this decision update.
- This audit does not establish successful Nix evaluation, package builds, GUI launch, hardware support or physical runtime acceptance.
- Do not boot, activate, test or roll back through `nixosConfigurations.audit`.
