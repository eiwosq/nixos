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
- Alt+Tab and Alt+Shift+Tab query pointer coordinates through the pinned Nixpkgs wl-find-cursor client and select ordinary application windows only on the Sway output rectangle containing that position. The switcher uses the tree's focus order, includes floating application windows, excludes dialogs/transient windows, and reports errors instead of silently switching on another output if the pointer query or rectangle match fails. The client's global-coordinate behavior still requires confirmation on the actual Sway/wlroots session.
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

## 2.2.3 — Screenshots and screen recording

Implemented declaratively for the Sway session:

- Super+Shift+S selects a region and copies only the image to the Wayland clipboard; it does not save a file. Super+Shift+E selects a region, captures it before opening a Save As file chooser, then saves a PNG using the chosen directory and filename. The chooser starts in the last directory used for a successful screenshot save; this directory is persisted under $XDG_STATE_HOME/workstation-capture/ outside the Nix store. Super+Shift+O selects a region, runs local Tesseract OCR with Russian and English trained data, and copies only recognized text to the clipboard. Optional annotation remains available through the Satty helper mode. Print saves the main display, and Alt+Print saves the focused window.
- The region recorder uses a dedicated GTK4 layer-shell selector spanning all active outputs rather than the legacy X11 slop flow. It dims all displays, but only the configured main display accepts selection and keyboard input; secondary-display overlays are click-through. Drag a rectangle on the main display and press Enter to confirm; Escape cancels. Enter without a rectangle selects the configured main output.
- A recording region must be fully contained by the configured main output. The selector and recorder independently resolve the saved main-display identity and re-check the restriction before recording; secondary-display and cross-output selections, disconnected identities and ambiguous EDIDs are rejected.
- While a region recording is active, a click-through dashed outline remains visible around the selected rectangle, with a label showing its width and height. Both the frame strokes and label are placed outside the capture bounds, so neither appears in the recorded video. Full-main-display recording has no edge outline.
- Super+Shift+X starts a region recording; while a recording is active the same shortcut pauses or resumes it. Pauses close the current wf-recorder segment and resume with a new segment, so paused time contributes no frames or elapsed recording time. Segments are merged on stop; if merging fails, source segments are retained for recovery.
- The recorder status command emits Waybar custom-module JSON with recording, paused, saving and idle states. The active Waybar custom/recording module refreshes once per second; left-click starts region selection or toggles pause/resume, and right-click stops and saves.

The main output is selected with the workstation-display select-main command after inspecting workstation-display list --modes. The recorder resolves the same saved EDID identity (unique make/model/serial) or explicitly opted-in connector binding. If the main output has not been selected, is disconnected or has an ambiguous identity, screen recording fails closed rather than guessing from connector order. The workstation-display set command validates the selected mode against Sway's reported mode list and saves position/scale values to a mutable Sway include file. No EDID, mode, scale or position is pre-populated or guessed.

## 2.2.4 — Waybar

Implemented declaratively in Home Manager:

- The panel is 25 px high, uses the shared Atom One Dark palette and runs at the bottom of exactly one selected Sway output. Before an explicit main-output selection, the runner uses a deterministic first-run fallback. Once a main output is selected, its unique make/model/serial identity (or explicitly opted-in connector fallback) becomes authoritative; if it is disconnected or ambiguous, the runner keeps Waybar off rather than moving it to a different monitor. Output events and hotplug restart only the panel and its tray host.
- Preserved Sway workspaces, timer, stopwatch, recording and default-microphone modules. Timer/stopwatch state and append-only action history remain under `$XDG_STATE_HOME/workstation-panel`; timer duration can be set from the panel and stopwatch values can be copied to the Wayland clipboard.
- Added CPU and memory utilization, GPU utilization where the AMD sysfs or NVIDIA interface is available, running Docker container count, averaged battery charge, power profile, US/RU keyboard layout, network connection/Wi-Fi signal and default-route throughput.
- Added PipeWire output and input controls. The output indicator uses the current default sink; its menu can switch devices without changing their stored volume/mute levels, apply a level or mute. The microphone menu operates on the current default source; the global Ctrl+Alt+M shortcut continues to toggle only its mute state. The microphone status may show a direct active capture link, which is not proof of audible recording.
- Added per-device brightness controls: sysfs backlights and DDC/CI monitors are discovered independently. A menu exposes each available device; scrolling adjusts the only available device or opens the menu when more than one exists. No XRandR software dimming or broad device permissions are used.
- Added MPRIS music metadata and playback controls, camera state (PipeWire source and visible V4L2 access), KDE Connect phone battery, Syncthing folder completion, power profile and the existing recording timer/stop controls.
- Added a dedicated SNI overflow host using the locked Nixpkgs `nwg-panel` StatusNotifier implementation. The visible Waybar tray and GTK Layer Shell popup share the SNI registry; a manager lists every registered icon and stores arbitrary visible/overflow assignments in `$XDG_STATE_HOME/workstation-panel/tray.json`. The overflow entry remains available when empty so visible icons can still be moved into it. Changing an assignment restarts Waybar and its own tray host, not the registered applications. New icons are visible by default.

Hardware-dependent indicators are hidden or report unavailable when the corresponding device/service is absent. DDC brightness and Syncthing/KDE Connect/Docker data require those services and permissions to be available. Output identity remains provisional until the actual EDIDs are recorded.

Validation: hardware-independent Python tests cover panel timers, audio parsing, brightness command construction, tray assignment persistence, recording states and output selection. Nix evaluation/build and live Sway, Waybar, PipeWire, DDC, SNI, multi-monitor hotplug and popup interaction tests have not been run. The 25 px single-line fit and exact popup positions must be confirmed on the physical displays.

## 2.2.5 — Kitty terminal

Implemented declaratively through Home Manager:

- Added `home/kitty.nix` to the active Wayland profile. Kitty uses the same semantic One Dark palette as Sway/Waybar/Yazi, FiraCode Nerd Font Mono at 10 pt, opaque background, no programming ligatures and a static beam cursor.
- Forced Kitty's native Wayland backend. Scrollback is 100,000 lines; the scrollbar is disabled. Internal padding is 4 points (not guaranteed to equal 4 physical pixels at every scale).
- The `splits` layout is the startup layout; `tall`, `grid` and `stack` remain enabled. The tab bar appears only with two or more tabs. Closing an OS window prompts when child processes are still active.
- Added the approved Ctrl bindings for tabs, copy/paste-or-interrupt, scrollback search, font-size adjustment, vertical/horizontal splits and neighboring-pane focus. A Yazi wrapper sets a Kitty per-window user variable while Yazi is running; conditional Kitty mappings yield `Ctrl+C`, `Ctrl+N`, `Ctrl+W` and `Ctrl+F` back to Yazi's native close/history/navigation actions. `Ctrl+V` remains Kitty paste because Yazi 26.9.1 does not bind it.
- Enabled Kitty's Zsh shell integration in `no-cursor` mode. Removed duplicate Kitty/Yazi package declarations from the Sway module because their dedicated Home Manager modules own them.
- Replaced the remaining Thunar/X11-based Zsh helpers: `reveal` opens the target directory in a new Kitty/Yazi window, and `cc` now uses `wl-copy` instead of xclip.

Validation:
- The Home Manager module was checked against the project's pinned `release-26.11` source; Kitty's configuration keys/actions were checked against the pinned Kitty 0.51.1 interface.
- Added static regression checks for Kitty settings/keybindings, module imports, duplicate package ownership, Wayland-native Zsh helpers and the Kitty/Yazi conditional-key handoff. They have not yet been executed.
- Nix evaluation/build, Kitty/Yazi preview and bidirectional drag-and-drop, clipboard PRIMARY/CLIPBOARD semantics, tab/pane interaction, running-process close confirmation, font metrics and Shell Integration require final/physical validation.

## 2.2.6 — Pointer-local switching and display configuration

Implemented declaratively:

- Added the locked Nixpkgs wl-find-cursor client to the window-switcher runtime. Alt+Tab queries pointer coordinates, maps them against active Sway output rectangles (including negative logical origins) and cycles application windows in that output's focus order.
- If the pointer query fails, no output contains the position, or the position overlaps multiple active outputs, the switcher reports an error and does not change focus. It does not fall back to the focused window's output.
- Added the workstation-display command: list [--modes], select-main, set, remove, show and apply.
- Stable make/model/serial identities are preferred. Connector binding requires the explicit --allow-connector-fallback option and is documented as connector-dependent.
- Requested modes are verified against the mode list Sway reports before being stored. Scale is range-checked; positions accept signed logical coordinates. Settings are kept outside the Nix store under XDG_CONFIG_HOME/workstation/displays.json; generated Sway directives live in a writable outputs.conf include.
- When an explicitly selected main EDID is missing or ambiguous, Waybar remains off instead of moving to another active output. Before the first selection only, it uses a deterministic temporary fallback.

Usage after starting the Sway session:

    workstation-display list --modes
    workstation-display select-main DP-1
    workstation-display set DP-1 --mode 2560x1440@144 --scale 1.25 --position 0,0
    workstation-display show

The sample connector and mode values above demonstrate syntax only; use values reported by workstation-display list --modes. If the monitor does not expose a stable serial, connector fallback must be explicitly opted into.

Runtime validation still required: verify that wl-find-cursor -p provides coordinates matching Sway's global logical output rectangles on the installed Sway/wlroots versions, test Alt+Tab on both displays and during rapid pointer movement, and verify hotplug and mixed-DPI positions/scales. No display values are set in the repository.

## 2.2.7 — Wallpaper and Simp1e One Dark cursor

Implemented declaratively:

- Added a Sway-session swaybg service controlled by the workstation-wallpaper command. Its initial selection is the existing One Dark background color.
- Commands: workstation-wallpaper set PATH, solid #RRGGBB, current and reset.
- The selected image path or solid color is persisted in private mutable state under XDG_STATE_HOME/workstation-wallpaper. It is independent from Stylix and does not change the active Base16 palette.
- Added a reproducible post-generation Xcursor recoloring step to the existing Nixpkgs Simp1e package. Dark pixels become #282C34, neutral fills become #ABB2BF, and colored details map to the approved One Dark accents while preserving Xcursor geometry, hotspots, alpha and animation timing.
- The active Home Manager pointer cursor now selects the generated Simp1e-One-Dark theme.

Runtime validation still required: build the recolored cursor derivation, visually inspect pointer roles and shapes, test GTK and XWayland cursor integration, and verify wallpaper image/solid persistence after relogin. The recoloring is a deterministic binary post-processing step over the Nixpkgs-generated Simp1e cursors; it does not patch upstream source files or modify upstream files in the Nix store.

## 2.2.8 — Waybar interaction refinement

Implemented declaratively:

- Reordered Waybar to the approved arrangement: workspaces; sync/phone; CPU/RAM/GPU/Docker; timer/stopwatch; music; tray; then recording/microphone/camera, network, sound, brightness/layout, date and battery.
- Added a dedicated MPRIS status renderer that always emits a visible "No track" state when no player or active track is available. Playing/paused tracks display a 12-cell title; full artist/title/album/player remain in the tooltip. Unicode wide characters count as two display cells.
- Music left-click toggles playback, middle-click stops, right-click opens rmpc, and the wheel adjusts the active player's volume. Previous/next/repeat/shuffle remain in rmpc.
- Microphone left-click toggles mute on the current default source without switching devices; right-click opens the input selection/gain menu; middle-click opens advanced input settings.
- The phone widget opens KDE Connect; the clock opens GNOME Calendar and shows the weekday; the computer-battery widget opens the power-profile menu.
- Added muted One Dark dividers between module groups, without a divider at the bar edges or center.

Runtime checks remain required: verify KDE Connect and GNOME Calendar executable names on the built system, test playerctl with MPD/mpv, check separator placement and one-line fit at actual display scales.

## 2.2.9 — Codex adjacent-window launcher

- Added Ctrl+Alt+Shift+C to Kitty. It starts the Codex CLI in a new Kitty OS window, inherits the active terminal's current working directory, and uses a distinct Codex title.
- Because Kitty's OS window is a normal top-level Wayland window, Sway manages and tiles it with the current workspace instead of replacing the editor or taking over its terminal.
- Added a static configuration regression test.

Runtime validation remains required: open the editor in a project directory, invoke the shortcut, confirm Codex starts in that same directory, and confirm Sway places the new terminal next to the editor without changing the editor's saved state.

## Still pending within the broader desktop migration

- **Physical display finalization:** run workstation-display list --modes, select the actual main display, then set real modes, logical positions and scales. Test panel fit, popup anchoring, tray overflow, hotplug/reconnect, DDC/backlight access and brightness steps.
- **Wayland runtime acceptance:** verify pointer-local Alt+Tab and wl-find-cursor coordinate semantics; Kitty/Yazi previews, clipboard separation, trash/restore, plugins, archive actions, shared bookmarks, MIME handlers and bidirectional DnD with Wayland and XWayland applications; Sway keymaps in both layouts; keyd/uinput; locking/suspend/resume; wallpaper and cursor appearance; capture/recording on each output.
- **Windhawk migration:** finish the mod-by-mod audit for the 16 saved records. The backup does not record whether each mod was enabled, so saved settings alone are not evidence of active behavior.
- **Other desktop integrations:** verify KDE Connect pairing/transfers, Crow Translate's Sway D-Bus actions, and the remaining Waybar device-dependent behavior on the actual workstation.

## Deferred: system input controls panel

This is a later convenience layer, not the next implementation task and not a dependency for the Sway or desktop milestones. Implement it only after the separate input handlers are in place. It will expose independent switches for Right Alt → Left Ctrl, Fn-like navigation, each held-scroll direction (Super+A, Super+Z, XButton2 and XButton1), and the Super+Alt+A speed toggle.

The panel must not manage or duplicate Sway bindings. In particular, Super+grave fullscreen, the physical-grave layout switch, Ctrl+Esc grave input, Ctrl+Alt+Shift+T tilde input and the monitor-local Alt+Tab binding stay in Sway. Application-owned actions, including Yazi's Ctrl+Shift+C and Kitty shortcuts, stay in their applications.

## Validation status

The NixOS 26.11 Sway, Ly, swaylock, swayidle, Home Manager, Yazi, GTK4 layer-shell, Satty, slurp, wf-recorder, Yad and Tesseract interfaces were inspected against the locked sources. The Sway lock/display-power path and Yazi configuration are implemented declaratively, but neither has yet been evaluated or built. Manual/idle/logind/pre-suspend entry, wake-on-input while remaining locked, output hotplug during lock and resume from suspend still require runtime verification. Yazi plugin loading, MIME dispatch, clipboard, preview, archive and Kitty DnD behavior remain untested, as do other GUI, input, session and hardware behaviors. Ten hardware-independent screenshot/recording/selection tests passed in the previous check. A further regression test for persistent Save As directory history has been added in this update but has not yet been executed; the modified Python source has not been recompiled in this update. Repository-wide automated checks remain deferred until final integration. The audit Flake output is evaluation-only and must never be booted or activated.
