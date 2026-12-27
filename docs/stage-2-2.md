# Stage 2.2 — Wayland desktop migration

**Status:** in progress. This is the first implementation slice of the broader Wayland desktop stage, not completion of all 2.x work.

## Implemented in this slice

- NixOS registers Sway as a Wayland session and uses Ly as the display manager. The Sway session module configures Polkit, swaylock PAM, and the GTK/WLR XDG portal backends.
- Home Manager owns the user Sway configuration while reusing the NixOS Sway package and session integration. The generated config explicitly includes `/etc/sway/config.d/*`.
- Sway uses the shared Atom One Dark palette, Noto Sans, 1 px borders, zero inner/outer gaps, no titlebars, click/keyboard focus and no mouse-follow focus.
- Eight workspaces are configured in the approved order: 1, 2, 3, F1, F2, 4, 5, 6. F3 is not a workspace, and neither Alt+F3 nor Alt+Shift+F3 is bound.
- The approved Alt navigation, move, split, tab, resize and floating shortcuts are installed. Unwanted Home Manager/i3-compatible defaults are suppressed.
- The physical grave key (keycode 49 on a standard PC keyboard) switches US/RU layouts. Ctrl+Esc types a literal grave and Ctrl+Alt+Shift+T types a literal tilde via `wtype`. Super+grave toggles fullscreen without changing a floating window's floating/tiling classification.
- System input remapping is configured with keyd: Right Alt → Left Ctrl, and holding Menu or Help activates the navigation layer (arrows → Home/End/PageUp/PageDown; Backspace → Delete). Hardware IDs remain wildcard until the physical keyboard inventory is available.
- Held scrolling is implemented for Super+A/Super+Z and XButton1/XButton2. Each direction has independent persisted enablement; Super+Alt+A switches slow/fast rates. The backend uses a dedicated uinput wheel device. NixOS uinput support and the user's uinput group are enabled declaratively.
- Per-application floating rules are implemented through the Vicinae script command **Window behavior for this application**. It identifies Wayland apps by `app_id`, XWayland apps by `class`, and includes `instance` only when multiple distinct instances share a class. The three actions are Always tile, Always float and Reset to default. Choices are stored atomically under `$XDG_STATE_HOME/sway/window-rules.json`; one Sway IPC subscription applies them to newly created windows without polling.
- Alt+Tab and Alt+Shift+Tab cycle ordinary application windows on the output containing the focused window. This is an explicit fallback: Sway IPC does not expose pointer coordinates, so the implementation does not yet meet the stricter "output under pointer" requirement. Dialogs and transient utility windows are excluded from the switcher.
- Screen locking and display power management are implemented declaratively: one systemd user lock service handles manual, 300-second idle, logind-requested and pre-suspend locking; it reports readiness only after swaylock confirms the compositor lock. A separate swayidle instance starts at that transition, powers every connected output off after 60 seconds without input, powers them on after activity or resume, and leaves swaylock active until authentication.

## 2.2.2 — Yazi file manager

Implemented declaratively in Home Manager:

- Replaced the preliminary configuration with the approved Yazi-only workflow; removed the Thunar directory association, Xarchiver opener and custom Ctrl file-operation mappings.
- Preserved the native three-column layout, tabs and stock file-operation/navigation keymap. Configured hidden files, symlink targets, natural case-insensitive sorting, directories first and size linemode; left preview dimensions, wrapping and cache defaults unchanged.
- Added the approved `Ctrl+Shift+C` Yazi-only `copy path` action. It is not registered in Sway or the system input backend.
- Added declarative, revision-pinned `yamb`, `what-size`, `ouch`, `exifaudio`, `git` and `toggle-pane` plugins. `what-size` and `exifaudio` are vendored from immutable upstream commits; the other four use the already locked Nixpkgs plugin set.
- Configured Git status fetchers and Atom One Dark status colors, audio metadata/cover preview through ExifTool, archive preview/compression through ouch, persistent shared bookmarks and on-demand size calculation.
- Added VS Code, document-viewer/Okular, nsxiv, mpv and Chrome associations. Archive extraction remains Yazi's native action. The XDG directory handler now launches Yazi in a new Kitty window.
- Overrode the pinned Yazi wrapper dependencies to use RAR-capable 7-Zip and the selected preview backends; Chafa is not added. Required tools are in Yazi's runtime PATH.

Runtime checks still required: Kitty graphics previews, Wayland clipboard, trash/restore, plugin actions, archive operations, two simultaneous Yazi instances sharing bookmarks, Kitty DnD in both directions with Wayland and XWayland applications, and all MIME associations. No physical or GUI testing is claimed.

## Still pending within the broader desktop migration

- The pointer-local Alt+Tab scope; this needs a reliable pointer-position source beyond the currently available Sway IPC data.
- Waybar modules, tray overflow and hotplug behavior; Wayland screenshot annotation and the remaining recording workflows.
- Simp1e One Dark cursor generation, final font package/size configuration, output identity and scale configuration, and physical monitor tests.
- Complete Windhawk mod-by-mod migration audit and Waybar/desktop adaptations for reviewed useful behaviors. The saved backup identifies 16 mod records but does not encode whether each one was enabled at backup time.

## Deferred: system input controls panel

This is a later convenience layer, not the next implementation task and not a dependency for the Sway or desktop milestones. Implement it only after the separate input handlers are in place. It will expose independent switches for Right Alt → Left Ctrl, Fn-like navigation, each held-scroll direction (Super+A, Super+Z, XButton2 and XButton1), and the Super+Alt+A speed toggle.

The panel must not manage or duplicate Sway bindings. In particular, Super+grave fullscreen, the physical-grave layout switch, Ctrl+Esc grave input, Ctrl+Alt+Shift+T tilde input and the monitor-local Alt+Tab binding stay in Sway. Application-owned actions, including Yazi's Ctrl+Shift+C and Kitty shortcuts, stay in their applications.

## Validation status

The NixOS 26.11 Sway, Ly, swaylock, swayidle, Home Manager and Yazi interfaces were inspected against the locked sources. The Sway lock/display-power path and Yazi configuration are implemented declaratively, but neither has yet been evaluated or built. Manual/idle/logind/pre-suspend entry, wake-on-input while remaining locked, output hotplug during lock and resume from suspend still require runtime verification. Yazi plugin loading, MIME dispatch, clipboard, preview, archive and Kitty DnD behavior remain untested, as do other GUI, input, session and hardware behaviors. Repository-wide automated checks remain deferred until final integration. The audit Flake output is evaluation-only and must never be booted or activated.
