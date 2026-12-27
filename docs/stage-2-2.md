# Stage 2.2 — Sway session foundation

**Status:** in progress. This is the first implementation slice of the broader Wayland desktop stage, not completion of all 2.x work.

## Implemented in this slice

- NixOS registers Sway as a Wayland session and uses Ly as the display manager. The Sway session module also configures Polkit, swaylock PAM, and the GTK/WLR XDG portal backends.
- Home Manager owns the user Sway configuration while reusing the NixOS Sway package and session integration. The generated config explicitly includes /etc/sway/config.d/*, preserving the environment import and systemd session setup supplied by NixOS.
- Sway uses the shared Atom One Dark palette, Noto Sans, 1 px borders, zero inner/outer gaps, no titlebars, click/keyboard focus and no mouse-follow focus.
- Eight workspaces are configured in the approved order: 1, 2, 3, F1, F2, 4, 5, 6. There is no F3 workspace and neither Alt+F3 nor Alt+Shift+F3 is bound.
- The approved Alt navigation, move, split, tab, resize and floating shortcuts are installed. Unwanted Home Manager/i3-compatible default bindings are explicitly suppressed.
- The unmodified physical grave key (keycode 49 on a standard PC keyboard) switches US/RU layouts. Ctrl+Esc types a literal grave and Ctrl+Alt+Shift+T types a literal tilde via wtype. Super+grave toggles fullscreen for the focused window, including floating windows without converting them to tiled windows. These bindings still need runtime verification in native Wayland and XWayland applications.
- Initial global actions are wired for Kitty, Yazi, Vicinae, microphone mute, screen lock and region screenshot-to-clipboard. Dunst and the LXQt PolicyKit agent are started for the session.

## Still pending within the broader desktop migration

- Right Alt → Left Ctrl remapping and physical keyboard validation.
- Monitor-local Alt+Tab switcher (Alt+Tab is explicitly unbound in the current Sway foundation until the switcher is implemented), Yazi-only Ctrl+Shift+C path copying, held scrolling and Fn-like navigation.
- The per-shortcut hotkey control panel: independent switches, visible state and persistence for every managed key/mouse action. Planned for integration with Waybar.
- The full post-lock 60-second display-power policy and all lock paths.
- The persistent Vicinae per-application tile/float rules and Sway IPC event service.
- Waybar modules, tray overflow and hotplug behavior; Wayland screenshot annotation and recording workflows beyond the initial region-to-clipboard helper.
- Simp1e One Dark cursor generation, final font package/size configuration, output identity and scale configuration, and physical monitor tests.
- Complete Windhawk mod-by-mod migration audit and Waybar/desktop adaptations for the reviewed useful behaviors. The saved backup identifies 16 mod records but does not encode whether each one was enabled at backup time.

## Validation status

The NixOS 26.11 Sway, Ly and Home Manager option/source interfaces were inspected. The config has not yet been evaluated or built, and no GUI, input, session or hardware behavior has been tested. The repository's automated checks remain deferred until final integration. The audit Flake output is evaluation-only and must never be booted or activated.
