## Codex adjacent-window launcher — implemented declaratively 2026-12-27

- Added Ctrl+Alt+Shift+C in Kitty to launch `codex` in a new OS window with the active Kitty window's current working directory.
- The new Kitty OS window remains a normal Sway-managed top-level window and is tiled by the compositor; it does not replace the editor or execute inside the editor's integrated terminal.
- Static configuration coverage added. Runtime placement and Codex session behavior remain unverified.

## Waybar interaction refinement — code added 2026-12-27

- Reordered the panel to the accepted left/right module groups and added muted One Dark separators.
- Replaced the MPRIS widget's empty stopped state with a custom renderer that always shows a no-track placeholder; playing/paused metadata is rendered compactly with full metadata in the tooltip.
- Wired microphone click to mute the current default source, right-click to input selection, and middle-click to advanced sound settings. The phone indicator opens KDE Connect; date opens GNOME Calendar; battery opens power profiles.
- Added pure music-formatting and static module-configuration tests. They have not been executed.

## Pointer-local switching, displays, wallpaper and cursor — code added 2026-12-27

- Replaced focused-output Alt+Tab selection with a Wayland pointer query through the locked Nixpkgs wl-find-cursor client. The helper maps coordinates against active Sway output rectangles and cycles the focus order on that display; query failures do not trigger a different-output fallback.
- Added workstation-display for output inventory/modes, main-output selection, validated mode/scale/position changes and applying or removing saved output rules. Its state and Sway include file live outside the Nix store.
- Waybar treats an explicit main-output selection as authoritative. If that display is absent or ambiguous, the panel stays off rather than jumping to a different monitor. A deterministic temporary fallback is used only before the first explicit selection.
- Added a user-session swaybg service and workstation-wallpaper selector for images and solid colors. Wallpaper state is mutable user data and cannot alter Stylix's selected One Dark palette.
- Recolored Nixpkgs-generated Simp1e Xcursor assets in a reproducible Nix derivation and selected the new Simp1e-One-Dark pointer theme.
- Added tests for pointer/output mapping, display identity and mode validation, output config generation, and Xcursor recoloring. These tests have not yet been executed.

Nix evaluation/build and all GUI/runtime tests remain pending. In particular, wl-find-cursor -p coordinate semantics must be confirmed on the target Sway/wlroots session before treating monitor-local Alt+Tab as operationally accepted. Actual monitor EDIDs, modes, scales and positions have deliberately not been guessed.

## Kitty terminal — implemented declaratively 2026-12-27

- Added a dedicated Home Manager Kitty module to the active Wayland desktop profile and removed duplicate package ownership from Sway.
- Centralized terminal colors against `home/theme.nix`; configured FiraCode Nerd Font Mono, the Wayland backend, opaque One Dark colors, static beam cursor, disabled ligatures, 100k scrollback, hidden scrollbar and the requested tab/pane/key workflows.
- Enabled Kitty Shell Integration for Zsh. Updated Zsh's `reveal` and `cc` helpers to use Kitty/Yazi and wl-clipboard rather than Thunar/xclip.
- Wrapped the Yazi executable to set/unset a Kitty user variable while Yazi runs. Kitty conditionally passes Yazi's native `Ctrl+C`, `Ctrl+N`, `Ctrl+W` and `Ctrl+F` bindings through; the same shortcuts keep their Kitty behavior in ordinary terminal shells.
- Added static regression tests for the key handoff. Nix evaluation, test execution, GUI behavior and Kitty/Yazi drag-and-drop remain pending.

## Wayland screenshots and screen recording — implemented declaratively 2026-12-27

- Replaced the Sway recording shortcut's menu launch with a toggle: it starts region selection when idle and pauses/resumes the active recording when already running.
- Added a GTK4 layer-shell selector spanning all active outputs. All displays are dimmed, but only the configured main display accepts selection and keyboard input; secondary-display overlays are click-through. The selector confirms with Enter and cancels with Escape. Enter with no rectangle records the configured main output.
- The selected rectangle is translated from GTK monitor-local coordinates to Sway layout coordinates and normalized to even dimensions. Both the selector launch path and recording worker verify that the rectangle is fully contained by the configured main output; a secondary-display or cross-output selection is rejected.
- Main-output resolution follows the display manager's saved identity format: unique make/model/serial EDID identity, or an explicitly opted-in connector binding. Missing, disconnected or ambiguous identities fail closed. The recorder no longer guesses the main display by choosing the first connector alphabetically; configure it with workstation-display list --modes and workstation-display select-main <OUTPUT>.
- A separate transparent, click-through layer-shell surface displays a persistent high-contrast dashed frame and a width × height label outside the recording bounds. Both remain outside the capture rectangle and are stopped with the recorder; full-display recordings do not draw a frame.
- Recording uses wf-recorder segments. Pause closes the current segment, resume starts another, and the elapsed time excludes pauses. Stop merges the segments without re-encoding. A failed merge leaves the original segments in the hidden recovery directory rather than deleting them.
- The recorder status command provides Waybar custom-module JSON and the requested compact time-before-icon display. The active Waybar custom/recording module refreshes once per second; left-click starts region selection or toggles pause/resume, and right-click stops and saves.
- Super+Shift+S captures a selected region and copies only the PNG image to the Wayland clipboard; it does not create a file. Super+Shift+E captures the selected region before opening a Yad Save As chooser, then saves a PNG to the chosen path with an editable name. The chooser opens in the last successfully used save directory, persisted as a small user-state file under $XDG_STATE_HOME/workstation-capture; a missing/unavailable directory falls back to ~/Pictures/Screenshots. Super+Shift+O runs local Tesseract OCR over the selected region using the Russian and English models and copies recognized text to the text clipboard. Satty remains available as an optional annotation mode. Print saves the main display, while Alt+Print saves the focused Sway window.

Validation:
- The selected Nixpkgs lock contains GTK4 Layer Shell 1.3.0, Satty 0.22.0, slurp 1.5.0 and wf-recorder 0.6.0; their package definitions and CLI interfaces were inspected.
- Ten hardware-independent screenshot/recording tests passed in the previous check. An additional regression test now covers persistent Save As directory history, including replacement, missing-directory fallback and restrictive permissions; it has been added but not yet executed. Live OCR accuracy and Save As interaction still require target-session checks.
- Added regression tests for EDID and explicit connector resolution, missing/disconnected/ambiguous main-display identities, secondary-display rejection and cross-output rejection. The new tests have not yet been executed. Nix evaluation/build and live Sway/GTK/Wayland tests have not been run. Main/secondary monitor rendering, fractional scaling, input pass-through, dashed-frame exclusion from recordings, annotation/clipboard behavior and recorder pause/resume still require GUI/runtime validation on the target machine.

## Yazi file manager — implemented declaratively 2026-12-27

- Replaced the transitional `home/yazi.nix` with the approved Yazi-only configuration. Thunar, Xarchiver and the non-approved Ctrl-based file-operation mappings were removed from this module.
- Preserved the stock Yazi navigation, selection, copy/cut/paste, create, rename, trash, permanent-delete and tab operations. The only custom file-operation shortcut is Yazi-local `Ctrl+Shift+C` → `copy path`; it is not a Sway binding.
- Kept the native three-column layout and standard preview settings. Enabled hidden files and symlink targets; configured natural, case-insensitive ascending sort, directories first and size linemode.
- Added the six approved plugins. `yamb`, `ouch`, `git` and `toggle-pane` are provided by the locked Nixpkgs Yazi plugin set. `what-size` and `exifaudio` are vendored at immutable upstream commits recorded in `home/yazi-plugins/README.md`.
- Configured persistent bookmarks in the shared user config directory, on-demand size calculation, archive preview/compression, audio metadata/cover preview, Git status fetchers and the preview-pane toggle.
- Configured the approved One Dark theme roles and native file associations: source/text → VS Code, PDF/Office → `document-viewer`, images → nsxiv, audio/video → mpv, HTML → Chrome. Archives continue to use Yazi's built-in extraction.
- Added the XDG directory handler `kitty-yazi.desktop`, which opens directories in a separate Kitty window running Yazi. The Home Manager shell wrapper `y` remains enabled and returns to the last directory.
- Overrode the pinned Yazi wrapper's optional dependencies to use RAR-capable 7-Zip and the selected preview backends without adding Chafa. `file` remains part of the upstream wrapper's mandatory runtime path.

Validation:
- The Yazi 26.9.1 Home Manager option schema and pinned Nixpkgs plugin package set were inspected. The vendored plugin source commits are recorded in the repository.
- Nix parsing/evaluation/build and GUI/runtime testing have not been run. Kitty image rendering, clipboard, trash/restore, plugin actions, archives, MIME associations, shared bookmarks and bidirectional DnD still require runtime verification.

## Sway system input and window behavior — implemented declaratively 2026-12-27

- keyd provides Right Alt → Left Ctrl and the held Menu/Help navigation layer.
- Held scrolling for Super+A/Super+Z and XButton1/XButton2 uses a dedicated uinput wheel device. The four directions and the speed toggle keep independent mutable state outside the Nix store. NixOS `hardware.uinput.enable` and user group access are configured.
- Fixed the held-scroll worker CLI: background processes now use the explicit `worker <action>` subcommand instead of an invalid `--worker` option. Per-direction locks, PID ownership checks and worker-owned cleanup avoid stale-PID signalling and cleanup races.
- Added the Vicinae script command "Window behavior for this application". Wayland identities use `app_id`; XWayland defaults to `class` and uses `instance` only where simultaneous same-class instances require disambiguation. Per-app rules are persisted atomically and applied to new windows through one Sway IPC event subscription.
- Alt+Tab / Alt+Shift+Tab now query pointer position through the Wayland wl-find-cursor helper and target the output rectangle under that position. Coordinate semantics and actual multi-monitor behavior remain to be verified on the target Sway/wlroots session.

Validation:
- Added hardware-independent unit tests for worker CLI dispatch and lifecycle, XWayland identity/rule matching, and output-scoped window cycling.
- Tests, Nix evaluation and build have not been run in this incremental slice. No physical keyboard, mouse, uinput, Wayland or monitor tests have been performed. Full automated checks remain deferred until final integration.

## Sway lock and display power policy — implemented declaratively 2026-12-27

- Added one `workstation-lock.service`. The Sway lock shortcut, idle timeout, logind lock request and pre-suspend hook all start this service, avoiding duplicate locker processes.
- The lock helper starts swaylock in the foreground with `--ready-fd`. It sends systemd `READY=1` only after swaylock reports that the compositor has committed the lock. The service uses `Type=notify`, so `systemctl start` and the pre-suspend hook wait for the actual lock transition rather than mere process launch.
- A fresh swayidle monitor is started for each locked session. Its 60-second idle timer therefore begins at lock readiness, not at the previous input event. Any new keyboard/pointer activity runs the resume action immediately, powering every current output back on while swaylock remains active.
- The display monitor also powers outputs on after system resume. When authentication closes swaylock, the helper stops the monitor and performs a final best-effort power-on. `ExecStopPost` provides an additional cleanup attempt if the helper is stopped unexpectedly.
- Automatic lock timeout is initially 300 seconds of compositor-observed inactivity. The value is explicit in the generated idle-manager command and can be adjusted centrally.
- The idle monitor is supervised while locked; if it exits unexpectedly, the helper attempts to restore display power and restart it. Locking itself remains in force even if the display-power helper has a problem.

Validation:
- The locked Nixpkgs package definitions provide swaylock 1.8.6 and swayidle 1.9.1. The swaylock readiness FD signals that the session is locked; swayidle supports the Wayland idle-notify protocol, pre-suspend/logind lock hooks and resume commands on activity.
- Added six unit tests for the ready-FD command, 60-second timeout/resume wiring, invalid timeout rejection, systemd readiness notification and Sway output power commands.
- Nix evaluation/build, Sway session tests and physical display/suspend tests have not been run. CI remains deferred until final integration.

## Stage 2.1 — Stylix and Atom One Dark — implemented 2026-12-27

Implemented:
- Added Stylix from `release-26.11`, pinned to commit `7ccb2c037ad09d7e4e9ea4a6c3550409c907786e`; its Nixpkgs input follows the repository's locked Nixpkgs.
- Corrected the nested `nur -> flake-parts` lock reference so the Stylix dependency graph resolves within the embedded Flake input.
- Imported Stylix into the target NixOS profile and enabled Dconf for its GTK integration.
- Turned `home/theme.nix` into the sole `one-dark` theme profile. Existing semantic roles retain their original values; the Base16 scheme supplies the remaining OneDark neutral/accent slots.
- Enabled an explicit dark Base16 scheme, so the active palette does not depend on the wallpaper.
- Set Stylix's monospace and sans-serif families to the existing FiraCode Nerd Font Mono and Noto Sans choices.
- Enabled Stylix targets for VS Code, GTK and Qt in the target Home Manager profile. VS Code uses Stylix's generated theme and reads the extra panel roles from the shared semantic palette; Qt uses `qtct` and the generated Base16 Kvantum theme.
- Exposed the active profile ID as `/etc/workstation/theme` (`one-dark`).

Validation:
- The Stylix module interfaces, Base16 scheme format, pinned font package names and lock graph were reviewed against the selected 26.11 sources.
- CI is manual-dispatch-only while implementation is in progress. The final Nix parse/evaluation/build checks and GUI verification are deferred to the final integration stage.
- The audit output remains evaluation-only and must never be booted or activated.

## System-wide theme switching — design accepted 2026-12-27

- Atom One Dark remains the initial and only selected palette.
- Each future theme will be declared once as a named Nix theme profile containing a Base16-compatible Stylix scheme and any extra semantic roles needed by application-specific adapters.
- Flake outputs will be generated from a common workstation constructor, one output per registered theme. They must share the same hardware, system modules, Home Manager modules and package set; only the theme profile differs.
- The future `theme` command will provide `list`, `current` and named switching. It will activate the corresponding NixOS generation, report the selected theme, reload Sway and safely restart reloadable session services. It must not terminate graphical applications or discard unsaved work.
- The theme ID is recorded in the active system configuration. Wallpaper selection remains separate and cannot silently override the explicit Base16 scheme.
- The switcher is intentionally deferred until a physical `workstation` output and at least one additional validated theme exist. There is no purpose in exposing a switch command with only one selectable profile.

Stylix supports an explicit Base16 scheme and exposes normalized colors to custom targets. Supported applications receive the same palette through Stylix; unsupported applications use small adapters against the same theme data. Some applications require a restart to display changed colors, so an instantaneous refresh of every open application is not promised.

This is a design decision, not implementation status. See [themes.md](themes.md).

## Host split — 2026-12-27

Implemented:
- Shared system modules are collected in `modules/common.nix`.
- The future workstation system profile is `modules/workstation.nix`; both audit and physical host configurations will import it.
- The evaluation-only host uses `hosts/audit/configuration.nix` and a separate invalid placeholder hardware module.
- The target Home Manager profile is `home/workstation.nix`, separate from the archived X11 profile in `home/home.nix`.
- The old i3/X11 and Thunar modules are explicitly named as legacy and are no longer imported by the audit output.
- No physical host or VM boot configuration was fabricated. The former broken VM Flake output was removed because the referenced boot and hardware files are not present in the repository.

The Wayland entry points for Sway/session behavior remain placeholders. Stage 2.1 has implemented the Stylix theme foundation; Sway, Ly, lock/display power behavior, Waybar and Kitty are still pending. Automated checks are deferred until final integration; no full build or GUI/runtime verification is claimed.

## Historical status clarification — 2026-12-26

This note described the repository state before the host split on 2026-12-27. At that time, the audit output and Home Manager profile still imported the legacy i3/X11/Polybar/WezTerm stack. Stage 1 has since separated the evaluation-only target from that prototype; see the preceding "Host split" section. The Wayland entry points are still placeholders, so this does not imply that Sway, Waybar or Kitty have been implemented. Stylix itself was added in Stage 2.1.

## Approved Waybar behavior updates — 2026-12-26

- Show exactly one Waybar instance on the designated main physical monitor only. The second monitor receives no bar. Resolve the main output by stable make/model/serial identity after collecting EDID information from the actual machine.
- Keep timer/stopwatch state under `$XDG_STATE_HOME/workstation-panel` and append a durable human-readable event log at `$XDG_STATE_HOME/workstation-panel/history.log` (normally `~/.local/state/workstation-panel/history.log`). Include timestamp, timer/stopwatch, action and duration for start, pause, resume, reset, duration changes and completion. `workstation-panel history` prints the raw event log. Do not add work/activity categories, categorized sessions, daily summaries or productivity statistics. The log and state survive logout, panel restarts and reboot.
- The tray has a visible area plus an overflow drawer. No application is hardcoded as a permanent favorite or hidden item. New icons default to visible; the user can move any icon into/out of overflow, and the selection persists under `$XDG_STATE_HOME/waybar`. Reassigning visibility must not terminate the application or break its StatusNotifierItem functionality. The stock Waybar tray's `ignore-list` / `icons: false` options hide items rather than provide this movable overflow, so use a compatible SNI host/extension or a small custom controller; choose and test the concrete implementation later.
- Global `Ctrl+Alt+M` toggles mute on the current default PipeWire source through `wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle`. It must not change the selected input device. Keep the microphone Waybar status synchronized with that source state.
- The existing region recorder is not OBS. In the old X11 prototype, `slop` only selects a rectangle; a transient user service then runs FFmpeg with `x11grab` to capture it, without audio. The Waybar module only asks the helper to start/pause/resume/stop and reads its status. OBS is installed separately and is not involved in this workflow.
- For Sway, replace the X11 capture chain with `slurp` (region selection) and `wf-recorder` (actual wlroots screen capture/recording). Keep FFmpeg for concatenating recording segments after pause/resume. Preserve the default of no audio, H.264/MKV, 30 fps and `~/Videos/Recordings`; OBS remains an independent manually launched recorder for other use cases. Check the package supplied by the locked Nixpkgs revision and validate segment recovery/finalization on the physical Wayland session.
- Recording target selection is strictly single-output. Enter with no rectangle records the designated main Sway output. A drawn rectangle may be selected on any one output, including a secondary monitor, but must not cross output boundaries; reject a cross-monitor rectangle or constrain it to its originating output rather than creating a combined capture.
- On entry to selection mode, dim all outputs except the candidate rectangle interior as the user drags. Confirm with Enter; Escape/Skip cancels and leaves no recording process/file. No rectangle + Enter resolves to the main output in full-screen mode.
- Keep a persistent dashed, high-contrast region outline during an area recording. Implement it as a separate Wayland layer-shell overlay positioned just outside the captured rectangle; it must not be part of the wf-recorder capture. Do not draw an outline for main-output full-screen capture; the Waybar REC indicator is sufficient.
- Runtime validation must cover the main output and a secondary output independently: full-main-output recording, main-output area recording, and secondary-output area recording. Verify correct output-local/global coordinate conversion, no cross-output capture, no overlay in the encoded file, and correct operation when output arrangement/scale differs.

## Approved screen-lock and display power policy

- Use `swaylock` for the locked session and `swayidle` for idle/event handling. After any actual lock transition (manual, automatic idle lock or before suspend), start a 60-second post-lock inactivity countdown. Do not calculate this as a fixed offset from the last pre-lock input: manual locking must also receive the full minute.
- At expiry, power off all connected Sway outputs. Any keyboard or pointer activity powers them back on, but must not dismiss the lock screen; authentication remains required. Activity while the display is still on resets the countdown. This timer must not suspend or power off the computer.
- Coordinate all lock paths through one lock-aware mechanism. Use Sway output power management with `swayidle`; validate the exact event wiring on the pinned Sway/swayidle versions so that manual lock, idle lock, pre-suspend lock, multi-monitor output changes and wake-on-input all behave consistently.
- The existing lock inactivity threshold itself is not changed or newly specified by this decision. This is approved behavior, not implementation or runtime verification.

## Approved Kitty terminal, shell and file-manager baseline — 2026-12-26

- Kitty replaces WezTerm as the target terminal because its native Drag and Drop protocol supports Yazi in both directions. Use Kitty under Sway/Wayland. The current pinned Nixpkgs revision has Kitty 0.51.1 and Yazi 26.9.1, which satisfy Yazi's documented DnD minimums (Kitty 0.47.1, Yazi 26.8.15). Recheck versions after lock updates.
- Yazi is the only file manager. No Thunar, Dolphin or Double Commander fallback; no ripdrag unless an actual DnD compatibility gap is found. Verify native Wayland and XWayland applications separately.
- Keep the Kitty config minimal. Stylix supplies Atom One Dark; set FiraCode Nerd Font Mono and disable programming ligatures. Set beam cursor and zero blink interval, hide scrollbar, retain 100000 scrollback lines, use approximately 4 px internal padding (point units must be checked against actual display scaling), and start with the splits layout while retaining tall, grid and stack.
- Preserve Kitty defaults where they already match: Ctrl+Tab / Ctrl+Shift+Tab change tabs; Ctrl+Shift+Enter creates a pane; Ctrl+Shift+R resizes a pane; Ctrl+Shift+W closes a pane; Ctrl+Shift+L switches layout; the tab bar is hidden with one tab; internal pane title bars are hidden; background is opaque; mouse selection updates PRIMARY but does not write to ordinary CLIPBOARD. Middle-click pastes PRIMARY. Do not configure these defaults redundantly.
- Custom key mappings only: Ctrl+N creates a tab with current working directory; Ctrl+W closes the current tab; Ctrl+C copies selected text or sends SIGINT; Ctrl+V pastes the system clipboard; Ctrl+F searches scrollback; Ctrl+= / Ctrl+- adjust font size by one point; Ctrl+0 resets it. Pane additions: Ctrl+Alt+V side-by-side split; Ctrl+Alt+H top/bottom split; Ctrl+Alt+arrows focus neighboring panes.
- Keep Kitty's default `confirm_os_window_close -1`. With Shell Integration enabled, this confirms closing a tab/window when a command is running but does not prompt at an idle shell prompt. No custom close-confirmation script or override is needed.
- Kitty Shell Integration is enabled by default. Keep automatic integration for Zsh and set only `shell_integration enabled no-cursor` to prevent cursor-shape changes. Do not manually source the Kitty integration script from `.zshrc`, turn off automatic integration, add a separate prompt-marker plugin or build title/notification scripts. Built-in prompt navigation (Ctrl+Shift+Z/X), last-command pager (Ctrl+Shift+G), click-to-position and command/CWD title reporting remain available. Command-finish notifications remain disabled by default.
- Kitty's default `copy_on_select no` already means mouse selection does not overwrite the ordinary CLIPBOARD; Linux PRIMARY behavior remains standard. Do not add a redundant setting.
- Keep the approved Oh My Posh two-line prompt, wrapped path, five theme variants and synchronized Zsh syntax colors. The prompt theme and Kitty Shell Integration must be tested together, but no custom integration code is planned.
- Defer any Yazi-specific keyboard pass-through or foreground-process detection until its actual keymap is configured. Avoid per-window variables and Kitty remote-control scripts unless real testing demonstrates they are necessary.
- These are design decisions, not implementation status. Kitty configuration and physical Wayland runtime tests remain pending.

## Approved Yazi workflow and zero-gap tiling — 2026-12-26

- Sway gap policy is now explicitly zero inner and zero outer gaps across all workspaces. This supersedes the earlier 1 px inner / 0–1 px outer proposal. Keep the 1 px window border. Verify the rendered tiled windows cover the full workspace and no edge strips remain.
- Yazi remains the sole file manager and the native three-column layout stays the default. No Thunar, Dolphin, Double Commander, dual-pane plugin/fork, or split-tabs mode.
- Add Yamb persistent bookmarks with fuzzy lookup and bookmark management. Its documented default bookmark file is `~/.config/yazi/bookmark`, shared by both Yazi processes.
- Add `what-size.yazi` for explicit on-demand calculation of the current selection or working directory, rather than continuous recursive directory-size scanning.
- Configure previews for images, video thumbnails, PDF, code, Markdown, audio metadata/artwork and archives. Use `ouch.yazi` for archive content previews and archive operations. Add the optional Wayland image gallery via `gridview.yazi` and Swayimg. Add the Yazi pane-toggle plugin only if compatible with the pinned release.
- Side-by-side file operations use two independent Yazi processes in separate Kitty OS windows, tiled by Sway. Both processes use the shared Yamb bookmark file. Kitty/Yazi cross-window DnD must be tested; do not assume it is proven by the protocol/version check alone.
- Explicitly exclude directory-history/session-restoration plugins and smart-paste. Keep Yazi's built-in copy/cut/paste.
- These are approved design requirements; plugins, keymaps and runtime behavior have not yet been implemented or tested.

## Approved architecture update — 2026-12-26 (decision recorded; migration not implemented)

The target desktop architecture has changed from the original Xorg/i3/Polybar VM prototype to a physical Wayland workstation:

- Sway is the selected initial compositor. Hyprland is a possible later migration, not an initial dependency.
- Waybar replaces Polybar. Preserve the approved panel behavior and migrate it rather than redesigning its functions.
- Ly, Vicinae, Dunst and the LXQt PolicyKit agent remain selected, subject to Wayland runtime checks.
- Replace X11-specific clipboard, screenshot, recording, background and screen-lock tools with Wayland-compatible equivalents.
- Support one or two monitors, hotplug and per-output scale/position. Exact scale values are deferred until the physical displays are identified.
- Approved Vicinae window-rule workflow: command acts on the focused window and offers Always tile / Always float / Reset to default. Resolve identity by Wayland `app_id`, falling back to XWayland `class` and optional `instance`; never use title. Persist rules in `$XDG_STATE_HOME/sway/window-rules.json`. A lightweight user service subscribes to Sway IPC window events and applies rules to future windows. The selected current window changes immediately; other already-open windows are not rearranged. Per-app rules affect normal top-level windows only; dialogs, utilities and PiP remain floating. Alt+T stays temporary and does not edit persistent rules. This is approved design, not implemented.
- Keep the F3 workspace. Unbind Alt+F3 only; preserve Alt+Shift+F3 for moving a window to that workspace. Do not assign a replacement for Alt+F3.
- Adopt Stylix with a custom Base16-compatible Atom One Dark palette. Remove the independent Adwaita-dark override and theme GTK/Qt where supported.
- Keep Papirus Dark. Replace Bibata with a reproducibly generated Simp1e cursor theme using the One Dark palette.

The existing Xorg/i3 and Polybar files are retained as a legacy prototype/reference. They are not the approved target for the physical workstation and must not be described as Wayland implementation. No physical-hardware build or runtime verification has been performed.

Migration checklist:
1. Add pinned, NixOS-26.11-compatible Stylix input and apply the custom One Dark scheme.
2. Generate/package the Simp1e One Dark cursor reproducibly; select it through Stylix.
3. Implement the Sway session and migrate all required i3 bindings/window behavior.
4. Implement Waybar and migrate the agreed panel modules and helper actions.
5. Replace X11-only utilities and migrate clipboard, screen lock, screenshots, annotation and recording.
6. Implement persistent per-application window behavior through Vicinae.
7. Configure display profiles after collecting monitor model/EDID data; test hotplug, mixed DPI, fractional scaling and XWayland.
8. Test GTK, Qt, VS Code, Kitty, Vicinae and notification/authentication dialogs against the shared palette.
9. Perform a real build and hardware tests before activation.

# Implementation status

## Legacy X11 desktop foundation — prototype superseded by the approved Wayland design

Implemented in the legacy VM prototype: Xorg/i3 session, Ly, US/RU layouts, keyd right-Alt remap, baseline i3 bindings and window rules, palette, dark GTK fallback, fonts and cursor, Dunst, Vicinae startup/shortcuts, PolicyKit agent, i3lock, screenshot-to-clipboard command and initial WezTerm configuration. These are not the approved physical Wayland target.

Pending:
- Full shared GTK/Qt and Vicinae/Ly themes and app assignments.
- Yazi-only Ctrl+Shift+C selected-path copying; verify Kitty does not consume the binding and selected paths reach the Wayland clipboard.
- Alt+U/P currently resize width; verify vertical and floating resizing before finalising.
- Physical grave key (keycode 49, no modifiers) switches US/RU layout; Ctrl+Esc types a literal grave; Ctrl+Alt+Shift+T types a tilde; Super+grave toggles fullscreen without converting floating windows to tiled. Verify keyboard mapping and both layouts.
- The legacy VM prototype still uses WezTerm under X11/software rendering. It is not the physical target. Replace it with the minimal Kitty baseline above. Revisit only actual key conflicts once Yazi's keymap is configured.
- Existing Zsh and Oh My Posh config files have not been supplied.
- Hardware/boot modules and flake.lock must be generated on the target. No Nix evaluation, build or GUI tests performed yet. Inspect the exact locked Nixpkgs/Home Manager revision before claiming compatibility.

References:
- https://wiki.nixos.org/wiki/I3
- https://docs.vicinae.com/quickstart/generic
- https://docs.vicinae.com/os-support
- https://wezterm.org/config/lua/keyassignment/ClearSelection.html
- https://wezterm.org/config/lua/config/front_end.html

## Legacy Polybar — prototype to be migrated to Waybar

Implemented initial bottom 25px single-line bar, current workspace label/menu, music controls (MPRIS), timer/stopwatch, CPU/RAM, optional GPU and battery/backlight/DDC, network status and default-route interface throughput, sound and microphone, layout, tray, calendar, monitoring and power-profile actions. Timer and stopwatch state is stored in XDG_STATE_HOME/workstation-panel as JSON, protected by per-kind flock locks and atomic replacement; it survives panel restarts, logout and reboot. Timestamped start/resume/pause/reset/adjustment/duration-change/completion events are appended to a local log and can be inspected with `workstation-panel history`. This is an event log only: there are no activity categories, session labels, daily summaries or productivity statistics. Timer completion is checked by Waybar polling, so a notification can be delayed while the panel is stopped. Stopwatch wheel adjustment is one second. MPD MPRIS integration will be added with media. GPU supports AMD sysfs and NVIDIA when nvidia-smi is available; Intel GPU reporting deferred. DDC requires an accessible I2C device and compatible display; no broad device permissions are granted automatically. Network rates are bytes/sec, default route only, not total of all interfaces. Battery percentage is average if multiple batteries exist. Test actual module actions, labels, fonts, one-line fit, GPU, power profiles, audio and DDC on target. No Nix evaluation or runtime tests yet.

References:
- https://polybar.readthedocs.io/en/latest/user/actions.html
- https://polybar.readthedocs.io/en/stable/user/modules/tray.html
- https://github.com/polybar/polybar/wiki/Module%3A-script

## Wayland Waybar — 2026-12-27

Completed the Waybar module set in `home/waybar.nix`: the 25 px bottom bar is limited to one selected Sway output and uses the shared Atom One Dark palette. The Sway output runner watches hotplug/output events, chooses the configured make/model/serial when available and otherwise uses a deterministic active-output fallback.

Modules include workspaces, persistent timer and stopwatch, MPRIS music, Syncthing, KDE Connect phone battery, Docker, CPU, memory, optional AMD/NVIDIA GPU use, default-route network and Wi-Fi throughput, US/RU keyboard layout, per-device hardware brightness, PipeWire output volume/default microphone, camera state, screen recording, averaged battery charge, power profile, SNI tray and clock. The microphone toggle remains bound to Ctrl+Alt+M and only changes mute state on the current default source. Audio device switching does not alter the selected device's saved gain or mute state. Brightness controls discover sysfs backlights and DDC/CI monitors separately; no XRandR software dimming or broad device permissions are used.

The user-managed tray uses one StatusNotifier registry with two presenters: Waybar contains visible icons, while a GTK Layer Shell popup contains overflow icons. Its manager can assign any registered icon to either area. Assignments are saved atomically with mode 0600 under `$XDG_STATE_HOME/workstation-panel/tray.json`. The popup uses the locked Nixpkgs `nwg-panel` SNI host/item implementation; changing assignments restarts only Waybar and its host, never the tray applications. The management entry remains available when there are no hidden icons.

Hardware/service-specific modules hide or report unavailable when their dependency is absent. Physical EDID selection and popup placement remain provisional until the actual displays are connected and configured. Python regression tests cover panel state/history, recording status, monitor selection, audio parsing, brightness command construction, tray state persistence and tray manager visibility. Nix evaluation/build and live Wayland, PipeWire, SNI, DDC, hardware and popup-fit testing have not been run.


## Git/SSH identity manager — implemented declaratively 2026-12-27

- Added the `git key` Git alias, backed by `scripts/git/key.py` and a Home Manager wrapper.
- Commands: `add`, `list`, `use`, `status`, `remove`. The legacy `git key <profile>` syntax remains a shorthand for `git key use <profile>`; `git key` with no arguments displays status.
- Profiles live in `$XDG_CONFIG_HOME/git-key/profiles.json`. The directory is mode 0700; profile and lock files are mode 0600. Updates use an exclusive lock and atomic replacement; symlinked profile files are rejected.
- Profiles hold only an ID, Git author name/email and SSH private-key path. Key contents and passphrases are never copied. Switching changes global `user.name`, `user.email` and `core.sshCommand`; repository-local settings retain precedence.
- Enabled the Home Manager OpenSSH agent. The selected key is added when the agent is available; otherwise the Git profile remains configured for direct SSH use.
- Preserved `core.quotePath = false` and the GitHub SSH-over-443 URL rewrite. No personal profiles are preloaded.
- Added nine Python regression tests covering storage permissions, symlink rejection, quoting, profile switching and the Git alias. They pass in the implementation environment.
- Register personal profiles on the installed workstation after importing SSH keys. Home Manager activation and real SSH clone/push remain to be performed on the physical workstation.

## Google Drive mount — implemented declaratively 2026-12-27

- Added `home/google-drive.nix` to the active workstation Home Manager profile. It installs rclone and defines the user unit `google-drive-mount.service`.
- The mount presents `gdrive:` as an ordinary FUSE filesystem directory at `~/Cloud/GoogleDrive`, accessible from Yazi, VS Code and other applications.
- NixOS FUSE support is enabled in `modules/services.nix`; the service uses foreground rclone with `Type=notify`, restart-on-failure and a preflight check that refuses symlinked or non-empty mount points.
- VFS cache is full mode (10 GiB limit, 24-hour age), with a 5-second write-back delay and a 5-minute directory cache / 1-minute Drive poll interval.
- OAuth client, access/refresh tokens and the VFS cache are not part of the Nix configuration. The user creates a personal OAuth client and the `gdrive:` remote locally following `docs/google-drive.md`.
- Per-file sync indicators in Yazi remain deferred. The FUSE mount is an on-demand remote filesystem, not a complete offline mirror.
- Nix evaluation/build and actual OAuth, mount, upload/download and Yazi workflows remain unverified on physical hardware.

## Shell and file managers

Added Home Manager Zsh with completion, autosuggestions, syntax highlighting, shared history, prefix-based arrow search, fzf/zoxide, eza/bat/delta and provisional two-line Oh My Posh prompt. Linux-native opn/reveal/cc helpers and the Git/SSH identity manager (`git key`) are implemented; cf/pf, backup/backup_size and exact alias/prompt migration remain separately tracked. Git identities and private keys are never embedded in the Nix configuration.

Yazi is implemented in `home/yazi.nix` as the sole file manager for the Wayland workstation. It retains the stock keymap and file operations, adds only Yazi-local `Ctrl+Shift+C` path copying and plugin actions, uses Kitty as the directory launch host, and keeps the standard preview settings. The six approved plugins are declared through Home Manager; Nixpkgs supplies `yamb`, `ouch`, `git` and `toggle-pane` from the locked package set, while `what-size` and `exifaudio` are vendored at immutable commits under `home/yazi-plugins`. No Thunar, Xarchiver, Chafa or second file manager is added by the target Yazi module.

Yazi's wrapper uses the RAR-capable 7-Zip package and only the selected preview dependencies. Its associations route source/text to VS Code, PDF and Office documents to `document-viewer`, images to nsxiv, audio/video to mpv and HTML to Chrome. Archive extraction stays with Yazi. Git status is read-only; bookmark state is mutable user data shared by all Yazi instances. This is declarative implementation status, not runtime verification.

Still required before activation: Nix evaluation/build; verify Kitty image protocol, clipboard and trash/restore; plugin loading and operations; previews for supported formats; archive compression/extraction; MIME and XDG directory handling; shared bookmarks across two Yazi instances; and Kitty DnD in both directions for Wayland and XWayland applications. No physical or GUI test has been performed.

References:
- https://yazi-rs.github.io/docs/configuration/keymap/
- https://yazi-rs.github.io/docs/configuration/yazi/
- https://nix-community.github.io/home-manager/options/home-manager/programs/zsh.html
- https://nix-community.github.io/home-manager/options/home-manager/programs/yazi.html
- https://sw.kovidgoyal.net/kitty/dnd-protocol/
- https://yazi-rs.github.io/docs/next/dnd/
- https://yazi-rs.github.io/docs/configuration/keymap/
- https://wezterm.org/config/lua/pane/get_foreground_process_name.html
- https://wiki.nixos.org/wiki/Thunar

## Editors and development

Legacy implementation note: the earlier prototype installed IntelliJ IDEA and Fresh. This is superseded. The target contains VS Code as the only graphical editor; Java is handled in VS Code through JDK 25 and JDTLS. Codex CLI is mandatory and is run in an adjacent Kitty/Sway window. Preserve the partial Atom One Dark theme and 30-second autosave, but finish the VS Code configuration and install only necessary language extensions. No second IDE/editor is to be installed.

VS Code migration decisions: `chat.disableAIFeatures = true` disables the built-in VS Code AI/Copilot features; the separately selected OpenAI ChatGPT and Codex Audio extensions remain installed. The Spotless task is not part of the final profile. F5 remains unbound, including the development-mode reload action. `Ctrl+Esc` (backtick) and `Ctrl+Alt+Shift+T` (tilde) are system-level shortcuts configured in `home/sway.nix` through `wtype`, not editor keybindings. Their behavior still needs runtime verification.

Added GCC/GDB/Clang/clangd/CMake/Ninja/Make/GoogleTest, JDK 25, Maven/Gradle/JDTLS, Python/uv, Node.js 26, Docker Compose/Lazydocker, Posting, nixfmt/nixd. Rootless Docker selected for safer access, with DOCKER_HOST set. The rootless daemon now enables BuildKit cache garbage collection with a 20 GB `defaultKeepStorage` limit and `experimental = false`, migrated from the reviewed Windows daemon preferences. Privileged containers, some network operations and low ports may need different setup. Test Docker/Compose and cache collection after login. Project-specific libraries (including GTest) should be explicitly supplied in a Nix devShell; installing a library in the user profile does not guarantee automatic header/library lookup.

Legacy prototype note: its WezTerm configuration and Fresh foreground handling are not the target. The approved target uses Kitty, routes Yazi text files to VS Code and excludes Fresh. Verify only the final Kitty/Yazi key conflicts, system clipboard and editor opening on the physical Wayland target; do not build process detection pre-emptively.

References:
- https://getfresh.dev/docs/features/lsp
- https://getfresh.dev/docs/features/editing
- https://getfresh.dev/docs/features/themes
- https://wiki.nixos.org/wiki/Docker

## Internet and communications

Added Chrome (default HTTP/HTTPS and HTML handler), Firefox, Telegram Desktop, AmneziaVPN and Crow Translate. No Discord, extra VPN client, terminal Telegram or keyboard-navigation extensions. Browser profiles and credentials remain mutable and outside Git. No forced browser policies or automatic VPN connection. Bitwarden Desktop is intentionally excluded; the user will install the Bitwarden extensions manually in Chrome and Firefox. Crow Translate should use the native Qt 6 NixOS package and Stylix Qt integration (`qtct`/`qt6ct`) for the Atom One Dark palette; verify that the main window, settings and tray menu inherit the theme, and avoid AppImage/Flatpak variants if they bypass host Qt styling. Other browser extension installation, Crow Translate selection shortcuts, Telegram URL handler and tray behavior remain to be tested/configured. AmneziaVPN package availability and privileged networking helper integration must be checked on the locked Nixpkgs revision and target; no broad sudo or device permissions added. Package names and desktop IDs are provisional until evaluation and runtime checks. No Nix build performed.

## Multimedia

Added MPD with local-only TCP listener and PipeWire output, rmpc, mpd-mpris bridge started by i3 for Polybar, mpv, Parabolic, yt-dlp, FFmpeg, OBS Studio, Shotcut, GIMP, nsxiv and Flameshot. HandBrake was considered but is excluded from the approved package set; FFmpeg remains required for recording, previews and multimedia support. Music directory defaults to ~/Music; create/populate it and run mpc-equivalent library update in rmpc. No automatic playback. Yazi media opener uses mpv; GUI playback is the baseline, terminal video rendering deferred. MIME associations provisional until desktop IDs are checked.

Print saves the whole screen, Alt+Print saves the active window, Super+Shift+E opens Flameshot region annotation, Super+Shift+X opens OBS (does not start recording automatically). Existing Super+Shift+S clipboard capture retained. Bare Shift+E/X not intercepted to preserve typing. Screenshot directory ~/Pictures/Screenshots chosen provisionally; unique filenames and cleanup on capture failure. Both OBS recording profiles, scene collections and initial recording hotkeys are now seeded by Home Manager. Screen/window portal permission, webcam selection, audio sources, actual recording and profile switching still require target-session checks; no automatic recording. rmpc theme/keymap, MPD bridge behavior, audio output, actual screenshot bindings and package availability require runtime checks. Fixed Polybar script path from home/ to repository scripts/. No Nix evaluation or build performed.

## Phone integration and region recording

KDE Connect Home Manager service and indicator enabled; pair manually. Firewall ports TCP/UDP 1714-1764 are not opened globally; allow on a trusted interface after identifying it. Android clipboard restrictions apply. Legacy X11 recording: `slop` selects a region and a transient user service runs FFmpeg with `x11grab`; this is not OBS. The Wayland target will use `slurp` + `wf-recorder` and FFmpeg for segment concatenation; no audio is enabled by default. OBS remains separate.

## Documents

Added Obsidian, Okular, LibreOffice, Qalculate GUI and CLI. document-viewer opens PDFs directly and converts DOCX/XLSX/PPTX with an isolated LibreOffice profile, SHA-256 content/format/converter identity, atomic cache publication and serialized access. Cache PDF budget 256 MiB, 30-day expiry and LRU pruning on invocation. Current-login previews are conservatively protected until runtime directory removal; --clear-cache removes only unprotected previews. Oversized/full-cache or failed conversions fall back to LibreOffice view mode with notification. Temporary conversion files are outside the PDF budget but removed after normal completion. Stable paths support Okular reading history; Okular metadata is not cleared. Home Manager now seeds Okular with inverted page colors, Fit Page default zoom, tabs for new documents and per-document last-page restoration, translated from SumatraPDF. Obsidian's global en-US spell-check preference is also seeded; vault-specific appearance and plugins await the actual Linux vault. Verify these settings after first launch, along with reading position after reconversion, conversion fidelity, MIME associations and Yazi rule schema. No Nix build or GUI tests performed.

## Storage and synchronization

Added user Syncthing service (no tray), VeraCrypt, p7zip, qBittorrent and Xarchiver as graphical archive frontend. The legacy prototype includes a Thunar archive plugin and Yazi archive opener. The target uses Yazi only; verify Yazi archive opener/plugin discovery, package names and desktop IDs. Syncthing devices and folders are configured manually via local GUI at http://127.0.0.1:8384; no credentials, device IDs, or folders invented. No global firewall ports opened; direct LAN sync may need trusted-interface rules. qBittorrent and VeraCrypt are manual launch only. VeraCrypt privilege/mount integration needs target testing; no blanket sudo permissions. No separate backup service. Syncthing progress Polybar module and other additional indicators pending. No Nix evaluation or runtime tests performed.

## Additional Polybar indicators

Added running Docker container count (hidden at zero; click Lazydocker), Syncthing weighted byte completion across local and connected remote folder copies (unknown if any configured peer unavailable; click local GUI), phone connectivity and battery via KDE Connect CLI/D-Bus, and microphone active direct source-to-running-capture-stream link detection via PipeWire (may miss indirect/filter graphs). Syncthing activity is inferred from local syncing state or traffic delta while incomplete; not exact file-transfer proof. API key read locally from standard Syncthing XML config, never logged. Custom GUI address/config paths not supported yet. KDE Connect incoming clipboard and file transfer events deliberately pending actual D-Bus interface inspection; generic clipboard changes cannot establish origin. No outgoing clipboard indicator. Verify package names, D-Bus property, Polybar formatting, rootless Docker socket environment, microphone graph and Syncthing API on target. No build or runtime tests performed.

## Compact panel

Reordered optional modules toward center; left workspace/timer/stopwatch/phone/sync/music/docker/recording, right camera/battery/brightness/GPU/CPU/RAM/speed/network/mic/volume/layout/tray/date. Nerd Font glyphs provisional, 2px margin each side, music 12 characters, decimal MB/s without units, DD/MM HH:MM. NetworkManager connectivity color and cached Wi-Fi signal; connectivity check availability depends on NetworkManager configuration. Camera detects running PipeWire video sources and visible V4L2 open descriptors (amber for access, not proof of capture); no unsafe global camera toggle. Right click shows visible process IDs. KDE Connect charging property provisional; clipboard and transfer events still pending. Variable width labels and tray can still move adjacent modules; no fixed-width guarantees. No build/runtime tests.

### Audio and network iteration
Added provisional WirePlumber output icon and input/output selection dialogs, fixed-width SSID (iwgetid, connection name fallback), numeric padding. Audio dialog applies changes on confirmation, not live; gain meter, proper brightness menu, dynamic separators, and split tray pending. No runtime verification.

### Recording and display iteration
Recorder now captures independent H264 MKV segments, pauses by finalizing a segment, resumes with a new segment, and joins using concat stream copy on explicit stop. Failed joins retain segments. Idle/paused/recording indicators; right click stops, Win+Ctrl+Shift+X stops (new provisional shortcut). Display popup exposes independent XRandR software dimming (10–100%, confirmation applies); hardware wheel path retained, software fallback when hardware unavailable. Combined hardware/software scale and output-to-DDC mapping still pending; popup and wheel may represent different quantities. No runtime tests.

### Tray and device status iteration
The previous Polybar prototype used a separate arrow that toggled the entire tray; this is superseded. The target requires a user-managed visible/overflow tray where any icon can move both directions without restarting its application, with no hardcoded priority app list. The custom SNI host/controller is not yet selected.

### Optional panel groups and fixed labels
The music and battery group separators now belong to the corresponding script modules, so an empty module hides its own preceding separator. Other groups retain static separators because each contains an always-present module under normal operation. Music may be absent; the remaining timer and tray groups still have exactly one separator. SSID and track name padding uses nonbreaking spaces to survive ASCII whitespace trimming. Python unit tests cover truncation, padding, and absent/stopped player states. Actual rendered widths, glyphs and separator spacing still require an X11 test.

### Audio device menu iteration
The volume and microphone dialogs now separate device switching from level and mute adjustments. Selecting a new device and pressing Switch changes the WirePlumber default without setting its volume or mute state; the menu then reloads its current values. Gain and mute on a stale dialog are rejected if the default changed or the node disappeared/reused its ID (compare object.serial and node.name). Empty or unidentified defaults fall back to pavucontrol. The compact slider applies after confirmation; live input levels and advanced routing are exposed via pavucontrol. Output icon recognizes HDMI/DisplayPort before generic headphone hints, and Bluetooth via explicit properties. A capture connection can still be active when the default microphone is muted; red muted icon plus ! means a visible direct capture link is active, not proof of audible recording or that all sources are muted. No continuous background audio sampling was added. Device profiles, current stream migration, actual meter and visual behavior still require PipeWire/X11 runtime testing.

### Muted output indicator
The output widget preserves exactly one device-type icon (speakers, HDMI/display, headphones, USB or generic). When the current output is muted, show the same icon in the muted palette color without volume percentage or a separate mute glyph. Unmuted output continues to show its actual level. This correction does not change mute or default-device switching behavior.

Bluetooth headphones use the single Nerd Font glyph U+F0970; wired headphones retain U+F02CB. Actual font rendering remains to be checked.

Software brightness dialog rejects non-finite or out-of-range slider values and clamps initial slider display to its supported range. Hardware/software unified scale and monitor mapping remain pending.


## Zsh backup and file clipboard helpers — 2026-12-27

- Ported the WSL `backup_size` / `backup-size` and `backup` commands to Linux. Their Zsh entry points live in `home/zsh/backup.zsh`; the standalone Python scanner is `scripts/backup/scan.py`.
- Retained the original `.backupignore` matcher behavior, including ordered include/exclude rules, `#include`, custom escape characters and case-insensitive patterns. Backups retain empty directories and symbolic links; `backup_size` reports uncompressed size and does not create an archive.
- Uses the pinned Nixpkgs `_7zz` package. `backup SOURCE [ARCHIVE.7z]` creates a 7z archive, offers optional password encryption (including header encryption), warns and asks before an unfiltered backup when `.backupignore` is absent, and asks before replacing an existing explicitly named archive.
- Added `cf PATH [PATH ...]` and `pf` for file-object clipboard operations. They use Wayland `text/uri-list` through `wl-copy` / `wl-paste`; copied clipboard entries are file references, not file contents. `pf` pastes into the current working directory. Existing destination names are not overwritten.
- Home Manager installs `_7zz` and `wl-clipboard`, and sources the helper definitions from `home/zsh.nix`. Runtime verification still requires a Wayland session; GitHub CI checks parsing/evaluation, not live clipboard or archive behavior.
