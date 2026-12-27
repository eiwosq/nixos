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
| 2 | Sound and audio devices | PipeWire + WirePlumber in `modules/services.nix`; `scripts/waybar/audio.py` | Waybar popup can select the default output/input, mute and set level; `pavucontrol` provides advanced controls | **Partially covered.** The active design has usable GUI controls for common device operations. Audio service configuration remains declarative. Runtime device discovery and switching are unverified. |
| 3 | Bluetooth | NixOS `hardware.bluetooth.enable` | No dedicated Bluetooth manager or settings entry point is declared in the active profile | **Gap.** Bluetooth support is enabled, but pairing, device selection and adapter settings have no identified GUI in the active configuration. KDE Connect is a separate device-integration application, not a Bluetooth settings manager. |
| 4 | Displays and monitors | Sway; `scripts/waybar/display_config.py`; per-device brightness in `scripts/waybar/brightness.py` | Brightness has a Waybar/YAD control. Display mode, scale, position and output selection are managed through a custom CLI utility | **Partially covered; major GUI gap.** Display state is stored in `$XDG_CONFIG_HOME/workstation/displays.json` and rendered into Sway's `outputs.conf`. There is no graphical display-layout editor in the active profile. Stable monitor identity and main-output selection await physical hardware. Software dimming below hardware minimum is not implemented. |
| 5 | Power, idle and screen lock | NixOS `power-profiles-daemon`; Sway + `swayidle`/`swaylock`; user systemd services | Waybar opens the available power-profile menu. Locking is available through Super+L; idle lock is automatic | **Partially covered.** Power-profile selection and the approved lock/idle behavior are represented. There is no comprehensive GUI for sleep, lid, battery or idle policy. Physical suspend/resume and display power behavior require runtime acceptance. |
| 6 | Keyboard, layouts and system remapping | `keyd` owns Right Alt and Menu/Help remaps; Sway owns global shortcuts, US/RU layout switching and held-scroll actions | Waybar displays the current keyboard layout. Shortcuts operate directly; no settings GUI edits their configuration | **Partially covered; planned panel deferred.** Most behavior is declarative. The separate panel with independent switches for the approved input actions is explicitly deferred until its backend handlers exist. Do not move Sway- or application-owned shortcuts into that panel. |
| 7 | Mouse and pointer | Sway pointer input configuration; Sway bindings and `workstation-scroll` helper | No general pointer-settings GUI is declared | **Gap / declarative-only.** Flat acceleration profile and zero pointer acceleration are configured. XButton held-scroll behavior is implemented through Sway/helper bindings. Sensitivity, button remapping and per-device adjustment have no general GUI. Hardware-specific validation is pending. |
| 8 | Windows, workspaces and focus behavior | Sway; `scripts/sway/window_rules.py`; `scripts/sway/window_switcher.py` | Waybar switches workspaces; keyboard shortcuts control tiling, floating, focus and the monitor-local window switcher | **Partially covered.** Core behavior is declarative and the custom window-rule state is mutable under `$XDG_STATE_HOME/sway/window-rules.json`. There is no full graphical editor for compositor/window behavior. The existing workflow is intentionally keyboard-first. |
| 9 | Appearance, theme, fonts, icons and cursor | Stylix + central palette in `home/theme.nix`; Home Manager GTK/Qt targets and cursor/icon declarations | No general appearance settings GUI. Current profile is Atom One Dark | **Declarative-only, with a planned CLI.** The palette and assets are centrally configured. Theme listing/selection and safe generation switching are requirements, but the `theme list/current/<theme-id>` command and Flake variants are not implemented. Do not create a second independent palette editor. |
| 10 | Wallpaper and background | Sway + `swaybg`; `scripts/sway/wallpaper.py` | CLI supports image/solid-color selection, current state and reset; no graphical picker is declared | **Partially covered; GUI gap.** Selection is independent from Stylix and persisted in `$XDG_STATE_HOME/workstation-wallpaper/selection.json`. A graphical image/color selector is not present. |
| 11 | Notifications and desktop alerts | Approved requirements name Dunst; helper scripts use `libnotify` where needed | No active Dunst configuration or notification-settings GUI was found in the traced import graph | **Gap / active declaration not confirmed.** The requirement exists, but the current active modules inspected do not declare Dunst. Notification daemon installation, styling, behavior and controls need reconciliation before claiming coverage. |
| 12 | Privacy, security and device access | NixOS firewall; Polkit integration and LXQt PolicyKit agent startup; PipeWire microphone state; camera status helper in Waybar | Microphone mute/device selection is available in Waybar. Camera status is displayed; right-click opens details | **Partially covered; important gap.** There is no general permissions/privacy dashboard. The camera module does not currently expose the approved left-click safe block/unblock action. Camera detection is informational and must not be presented as complete surveillance/user detection. Firewall and privileged policy remain declarative. |
| 13 | Panel, tray and quick system controls | Waybar; custom scripts under `scripts/waybar/`; user systemd services | The panel is the primary quick-control surface. Tray overflow has toggle/manage entry points; timer, stopwatch, network, audio, brightness, power, recording and device status are represented | **Substantial implementation, runtime pending.** This is a quick-control surface, not a settings center. User-managed tray placement, popup behavior, single-main-monitor placement and hardware-dependent modules still need physical runtime validation. |

## Cross-cutting findings

1. **There is no general-purpose system settings center.** The active profile combines Sway, Waybar, specialized tools and declarative NixOS/Home Manager modules. Vicinae is a launcher/search surface, not a substitute for a system settings application.
2. **The strongest existing GUI coverage is network, audio, microphone, brightness and power-profile selection.** These are entry points for specific operations, not comprehensive settings pages.
3. **The clearest missing GUI areas are Bluetooth management and display layout/scaling.** Wallpaper and general pointer/window/theme settings are also mostly CLI- or configuration-driven.
4. **Some requirements are not yet active declarations.** In particular, Dunst is named in the requirements but was not found in the active modules inspected. A requirement must not be reported as implemented merely because it appears in `docs/requirements.md`.
5. **Do not build a monolithic custom settings application.** Prefer the owning subsystem's GUI where one exists; otherwise retain the declarative configuration or add a small, narrowly scoped control only when it fills a demonstrated gap.
6. **Keep mutable runtime choices outside the Nix Store.** Network connections, display selections, wallpaper selection, window rules and user-managed tray state should remain in their designated mutable locations. System policy and reproducible defaults remain in NixOS/Home Manager.
7. **Application-specific settings are out of scope for this matrix.** Chrome, Firefox, Crow Translate, OBS, Okular, VS Code and other applications retain their own settings interfaces and migration paths.

## Suggested order for the next audit/implementation pass

1. Resolve the two largest daily-use GUI gaps first: display layout/scaling and Bluetooth device management. Compare maintained tools compatible with Sway/Wayland before adding packages.
2. Reconcile the Dunst requirement against the active session and decide whether it is still required; do not silently mark it complete.
3. Review camera privacy controls and the deferred input-control panel only after confirming that their underlying safe backends exist.
4. Consider a graphical wallpaper picker only if the CLI workflow proves insufficient in normal use.
5. Leave theme, Sway window behavior, system firewall and other reproducible policy in declarative configuration unless a concrete usability problem justifies a small UI.

## Validation limits

- Source and active imports were reviewed at `d876a3826446a408a5b4138ec686e2ba0c996fde`.
- The branch was 28 commits ahead of `verified_code_revision`; the newer commits were documentation, workflow, and workstation-CLI changes. The desktop source modules inspected were not changed by that range.
- This audit does not establish successful Nix evaluation, package builds, GUI launch, hardware support or physical runtime acceptance.
- Do not boot, activate, test or roll back through `nixosConfigurations.audit`.
