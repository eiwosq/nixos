# Stage 2.2 — Sway session foundation

**Status:** in progress. This is the first implementation slice of the broader Wayland desktop stage, not completion of all 2.x work.

## Implemented in this slice

- NixOS registers Sway as a Wayland session and uses Ly as the display manager. The Sway session module also configures Polkit, swaylock PAM, and the GTK/WLR XDG portal backends.
- Home Manager owns the user Sway configuration while reusing the NixOS Sway package and session integration. The generated config explicitly includes /etc/sway/config.d/*, preserving the environment import and systemd session setup supplied by NixOS.
- Sway uses the shared Atom One Dark palette, Noto Sans, 1 px borders, zero inner/outer gaps, no titlebars, click/keyboard focus and no mouse-follow focus.
- Eight workspaces are configured in the approved order: 1, 2, 3, F1, F2, 4, 5, 6. There is no F3 workspace and neither Alt+F3 nor Alt+Shift+F3 is bound.
- The approved Alt navigation, move, split, tab, resize and floating shortcuts are installed. Unwanted Home Manager/i3-compatible default bindings are explicitly suppressed.
- The physical tilde key (Shift+grave, keycode 49 on a standard PC keyboard) switches US/RU layouts. Ctrl+Alt+Shift+G/T type literal backtick/tilde via wtype; both need runtime verification in native Wayland and XWayland applications.
- Initial global actions are wired for Kitty, Yazi, Vicinae, microphone mute, screen lock and region screenshot-to-clipboard. Dunst and the LXQt PolicyKit agent are started for the session.

## Still pending within the broader desktop migration

- Right Alt → Left Ctrl remapping and physical keyboard validation.
- The hotkey control panel: enable/disable state, visible status, and a recovery path while shortcuts are disabled. Planned for integration with Waybar.
- The full post-lock 60-second display-power policy and all lock paths.
- The persistent Vicinae per-application tile/float rules and Sway IPC event service.
- Waybar modules, tray overflow and hotplug behavior; Wayland screenshot annotation and recording workflows beyond the initial region-to-clipboard helper.
- Simp1e One Dark cursor generation, final font package/size configuration, output identity and scale configuration, and physical monitor tests.
- A complete Windhawk mod-by-mod migration audit. The current Windows migration notes contain only preliminary observations and do not establish that every installed mod has been reviewed or ported.

## Validation status

The NixOS 26.11 Sway, Ly and Home Manager option/source interfaces were inspected. The config has not yet been evaluated or built, and no GUI, input, session or hardware behavior has been tested. The repository's automated checks remain deferred until final integration. The audit Flake output is evaluation-only and must never be booted or activated.
