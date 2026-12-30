# Approved requirements

This document records design decisions, not implementation status.

## System
- NixOS 26.11 stable, x86_64-linux, hostname nixos, user ilumjin, en_US.UTF-8, Europe/Moscow, US/RU keyboard.
- NetworkManager, PipeWire + WirePlumber, Bluetooth, firewall, allowUnfree; Zsh; Nix flakes + Home Manager NixOS module. No automatic system updates. Weekly GC deleting generations older than 30 days; automatic store optimisation.
- Primary target is a physical workstation with support for one or two monitors. The previous VM host remains useful as a reference or optional smoke-test target, but it is no longer the primary deployment target. Keep hardware and boot settings generated on the actual target; do not invent device identifiers. No SSH server by default.

## Storage and encryption
- Encrypt the NixOS root partition with LUKS2 and place ext4 inside the `/dev/mapper/cryptroot` mapping. Prompt for a passphrase from the initrd on every NixOS boot; do not configure TPM-based automatic unlocking. Keep the dedicated NixOS EFI System Partition unencrypted. Leave the existing Windows BitLocker volumes and EFI partition separate and untouched.

## Desktop
- Wayland with Sway as the initial compositor/window manager. Hyprland is a possible future migration only if Sway proves insufficient; it is not part of the initial system. The target is a physical workstation, not a single-monitor VM.
- Ly remains the display manager. Waybar replaces Polybar. Vicinae provides application launch/search, file search, calculator/history and clipboard history. Keep Dunst and an LXQt PolicyKit authentication agent, subject to Wayland runtime verification.
- Use Wayland-native clipboard and capture tools. Replace X11-only utilities such as xclip, maim, slop, xsetroot, i3lock and xss-lock with compatible alternatives; preserve the approved screenshot, annotation, recording and clipboard workflows. Use swaylock/swayidle for screen locking and a Wayland-compatible background mechanism where needed. Do not add a separate compositor: Sway provides compositing.
- Automatically lock the session after 300 seconds of compositor-observed inactivity (initial default). The manual Sway lock shortcut, logind lock requests and pre-suspend requests use the same lock service.
- Screen power policy: once the session has actually become locked (manual, 300-second automatic idle, logind-requested or pre-suspend), wait 60 seconds without further user input and then power off every connected display through Sway output power management. The countdown begins only after swaylock confirms that the compositor has locked the session, not when the last input event occurred or when locking was requested. Any subsequent keyboard or pointer activity powers the displays back on immediately, but the session remains locked until successful authentication. This is display power-off only: do not suspend the computer, terminate applications or log out as part of this timer. If activity occurs before the display turns off, restart the 60-second inactivity countdown while keeping the session locked.
- Eight workspaces remain in this order: 1, 2, 3, F1, F2, 4, 5, 6. F3 is not a workspace. Application assignment can be added later; exact application-to-workspace assignments remain deferred.
- Default ordinary application windows to tiling. Provide a dedicated Vicinae command, "Window behavior for this application", operating on the currently focused window. Show the detected application identity and offer exactly three actions: Always tile, Always float, Reset to default.
- Identify native Wayland applications by their stable `app_id`; for XWayland windows use `class` (and `instance` only when needed to disambiguate). Do not match by window title. Store per-application choices as mutable data in `$XDG_STATE_HOME/sway/window-rules.json` (normally `~/.local/state/sway/window-rules.json`), never in the Nix store.
- A selection changes the focused normal application window immediately and governs future windows matching that application identity. Reset removes the explicit override and restores the system defaults. Preserve other already-open windows; do not unexpectedly rearrange an entire desktop when changing one rule.
- A lightweight user-session service subscribes to Sway IPC window events and applies saved rules to newly created windows; it must not poll continuously. The Vicinae command reads the focused container through Sway IPC and updates the rule store safely and atomically.
- Explicit per-application rules apply to ordinary top-level application windows. Dialogs, utility/transient windows and picture-in-picture keep their floating defaults regardless of the parent application's rule, so file pickers and utility dialogs remain usable. Normal windows tile by default when no explicit rule exists.
- Keep Alt+T as a temporary floating toggle for the active window; it does not create or modify a persistent rule. This feature controls only tiling/floating and does not assign workspaces, sizes or positions.
- Support one- and two-monitor use, including frequent monitor connect/disconnect and displays with different physical sizes, resolutions and pixel densities. Configure position, resolution and scale per output, identifying displays by stable output identity where possible. Exact scale factors must be chosen after collecting the real monitor models/EDIDs; do not guess them. Test fractional scaling and XWayland applications for blur or inconsistent sizing before deciding whether an exception or alternative compositor is needed.
- In addition to the existing `workstation-display` CLI, provide a future graphical display-layout editor similar to Windows Display Settings. Show each connected monitor as a draggable rectangle on a virtual desktop; allow the user to place monitors left/right/above/below one another and adjust their relative logical X/Y positions so pointer movement crosses the intended shared edges. Expose each output's resolution/refresh rate, scale, rotation and enable/disable state, and support mirror/extend arrangements where Sway permits them. Preview and apply changes with a short confirmation countdown and automatically restore the previous working layout if the user does not confirm. Persist the layout in the existing EDID-based `~/.config/workstation/displays.json` state and generate Sway output configuration through the existing `workstation-display` backend; do not create a second independent source of monitor state. Keep the CLI as a fallback. Investigate `nwg-displays` as a UI/reference, but do not integrate it unchanged if it writes a separate connector-based output file.
- Tiled windows have no gaps: Sway inner gaps 0 px and outer gaps 0 px on every workspace and output. This prevents exposed strips around tiled windows and between them. Keep 1 px window borders, active #888888, inactive #353535, hidden normal titlebars, no animations, rounded corners or transparency. Focus follows explicit click/keyboard input, not mouse hover.
- Centralize the Atom One Dark palette through Stylix using a custom Base16-compatible scheme derived from the existing palette. Apply it to Sway, Waybar, Kitty, VS Code, GTK and Qt where supported; for unsupported applications, consume the same palette explicitly rather than inventing a different theme. Keep the shared background #282C34 and panel #21252B.
- Keep Atom One Dark as the initial and currently selected system theme. Prepare a system-wide theme profile mechanism: each named theme lives in a single declarative palette definition with Base16 colors plus any additional semantic roles, and every application adapter consumes that same profile. Do not add alternative palettes until they are separately selected and validated.
- Generate one NixOS Flake configuration variant per available theme from the same workstation system, hardware and Home Manager modules (for example, `workstation-one-dark`, later `workstation-<theme-id>`). Switching themes must not duplicate or fork the workstation configuration. The selected theme ID is part of the generated system configuration and is readable from the running system.
- Provide a keyboard-first `theme` command with `theme list`, `theme current` and `theme <theme-id>`. Selecting a theme activates the matching configuration through the normal NixOS generation switch, with a rollback path. Do not modify tracked source files, mutate Nix-store data or rely on impure evaluation to remember the selection.
- Theme activation must use a small set of application-specific reload adapters. Reload Sway and restart only session components that can be restarted safely (such as Waybar); do not kill user applications or discard unsaved work. Applications that cannot reload their color scheme safely pick it up on their next launch, and the command must report this limitation.
- Keep wallpaper selection independent from the color-theme selector. A photograph or solid wallpaper must not silently generate or replace the selected palette. Keep the chosen Base16 scheme explicit in Stylix even when a wallpaper is configured; wallpaper changes are a separate operation.
- Remove the standalone Adwaita-dark GTK override. GTK and Qt should obtain their theme from Stylix where supported; document any libadwaita or other application-specific limitations instead of silently accepting a different palette.
- Keep FiraCode Nerd Font Mono, Noto Sans, Noto Color Emoji and Papirus Dark. Replace Bibata Modern Classic with a custom Simp1e cursor theme generated reproducibly from the Simp1e project's cursor generator and styled with the Atom One Dark palette. Initial design colors: pointer fill #ABB2BF, outline #282C34, with One Dark accents #61AFEF, #98C379, #E5C07B, #E06C75 and #56B6C2 for appropriate cursor roles. Package the generated theme reproducibly and select it through Stylix.
- US/RU by the unmodified physical grave key (standard PC keyboard XKB keycode 49); right Alt is remapped to left Ctrl; Caps Lock remains native and unchanged; mouse acceleration off provisionally. The grave key is reserved for layout switching; type a literal grave with Ctrl+Esc. Verify both keyboard layouts and all layout-independent shortcuts on the physical machine.


## Hardware and peripheral management
- Bluetooth remains enabled through BlueZ. Add one Bluetooth indicator to the right-hand side of Waybar, near network status. Left-click opens the compact Bluetooth quick panel containing only previously paired devices and a Bluetooth power switch. The quick panel supports connect/disconnect, shows connecting and failure states, and scrolls when the paired-device list is long. It does not provide discovery or an Add device button. A separate Open Bluetooth Manager action launches Blueman Manager for discovery, pairing, forgetting and detailed device management. Use one Nerd Font Material Design glyph at a time: powered on with no connection `󰂯` (`md-bluetooth`, U+F00AF), connected `󰂱` (`md-bluetooth_connect`, U+F00B1), and off/disabled `󰂲` (`md-bluetooth_off`, U+F00B2). A missing controller uses the off/unavailable glyph with a tooltip explaining the missing controller. Do not append a textual connection count or device name to the bar. The tooltip shows the number of connected devices and enumerates their names; battery percentage may be included when BlueZ exposes it. Do not run a second Blueman tray applet.
- Add UDisks2 and `udiskie` for removable storage. Provide a tray menu and notifications for USB drives, memory cards and other removable media, with explicit user actions to mount, unmount and safely eject. Automatic mounting is disabled initially; inserting media must not silently mount it. Use the standard per-user mount location under `/run/media/$USER` and Polkit authorization. Yazi remains the only file manager and is used to browse mounted volumes; do not add a second graphical file manager or archive manager.
- Add KDE Kamoso as the dedicated camera application for live preview, taking photos and recording video. This application is separate from the existing Waybar camera privacy/status indicator; it does not replace camera block/unblock controls.
- Add Audacity as the dedicated microphone/audio recording and editing application. It must be able to select the current PipeWire/PulseAudio input and record from it; it must not change the system default input or mute state on its own. Keep the existing Waybar microphone controls and screen recorder separate. No Windows application profile or device-specific audio configuration is migrated initially.
- Keep Qpwgraph as an optional candidate, not a default dependency. It may be added later only if advanced PipeWire routing or graph inspection proves useful; normal device selection and volume controls remain covered by the existing Waybar controls and `pavucontrol`.

## Global keys
- Alt + 1/2/3/F1/F2/4/5/6 selects the matching workspace. Add Shift to move the focused window. F3 is not a workspace, and both Alt+F3 and Alt+Shift+F3 remain unbound; no replacement is assigned.
- Alt+arrows focus, Alt+Shift+arrows move; Alt+S next active workspace; Alt+F4 close; Alt+U/P shrink/grow (initial step 5 percentage points, direction and floating-window behavior need testing); Alt+T temporary floating toggle; Alt+Tab opens the application/window switcher scoped to the output under the pointer; Alt+Shift+Tab moves backward in that switcher; Alt+H/V split; Alt+W tabbed. No Alt+A or Alt+R resize mode. No stacking shortcut. Alt+Q has no custom action. Do not port the Windhawk Alt+Q or Alt+W remappings. Super+grave toggles fullscreen for the focused window, including a floating window; fullscreen must not change its floating/tiling classification, and leaving fullscreen restores its previous floating geometry/state.
- Ctrl+Alt+T Kitty, Ctrl+Alt+M toggles mute on the current default microphone, Super+Space Vicinae, Super+V clipboard history, Super+L lock, Super+Shift+S selects a screenshot region and copies the image to the clipboard without saving a file, Super+Shift+E selects a screenshot region and opens a PNG Save As dialog with an editable filename; remember the last successfully used directory across sessions and reopen the dialog there, Super+Shift+O selects a region for local Russian/English OCR and copies recognized text to the clipboard, Super+E Yazi. Ctrl+Shift+C is a Yazi-only action that copies the paths of selected files to the system clipboard; it must not be intercepted globally by Sway. The microphone shortcut must not switch input devices. Revalidate all bindings for Sway and both keyboard layouts.
- Ctrl+Esc types a literal backtick (`), and Ctrl+Alt+Shift+T types a literal tilde (`~`) at the system level in any focused application. Implement these as Sway bindings, not VS Code bindings; they must work in the editor, integrated/external terminals and other applications under both US and RU layouts. The unmodified physical grave key (XKB keycode 49) switches US/RU layout; type the character itself with Ctrl+Esc. Verify both generated characters in both layouts.
- Preserve the screenshot workflows: region-to-image-clipboard without a file, region Save As with a selectable PNG destination/name, optional Satty annotation, full-screen and active-window screenshots, and region OCR to a text clipboard. OCR uses local Tesseract with Russian and English trained data. Keep the workflows separate; do not save files from the clipboard or OCR shortcuts. Use Wayland-compatible capture tools and review key conflicts; do not globally intercept ordinary typing.

## System input controls
- Provide a visible, keyboard-accessible input-control panel in Bootstrap v2, opened by Super+I or the keyboard icon in the top Waybar. It controls only system-level input remappings and hold-based input actions not owned by Sway or applications. Give every managed action its own enable/disable switch; do not add a global master switch. Show the current state, persist each choice separately in `$XDG_STATE_HOME/workstation/input-actions.json` (normally `~/.local/state/workstation/input-actions.json`), enable every action by default at session start, and apply changes immediately without rebuilding NixOS or editing files in the Nix store. Keep Super+I available regardless of individual action states. The Bootstrap implementation is source-integrated but still requires Python tests, Nix evaluation/build and physical runtime acceptance. Workstation may consume the same persisted input state, but its own GUI entry point remains a separate follow-up.
- The panel's scope is limited to the separate system input backend: Right Alt → Left Ctrl remapping; Fn-like navigation through Menu/Help; Super+A and Super+Z held-scroll directions; the Super+Alt+A slow/fast speed toggle; and XButton2/XButton1 held-scroll directions. Each direction and the speed toggle must be independently controllable.
- Explicitly exclude all Sway-owned bindings, including workspace/window management, physical grave layout switching, Ctrl+Esc grave input, Ctrl+Alt+Shift+T tilde input, Super+grave fullscreen, and the monitor-local Alt+Tab switcher. Also exclude application-owned bindings such as Yazi's Ctrl+Shift+C path-copy action and Kitty's terminal shortcuts. Those remain configured by their owning compositor/application and are not duplicated or toggled by this panel.
- The keyd runtime helper exposes only the three approved keyboard remappings through a fixed, validated command interface; the desktop user is not added to the privileged keyd IPC group. The remaining five switches control the held-scroll backend. Bootstrap applies persisted keyd settings at Sway session start. No Sway-owned or application-owned shortcuts are included.

## Waybar

This section is the authoritative approved user-facing specification for the Waybar panel. It supersedes older Waybar-specific descriptions and corrections elsewhere in this document. It describes visible behavior and interaction, not a required implementation language, script layout or exact Waybar configuration syntax. The HTML Waybar preview is the visual and interaction reference for the layout, popup behavior and states described here; it is not proof that those behaviors are already implemented in the NixOS source.

### 1. Panel geometry, visual language and layout

- Replace the X11 Polybar implementation with Waybar. Use one horizontal, single-line panel, approximately 25 px high, at the bottom edge of the designated main physical monitor. Select that monitor by stable display identity after the real hardware is known. Do not create a second panel when another output is connected.
- The panel has three layout zones: left modules, a compact center tray area, and right modules. Keep the center tray area anchored between the left and right zones; do not center the tray contents as a group in a way that makes the arrow or icons jump when their count changes.
- Preserve this exact order from the left edge toward the right edge:
  1. Active Sway workspace.
  2. Syncthing status.
  3. KDE Connect phone status.
  4. CPU, RAM, GPU and Docker.
  5. Timer and stopwatch.
  6. Music status and track information.
  7. The tray overflow arrow, followed by visible tray icons in the center zone.
  8. Recording indicator.
  9. Microphone and camera indicators.
  10. Network identity, network transfer rates and Bluetooth.
  11. Output device/volume, brightness and keyboard layout.
  12. Weekday, date and time.
  13. Computer battery at the far right.
- Keep recording in its own visual group, separate from the microphone/camera group. Keep the network identity, transfer-rate and Bluetooth indicators together. Separate the keyboard-layout indicator from adjacent controls on both sides. Give the clock and battery their own clearly separated groups.
- Use subdued, thin vertical separators between logical groups. Never put a separator at the left or right outer edge. Do not create double separators or leave a separator where its entire group is hidden. The boundary immediately after the music block is intentional: the tray arrow follows it and stays fixed before all visible tray icons.
- Balance the padding on both sides of every separator. No label or glyph may touch a divider. The clock group must have enough internal width and horizontal padding for the full weekday label (including “Monday”) to remain comfortably inside its boundaries. Use the same visual spacing system across audio, brightness, language, clock and battery modules; individual widths may differ where the content requires it.
- Keep widths stable where practical so the panel does not jump as values change. Use tabular numerals for percentages, elapsed time, dates and transfer rates. Truncate variable-length names with one ellipsis and consistent cell-width handling; do not let a long SSID, song title or artist overlap another module.
- Use the centralized Atom One Dark palette, a monospaced FiraCode Nerd Font Mono face and the established compact font size. Keep the panel visually flat: no gradients, no hover gradients, no decorative icon frames, no square tile backgrounds around tray items and no unnecessary animation.
- Every label, tooltip, menu, popup and button that belongs to the actual Waybar interface must be in English. This requirement applies to the panel and its popups, not to documentation prose or to controls that exist only below the HTML preview.
- Do not display an auxiliary demo/scenario toolbar in the real desktop. The state selector under the HTML preview is a test harness only and is not part of Waybar.

### 2. Shared popup behavior

- Every popup must be anchored to the specific panel item that opened it. It must appear immediately above that item, with its pointer/caret aimed at the item. Never position a module popup at the center of the monitor or at a generic fixed screen coordinate.
- Calculate the popup position after its content has been laid out. Keep the full popup inside the available monitor work area. If there is insufficient room above the anchor, place it below the anchor; if horizontal space is limited, shift it inward while keeping the pointer aligned as closely as possible.
- Recalculate the position when the popup content changes, the panel/desktop geometry changes or the output is resized. Each popup has its own appropriate width and maximum height; long lists scroll internally instead of growing off-screen.
- Only one panel popup is open at a time. Close it with Escape, a click outside it, or loss of focus. Do not add a close X to compact popups. Do not let scrolling inside one pane scroll another independent pane.
- Use the same Atom One Dark surface, typography, restrained border and square-corner treatment across popups. Do not show a centered on-screen display (OSD), toast or overlay when volume, input gain, brightness, power profile or another panel value is changed. The setting itself and the relevant panel value are sufficient feedback.

### 3. Workspace indicator

- Show exactly one workspace identifier: the active workspace on the Sway output to which this panel belongs. Do not show the globally focused workspace from a different output.
- Use the approved workspace names and order: 1, 2, 3, F1, F2, 4, 5, 6.
- An empty workspace is still an active workspace and must still be shown. There are no separate visual states for empty, visible, urgent, persistent or inactive workspaces in this indicator.
- The module is display-only. It has no left-click, right-click, middle-click or scroll action. Do not show other workspaces as buttons and do not make this module a workspace switcher.

### 4. Syncthing and phone status

**Syncthing**
- Show the Syncthing icon and folder completion percentage. Use the percentage for normal progress states; an error may replace the percentage with the error indication.
- Support these distinct states:
  - **Complete / idle:** all monitored changes are synchronized; green.
  - **Syncing:** transfer or verification is in progress; blue.
  - **Pending:** changes are waiting to be synchronized; yellow.
  - **Paused:** synchronization is intentionally paused; dark gray, visually darker than the completed state.
  - **Error:** Syncthing reports a folder or device error; red.
- Left-click opens the Syncthing Web UI. Do not use the Waybar module as a folder manager.

**KDE Connect phone**
- Show a phone glyph and the phone battery percentage when a paired phone is connected and provides a battery value.
- Support these display states and colors:
  - **Disconnected / unavailable:** gray phone glyph; omit the battery percentage.
  - **Connected, not charging:** normal foreground white.
  - **Charging:** yellow.
  - **Low battery:** red. The low-battery threshold is 15% or lower.
- A missing battery reading must not be mistaken for a disconnected phone. Do not display a fabricated percentage.
- Left-click opens the KDE Connect application. Phone status and battery are separate from the Syncthing status.

### 5. Resource and Docker indicators

- Keep CPU, RAM and GPU as compact icon-plus-percentage indicators with fixed-width numeric fields. Use tooltips for additional detail. These indicators have no click, right-click, middle-click or scroll action.
- Use the following warning thresholds:
  - CPU: normal below 70%, warning from 70% through 89%, critical from 90%.
  - GPU: normal below 70%, warning from 70% through 89%, critical from 90%.
  - RAM: normal below 75%, warning from 75% through 89%, critical from 90%.
- Use the normal foreground below the warning threshold, yellow for warning and red for critical. If a reading is unavailable, do not present a fabricated percentage; use an unavailable indication or hide the GPU indicator if the GPU cannot be detected.
- Docker is icon-only; do not append a container count. Its states are:
  - **Unavailable:** Docker daemon cannot be queried; dim the icon.
  - **Idle:** daemon is available but no containers are running; use the normal foreground.
  - **Active:** one or more containers are running; green.
- The number and details of running containers may be included in the tooltip only. Left-click opens Lazydocker. Do not open a separate Docker dashboard popup in Waybar.

### 6. Timer and stopwatch

Both modules always show their time value. Their status glyph changes with the running state; do not remove the time when paused or finished.

**Timer**
- Show a play triangle while counting down. When paused or stopped, show the timer glyph instead. Keep the remaining time visible in both states.
- Left-click toggles between running and paused. When the timer reaches zero, it becomes finished/stopped and displays 00:00 with the finished visual state.
- While paused, mouse-wheel up adds 10 seconds and mouse-wheel down subtracts 10 seconds. Clamp the value at zero. While the timer is running, scrolling must not change its value.
- Right-click while the timer is stopped or paused opens a compact Timer settings popup. Right-click while it is running does not change its duration.
- The popup contains a default-duration field in MM:SS format, for example 42:00, validation that seconds are 00–59, a Save default action and a Reset timer action. Reject malformed values and zero duration.
- Save default changes the stored default duration; it does not unexpectedly restart the current countdown. Reset timer stops the timer and loads the saved default duration. The saved default is used for subsequent resets and should survive panel restarts.
- Do not expose a second duration editor while the timer is running. Do not let the timer's right-click action silently reset it.

**Stopwatch**
- Show a play triangle while counting up. When paused, show the stopwatch glyph and the frozen elapsed time.
- Left-click toggles between running and paused. Right-click resets the stopwatch to 00:00 and stops it.
- Mouse-wheel scrolling never changes stopwatch time. There is no manual duration editor for the stopwatch.

**History**
- Keep persistent timer/stopwatch history at $XDG_STATE_HOME/workstation-panel/history.log (normally ~/.local/state/workstation-panel/history.log).
- Record a timestamp, instrument, action and relevant duration/elapsed value for start, pause, resume, reset, timer default/duration change and timer completion. Keep live state separate from the append-only history.
- Preserve history across reboots and Waybar restarts. Provide workstation-panel history to inspect it.

**Time formatting**
- Use MM:SS below one hour. At longer durations use the approved compact hour format (HHhMM); for values at or above 100 hours show 100h+. Use tabular numerals and keep the timer/stopwatch widths stable.

### 7. Music status and music manager

**Music module on the bar**
- Keep the music module visible even when there is no active track or the player is stopped.
- Show a play triangle while playing and a pause glyph while paused. Show the track title and artist on two lines when metadata is available.
- The title/artist block is left-aligned when either line must be truncated. If both lines fit without an ellipsis, center the two-line text within the available text area from the right edge of the playback glyph to the divider at the right of the music module. Do not let text overlap the Open rmpc action or the divider.
- Left-click toggles play/pause. Right-click opens the custom Music manager popup. Middle-click stops playback and resets the current track position. Mouse-wheel up/down changes music-player volume by 5 percentage points per step.
- When no track is active, retain the module and its playback glyph; do not collapse the space reserved for it.

**Music manager layout**
- The popup is a two-pane manager. The playlist occupies the left pane; the current-track controls occupy the right pane. The right pane must remain stationary when the playlist is scrolled.
- The playlist viewport is approximately four track rows high. It scrolls independently from the right pane. A long queue must not stretch the popup vertically or move the controls out of view.
- Each playlist row shows the track title, artist and duration. Highlight the current track and indicate its playback state. Selecting a row selects that track, moves playback to its beginning and starts it.
- Provide a dedicated jump-to-current-track control in the playlist header. It scrolls only the left playlist pane to the current item; it does not scroll or reposition the right pane.
- Long titles and artist names are truncated with an ellipsis inside the row. They must not overlap the duration or the controls in the right pane.

**Current-track pane**
- Show the complete track title and artist where space permits. Reserve space for the Open rmpc button at the right of the two-line metadata block. Truncate the title/artist rather than allowing them to overlap the button.
- Open rmpc launches the full rmpc terminal client in Kitty. rmpc remains the full library/playlist interface; the compact manager is the quick control and queue interface.
- Provide a seek/progress slider that can be dragged to change the playback position, plus elapsed and total duration labels. The slider position and elapsed label update during playback.
- Place Shuffle and Repeat together at the beginning of the control row, followed by Previous, Play/Pause and Next. Keep these controls in this order.
- Shuffle is a single toggle with on/off states; it does not destructively reorder the stored playlist.
- Repeat cycles through exactly three modes:
  - **Off:** stop after the last track.
  - **All tracks:** return to the beginning of the playlist after the last track.
  - **One track:** repeat the current track.
- Previous follows ordinary player behavior: restart the current track when it is already underway; otherwise move to the previous track.
- Place the music volume control on its own row below the transport controls. Use a speaker glyph instead of a text label, a horizontal slider and the current percentage. Do not show album artwork.
- If the playlist is empty, do not show a “No tracks” message or an empty-state paragraph in the current-track pane. Show only a gray, disabled Play triangle centered in that pane. The playlist pane may be empty; the rest of the manager layout remains stable.
- Keep the popup compact and limit its height to approximately the four visible playlist rows plus the controls. The two panes must not scroll together.

### 8. System tray and overflow drawer

- Use the actual StatusNotifierItem (SNI) icons registered by running applications. Do not hardcode Telegram, AmneziaVPN or any other application as permanently visible or permanently hidden.
- Newly registered icons appear in the visible tray area by default. Users explicitly move icons to the overflow drawer; no icons are hidden by default.
- The overflow arrow is a gray upward-pointing glyph. It is fixed immediately after the separator at the right edge of the music section and before all visible tray icons. It must not move, recenter or change position when icons are added, removed, reordered or dragged.
- Preserve each application's original icon artwork and color. Tray items have one normal icon state only: do not add state badges, grayscale/dim styling, colored tile backgrounds, outlines or per-icon boxes.
- Users can drag an icon:
  - to another position among visible tray icons;
  - to another position among hidden icons in the overflow drawer;
  - from the visible tray into the overflow drawer;
  - from the overflow drawer back into the visible tray.
- Reordering must be deterministic and must preserve the chosen order. Moving an icon must not terminate or restart its application. Save visibility and ordering in mutable per-user state outside the Nix store and restore them between sessions.
- The visible tray has a strict capacity determined by the free horizontal space between the fixed overflow arrow and the next section boundary (the recording section). Never let icons extend underneath or beyond the recording section.
- If the visible area is full, reject a drag from the overflow drawer into the visible area. The icon remains in the drawer; do not silently displace another icon or move the arrow.
- The overflow drawer opens above its arrow and contains only hidden icons. Its width is dynamic and fits the number of icons, with no more than five icons per row. It has no heading and no Manage button.
- If the drawer is empty but tray icons exist, show a short indication that all icons are already visible. If no applications currently provide tray icons, show a distinct empty-tray message. The arrow remains available so the user can distinguish an empty drawer from a missing/empty tray.
- Do not add a second tray applet or a separate tray manager window. The visible/hidden arrangement is controlled through drag-and-drop.

### 9. Screen recording

**Panel indicator and actions**
- Keep the recording indicator visible even while idle. Show elapsed time before the recording glyph; keep its width stable. The recording section is separate from the microphone/camera section.
- Left-click while idle starts region selection. Left-click while recording pauses; left-click while paused resumes. Paused time is excluded from elapsed recording time.
- Right-click while idle opens Recording settings. Right-click while recording or paused finalizes the recording and saves it.
- Use distinct visual states: idle, selecting/preparing, countdown, recording, paused and saving. Recording is red, paused is yellow, and saving may use the established cyan accent. The indicator must not show a fabricated elapsed value while idle.
- Do not show a centered OSD or toast when recording starts, pauses, resumes or saves.

**Region selection**
- Record one physical monitor per recording; never silently combine multiple monitors.
- The selection overlay is confined to the monitor being captured. Dragging the pointer defines a rectangular region; clamp the selection to that monitor.
- While the user is selecting, dim only the area outside the current rectangle. The selected rectangle remains undimmed. Show a high-contrast dashed outline and the selected width × height while the user is actively selecting.
- The dimensions label and outside dimming exist only during selection. They disappear after confirmation.
- Enter with no rectangle selects the entire designated main monitor. Escape cancels selection without creating a recording. A too-small accidental drag must not start a recording.
- After a rectangular area is confirmed, remove all outside dimming and retain a high-contrast dashed outline around the selected area while recording. Draw the outline outside the captured pixels so it is not present in the resulting video. Do not keep the size label visible during recording.
- For full-main-monitor capture, use the Waybar recording indicator and timer; do not add an outline around the entire physical display.

**Recording settings**
- The idle indicator's right-click popup contains:
  - Record microphone audio: independent checkbox.
  - Record system audio: independent checkbox.
  - Recording quality: exactly these initial presets — 720p at 30 FPS, 1080p at 30 FPS, 1080p at 60 FPS, and 1440p at 30 FPS.
  - Start recording after 3 seconds: checkbox. Enabled means a three-second countdown after confirming the region; disabled means recording starts immediately.
  - Save recordings to: editable output directory, defaulting to ~/Videos/Screen Recordings.
- Settings apply to the next recording and remain selected for later recordings and across panel restarts. They must not alter a recording already in progress.
- During the optional countdown, show the remaining seconds in the recording status. The countdown is not part of elapsed capture time.
- Ensure the output directory exists or report a clear error; do not silently save to an unrelated location.

### 10. Microphone and camera

**Microphone**
- Show one microphone glyph. When muted, use the crossed-out microphone glyph; do not append an exclamation mark or dim the icon.
- Support normal/unmuted, muted, active input stream and unknown/unavailable states. An active PipeWire capture link may be shown as an activity indication, but must not be described as proof that an application is recording or that audible input is reaching it.
- Left-click toggles mute of the current default input. It must not switch devices.
- Right-click opens the microphone popup. The popup contains the current input-device selector, an Input gain slider from 0% to 150% in 10-point steps, a mute/unmute glyph control, and an input-level meter.
- The input-device selector and gain slider apply changes immediately. Preserve the gain value per selected device where possible.
- The input-level meter must reflect the actual live signal level from the selected PipeWire input, not a decorative animation or simulated waveform. When muted or unavailable, show zero/no signal rather than fabricated activity.
- Middle-click opens advanced input controls in pavucontrol. The global Ctrl+Alt+M shortcut toggles mute on the current default input only.
- Keep microphone controls independent of the screen recorder's choice to include or exclude microphone audio.

**Camera**
- Show the camera privacy/activity glyph without an exclamation mark. Distinguish available-but-idle, active video stream, device busy, blocked and unavailable states where the system can establish them.
- Left-click toggles safe camera blocking only when the device/backend supports it. If it does not, report the limitation without pretending that the camera was blocked.
- Do not assign a right-click action to the camera module.
- Activity detection must be described conservatively: a V4L2 device being open or a PipeWire video stream being present is evidence, not a guarantee that every possible camera use has been detected. Kamoso remains the separate application for preview, photos and video.

### 11. Network identity and connection manager

**Network indicators on the bar**
- Keep network identity and transfer rate as two adjacent fixed-width modules. Show the current SSID truncated to five display cells, with one ellipsis when needed. Do not show signal-strength percentages next to the Wi-Fi name.
- Represent Wi-Fi strength with a Wi-Fi glyph whose number of filled bars reflects signal level. Use the Ethernet glyph for wired connection and a disconnected glyph when there is no link.
- Distinguish a connected Wi-Fi network with internet from a connected Wi-Fi network without internet. Do not show the latter as fully online.
- The transfer-rate module shows download and upload in decimal MB/s, without unit suffixes in the compact bar. Keep both fields present at all times; use fixed placeholders such as --.-- when no measurement is available. Put units and interface details in the tooltip.
- Keep the Bluetooth indicator close to the network group but with enough spacing that it cannot visually merge with the download/upload indicators.

**Network popup layout**
- Left-click opens the Network popup anchored above the network indicator.
- Use two panes:
  - **Left pane:** a vertically scrollable list of discovered Wi-Fi networks, followed by a separate Ethernet entry. The list scrolls independently.
  - **Right pane:** details and actions for the currently selected network. This pane does not move when the left list scrolls.
- Network rows show the SSID, a signal-strength glyph, a security/lock indication and a selected/connected marker where applicable. Long lists must remain usable through scrolling.
- Include a Wi-Fi on/off switch in the popup header. Turning Wi-Fi off disables Wi-Fi network selection and connection actions, cancels any in-progress Wi-Fi attempt and updates the panel indicator. Ethernet remains independently selectable and usable.
- Selecting a Wi-Fi row updates only the right detail pane. Do not automatically connect merely because a row was selected.
- For a secured network, show its security type, signal information, a password field, a Connect automatically checkbox and a Connect button. Do not display or prefill a test password.
- For an open network, omit the password field but retain Connect automatically and Connect.
- For the currently connected network, show its connection state, whether internet access is available, signal/security details, the Connect automatically checkbox and a Disconnect action.
- For a network that is physically reachable but has no internet, show “Connected · No internet access” or equivalent. Keep the Wi-Fi association state distinct from the internet reachability state.
- While connecting, show a stable-height progress state with a spinner, a short waiting status and Cancel. The right pane must not resize or jump when this message appears.
- If connection fails because of an incorrect password, show a clear authentication error and allow the user to try again. If the access point does not respond before the connection timeout, show a timeout error and allow retry. Do not collapse the right pane or clear the selected network on failure.
- Provide a link/action to open the full Network settings/NetworkManager connection editor for advanced configuration.
- Ethernet selection shows whether the wired interface is connected, whether it has an IP/internet connection, and the interface identity. Provide Connect when disconnected and Disconnect when connected.
- Keep all list and detail states within the same popup; do not open the connection editor merely to select a normal Wi-Fi network.

### 12. Bluetooth indicator and quick panel

- Place one Bluetooth glyph near the network group. Use a single glyph at a time:
  - Bluetooth on with no connected devices: the standard powered-on glyph.
  - At least one connected device: the connected glyph.
  - Bluetooth off or disabled by the system: one shared off glyph and one shared visual state.
  - No Bluetooth controller: the unavailable/off glyph with a tooltip explaining that no controller was found.
- Do not append a device count or device name to the bar. Show connected-device count and names in the tooltip; include a device battery percentage only when BlueZ provides it.
- Left-click opens the compact Bluetooth quick panel, anchored above the Bluetooth glyph. This is not the full Blueman manager.
- The quick panel contains the Bluetooth power switch and a list of previously paired devices only. Do not add an Add device button or a discovery/pairing workflow to this compact panel.
- Each paired device row shows its device type/icon, name, current state and a connection control. Support disconnected/paired, connecting, connected and failed-to-connect states. A connected device can be disconnected; a paired device can be connected.
- During connection, show a spinner and a short “Connecting…” status. On failure, show a concise reason such as “Device is not responding”. Reserve enough row height for the longest status message (up to two lines) so rows and the popup do not change height between states.
- The device list is independently scrollable when it exceeds the available height. The quick panel must remain compact with a short list and scroll when there are many paired devices.
- Provide one separate Open Bluetooth Manager action. It launches Blueman Manager, where discovery, pairing, forgetting and detailed device management take place.
- Do not run a second Blueman tray applet.

### 13. Output audio and brightness

**Output audio**
- The bar shows the icon for the current default output device and its volume percentage. The device glyph remains visible for speakers, headphones, USB, HDMI and Bluetooth audio.
- When muted, keep the device glyph and replace only the percentage with a crossed-out speaker/Mute glyph. The muted state must therefore show two glyphs: device type and mute status. Do not hide the device identity or dim the module.
- Left-click opens the output popup with an output-device selector, volume slider and a mute/unmute glyph control. Selecting a device and moving the slider apply immediately. Do not add a redundant “Playback device” line when the selected device is already visible in the selector.
- Mouse-wheel up/down changes output volume by 5 percentage points, clamped to the supported range. Right-click opens advanced output controls in pavucontrol.
- The mute control is an icon whose shape changes between muted and unmuted, not a text button labelled Mute.

**Brightness**
- Show the current brightness indicator for the display associated with the panel's output, with a brightness glyph and percentage.
- Left-click opens one independently labelled slider for every controllable display. Moving a slider applies brightness to that display directly; no separate Apply button is required.
- Minimum brightness is 1%, never 0%. The interface must not offer a value that would intentionally turn the monitor off.
- Mouse-wheel changes the brightness of the display associated with the panel by 5 percentage points. It must not accidentally change a different monitor.
- Use hardware brightness when available and the approved software-dimming fallback where required below the hardware minimum. If no usable brightness control exists, do not show a misleading percentage.
- Do not show an OSD when brightness changes.

### 14. Keyboard layout, clock and computer battery

**Keyboard layout**
- Show only the current short layout label, EN or RU. Left-click switches between the configured layouts.
- Put a vertical separator on both sides of this module so it reads as its own group. Do not add a popup or alternative layout-format menu.
- Preserve the physical grave-key layout-switching rule and do not reuse that unmodified key for another action.

**Clock and calendar**
- Show the English weekday abbreviation, DD/MM date and 24-hour HH:MM time, for example Mon 28/12 17:05. Do not show seconds and do not provide an alternative clock format.
- Left-click opens a monthly calendar popup anchored above the clock. Use English month and weekday names, Monday as the first day of the week, a seven-column calendar grid, and a visible marker for today.
- Previous/next month controls change only the displayed month. The clock itself remains in the approved single format.
- Give the clock enough fixed width and balanced padding that the full weekday name/abbreviation and date do not touch either separator.

**Computer battery and power profiles**
- The battery is the rightmost module. Show a battery glyph and percentage where known. When the battery is absent or its charge state is unknown, show the battery glyph and --; do not invent a percentage.
- Distinguish discharging, charging, connected to external power but not charging, fully charged, warning-low and critically low states. Use yellow for the warning threshold (30% or lower), red for critical charge (15% or lower), yellow for charging, and the normal/muted palette for ordinary, externally powered or unknown conditions as appropriate. Never use 0% as a fabricated substitute for an unknown reading.
- Left-click opens the power-profile popup anchored above the battery. Offer Performance, Balanced and Power Saver; clearly mark the selected profile. If power-profiles-daemon is unavailable, show an unavailable state without pretending a profile can be changed.
- Do not show a separate Power Profile module in the bar. Do not show an OSD when a profile is selected.

### 15. State model and failure handling

- Each indicator must represent only states that have a meaningful user-facing distinction. Do not invent extra states merely because a backend exposes technical flags.
- In particular:
  - Workspace: one displayed value — the active workspace on this panel's Sway output. An empty workspace is not a separate status.
  - Bluetooth disabled and Bluetooth turned off share one visual state. “No controller” is distinct because it explains why Bluetooth cannot be enabled.
  - Battery absent and battery level unknown share one visual state and display --.
  - A connected Wi-Fi link without internet is distinct from a disconnected Wi-Fi link.
  - Tray icons retain one original application icon; do not invent individual tray-item status overlays.
- Device errors must not be silently rendered as healthy states. Use a muted/unavailable indication, a tooltip or a visible retry/error state appropriate to the module. Do not fabricate battery, signal, volume, network-rate, microphone-level or device-presence data.
- Popups with variable-length errors or device names must retain stable layout. Scroll long lists inside their own pane and keep adjacent panes fixed.
- The HTML preview's module-state selector is a review/testing aid only. It may be used to inspect each documented state, but it is not a runtime Waybar module and must not be installed as part of the desktop.

### 16. Application ownership and boundaries

- KDE Connect, Lazydocker, Blueman Manager, pavucontrol, the NetworkManager connection editor, the calendar application and rmpc remain their own applications. Waybar provides compact indicators and entry points; do not recreate their full application functionality as custom Waybar popups.
- The KDE Connect phone indicator opens KDE Connect. The KDE Connect tray item, when provided by the application, may also open its application entry point.
- The Docker indicator opens Lazydocker. The Bluetooth quick panel opens Blueman Manager only through its explicit Open Bluetooth Manager action.
- The music popup is the one approved custom queue/control interface. It complements rmpc and does not replace the MPD library or playlist management.
- The microphone popup is the approved quick control for the default PipeWire input; Audacity remains the dedicated audio recording/editing application. Kamoso remains the dedicated camera preview/photo/video application.
- Keep all mutable state (timer preset/history, tray placement, device preferences and recording preferences) outside the Nix store. Do not put credentials, Wi-Fi passwords, Bluetooth pairing identities or device secrets in the repository.
- Use Wayland-native integrations for workspace status, SNI tray hosting, monitor selection, region selection and recording. Keep the one-monitor-per-recording rule and handle hardware absence gracefully.
- The old Polybar scripts and X11-specific commands are reference material only, not the target implementation.

Validation of the actual modules, helper programs, popup anchoring, persistence, audio level measurement, device behavior, monitor hotplug, one-line panel fit and screen-recording overlays remains a separate implementation/runtime acceptance task. This requirements section records the approved behavior; it does not claim that the active NixOS source already satisfies it.

## Terminal and files
- Kitty is the primary terminal under Sway and uses its native Wayland backend. Its built-in Drag and Drop protocol is required for bidirectional file dragging between Yazi and graphical applications. Keep the pinned Nixpkgs 26.11 package versions compatible with Yazi's protocol requirements; the current lock provides Kitty 0.51.1 and Yazi 26.9.1 (minimums: Kitty 0.47.1, Yazi 26.8.15). No tmux or Zellij.
- Workstation uses Yazi as its sole file manager; do not add Thunar, Dolphin, Double Commander or another graphical file manager to that profile. Bootstrap v2 is an explicitly scoped recovery-profile exception and uses Thunar as its lightweight GUI file manager instead of Yazi. Do not add a second file manager within either profile. Do not add Xarchiver or ripdrag to Workstation: use Yazi's own archive handling and Kitty's native DnD unless a specific tested incompatibility proves otherwise.
- Use Yazi's native three-column layout (parent/current/preview), native tabs, keyboard and mouse navigation. Show hidden files, full filenames/extensions and symlink targets. Sort naturally, case-insensitively, ascending, with directories first. Display file sizes in the listing; calculate directory sizes only on demand through `what-size.yazi`.
- Use the stock Yazi keymap for file operations and navigation. Copy/cut/paste, selection, rename, create, trash and permanent delete remain native Yazi actions; the normal delete action moves items to the FreeDesktop trash, while permanent deletion remains a separate confirmation-protected action. Do not add custom file-operation shortcuts now; the user explicitly deferred that customization until practical use. Reserve Kitty's configured terminal shortcuts and do not add foreground-process detection or keymap workarounds pre-emptively.
- Keep the standard Yazi preview-panel dimensions, text wrapping, image bounds and temporary cache behavior. Do not impose arbitrary file-size limits or recursively scan directories for previews. Keep the preview as the third column; use `toggle-pane.yazi` to hide or maximize panes.
- Use the installed FiraCode Nerd Font Mono and Yazi's standard file-type icons. Do not add a separate icon font or third-party flavor. Apply the centralized Atom One Dark palette through Yazi's native theme configuration, matching the existing Stylix colors.
- Use Yazi's standard clipboard integration with `wl-clipboard` on Wayland. Kitty's native Drag and Drop protocol provides bidirectional file transfer between Yazi and graphical applications; use two independent Yazi instances in separate tiled Kitty windows for side-by-side file work. Test both directions with native Wayland and XWayland applications.
- Add persistent searchable/editable bookmarks using `yamb.yazi`; keep its data in the shared user configuration so all Yazi instances see the same bookmarks. Add `what-size.yazi` for on-demand directory/selection size calculation.
- Use the following small plugin set: `yamb.yazi` (bookmarks), `what-size.yazi` (on-demand sizes), `ouch.yazi` (archive preview/compression), `exifaudio.yazi` (audio metadata/embedded art), `git.yazi` (read-only Git status), and `toggle-pane.yazi` (hide/maximize panes). Install and pin plugin revisions declaratively through Home Manager; do not auto-upgrade plugins independently of the locked Yazi version.
- Show Git changes inline using `git.yazi`, including modified, added, untracked and deleted files and ignored status where the plugin exposes it. This is informational only; Git staging, commits and branch operations remain in the terminal.
- Preview ordinary images through Kitty's native graphics protocol; use Yazi's built-in code/Markdown and JSON previews, FFmpeg for video thumbnails, Poppler for PDF pages, `resvg` for SVG, ImageMagick for HEIC/JPEG XL, and `exifaudio.yazi` with `exiftool` for audio metadata/artwork. Use `ouch.yazi` and the `ouch` CLI for archive listing/preview and compression; use Yazi's native 7-Zip integration for extraction. The `file` utility is mandatory for MIME detection; `jq` enables JSON preview; retain `fd` and ripgrep for search.
- Keep the optional image-grid/gallery mode using `gridview.yazi` and Swayimg separate from ordinary preview. Enable it only if its plugin revision is compatible with the locked Yazi version; it is not required for normal file browsing. Do not add Überzug++, Chafa, `mediainfo`, Glow or other overlapping preview tools.
- File associations: text/source code → VS Code; PDF → Okular; DOCX/XLSX/PPTX → existing `document-viewer` (LibreOffice conversion, then Okular); images → nsxiv; audio/video → mpv; HTML → Chrome; archives → stay inside Yazi. Use `prepend_rules` for these overrides and retain standard `xdg-open` fallback for other types. Keep the built-in Open With menu (`Ctrl+O`) for one-off alternatives.
- Set the XDG directory handler to launch Yazi in a new Kitty window; `Super+E` remains the direct Yazi launcher and the shell wrapper `y` returns to the last visited directory. Keep Chrome as the default HTTP(S) browser.
- Required Yazi support tools: `file`, `wl-clipboard`, FFmpeg, 7-Zip (non-standalone build compatible with Yazi; use the RAR-capable variant when available), `jq`, Poppler, `fd`, ripgrep, `resvg`, ImageMagick 7.1.1 or newer, `exiftool` and `ouch`. Reuse already selected shell tools such as `fzf` and `zoxide`; do not add redundant packages.
- Do not add directory-history/session-restoration plugins, smart-paste, dual-pane plugins/forks, or a separate file manager. No extra file-operation keymaps until the user has practical Yazi experience.
- Keep the Kitty configuration minimal: use Stylix for Atom One Dark; FiraCode Nerd Font Mono; disable programming ligatures; opaque background; beam cursor with blinking disabled; hide scrollbar; 100000 lines of scrollback; approximately 4 px internal padding (verify point-to-pixel scaling on the physical displays). Use the splits layout by default and keep tall, grid and stack available.
- Preserve Kitty defaults wherever they already meet requirements: Ctrl+Tab / Ctrl+Shift+Tab tab navigation; Ctrl+Shift+R pane resizing; Ctrl+Shift+W closing a pane; Ctrl+Shift+L switching layouts; tab bar hidden with one tab; internal pane title bars hidden; opaque background; mouse selection updating Linux PRIMARY but not the ordinary CLIPBOARD; middle-click pasting PRIMARY. Do not add duplicate mappings for these defaults.
- Only override shortcuts needed to match the established workflow: Ctrl+N new tab in the current working directory; Ctrl+W close tab; Ctrl+C copy selection or send SIGINT; Ctrl+V paste system clipboard; Ctrl+F search scrollback; Ctrl+= / Ctrl+- change font size by one point; Ctrl+0 reset font size. For panes, Ctrl+Alt+V creates a side-by-side split, Ctrl+Alt+H creates a top/bottom split, and Ctrl+Alt+arrows focus the adjacent pane. Keep Kitty's built-in Ctrl+Shift+Enter (new pane), Ctrl+Shift+R, Ctrl+Shift+W and Ctrl+Shift+L.
- Mouse selection must not copy into the ordinary system CLIPBOARD. Kitty's default `copy_on_select no` already provides this; do not add a redundant setting. Preserve normal Linux PRIMARY selection and default right-click behavior. Ctrl+C/Ctrl+V operate on the ordinary clipboard as specified above.
- Keep Kitty's default `confirm_os_window_close -1`: ask before closing a tab/window when a command is running, but do not ask when the shell is idle at its prompt. Do not disable or replace this protection.
- Use Kitty's built-in Shell Integration for Zsh. It is enabled by default; retain it and disable only cursor-shape changes (`shell_integration enabled no-cursor`) to preserve the chosen nonblinking beam cursor. Do not manually source Kitty integration from `.zshrc` or disable automatic injection. Keep the standard prompt navigation, last-command-output pager, click-to-position, current-directory/command title reporting and prompt redraw support. Their built-in shortcuts are Ctrl+Shift+Z, Ctrl+Shift+X and Ctrl+Shift+G; do not remap them. Leave command-finish notifications disabled (Kitty default).
- Preserve the two-line Oh My Posh prompt, wrapped-path behavior and five prompt variants. Do not add a separate Kitty shell plugin, title-management script or notification script unless a real compatibility problem appears during testing.
- Yazi's final keymap and any clashes with Kitty's Ctrl+C/V/N/W/F bindings will be handled together when Yazi is configured. Do not prebuild foreground-process detection, per-window state or remote-control scripts before testing the actual keymap.
- Adapt the existing WSL Zsh configuration to native Linux; no Windows/WSL interoperability. Keep autosuggestions, syntax highlighting, 100000-command shared history, prefix-aware arrow history search, fzf/completion, zoxide/eza/bat/delta and useful Git aliases. Port opn/reveal/cf/cc/pf/backup/backup_size with native behavior after inspecting their source; `reveal` targets Yazi in Workstation and Thunar in Bootstrap. Preserve the Git SSH identity manager requirements. No secrets or private keys in Git.

## Editors and development
- VS Code is the only installed graphical code editor. Do not install IntelliJ IDEA, Fresh, Neovim or another IDE/editor. Use VS Code for all languages, including Java, with the appropriate language extensions and language servers. Atom One Dark via Stylix, mouse-driven/nonmodal workflow, autosave, no minimap, completion on request, diagnostics and project tree. Codex CLI is mandatory and runs in a separate adjacent Kitty/Sway window, not as a second editor.
- Language toolchains: Python interpreter + `uv`; JDK 25 LTS (including `javac`) + JDTLS + Maven/Gradle; GCC/G++ for C/C++ + GDB, Clang/clangd, CMake, Ninja and Make; GoogleTest is available for C++ projects and should be brought into project builds through devShell/dependencies where practical. Python is an interpreted language, so provide the interpreter and project environment manager rather than a separate compiler.
- Keep Node.js LTS + npm as a small supporting runtime for JavaScript tooling, VS Code extensions and project-local TypeScript; do not install global TypeScript unnecessarily. Docker Engine in rootless mode + Docker Compose + Lazydocker. Git, OpenSSH client, Delta, Posting, nixfmt/nixd and Codex CLI.
- Exclude Go/gopls/Delve, Valgrind, Ruff, Pyright, DBeaver, Harlequin, GitHub CLI, Lazygit, HTTPie and curl as explicit packages.

## Internet and media
- KDE Connect for phone clipboard sync and device integration; pair manually.
- Wayland-compatible region recording (replace X11-only slop capture), Win+Shift+X toggle, Waybar recording timer.
- Region recording supports one physical monitor per recording, never a combined multi-monitor capture. Pressing Enter at the selection screen without drawing a rectangle records the entire designated main monitor. Rectangle selection can be started on either the main or a secondary monitor; the selected rectangle must remain entirely within that one monitor. Do not silently switch to recording both monitors.
- During selection, dim the screen outside the selected rectangle and leave the interior undimmed. Enter confirms the chosen area; Escape (or an explicit Skip/Cancel action) cancels without creating a recording. If no rectangle has been drawn, Enter selects the whole main monitor.
- After confirming a rectangular region, display a persistent high-contrast dashed outline around the selected area while recording. The outline must be drawn outside the captured rectangle and must not appear in the resulting video. Show the selected dimensions only while the user is actively selecting the rectangle; remove the dimensions label immediately after confirmation. Whole-main-monitor recording uses the Waybar REC indicator and timer instead of an outline around the display edge.
- Validate the selector and recorder on both the main and secondary monitors: full-screen capture of the main monitor, rectangular capture on the main monitor, and rectangular capture on the secondary monitor. Confirm the recording contains only the intended single monitor/region, with correct coordinates and no overlay/dimming artifacts.
- Google Chrome is the primary browser; Firefox is the secondary browser in the full Workstation profile only. Bootstrap remains Chrome-only.
- Install the Bitwarden browser extension manually in both browsers; do not install Bitwarden Desktop.
- Both browsers use Atom One Dark, restore the previous session, ask where to save every download and do not offer to save passwords in their built-in password managers. Chrome remains the default HTTP/HTTPS handler.
- Firefox additionally uses compact UI density (1), the migrated navigation/tab toolbar layout, a permanently visible downloads button, standard content blocking and a new-tab page without Top Sites/widgets. Do not change the bookmarks toolbar.
- Keep browsing history in Firefox so automatic session restoration can reopen the previous tabs. The legacy and current Firefox shutdown-cleanup preferences are both explicitly set not to clear history.
- Chrome's native `RestoreOnStartup=1` action disables exit-time browsing-data cleanup in Chromium. Preserve the previous session rather than configuring a cleanup policy that would be ignored; Chrome history is therefore not automatically deleted on exit.
- Use the central Atom One Dark palette for the Chrome browser frame and Stylix-generated Firefox Color theme. Chrome's theme, download prompt, session restore and password-manager settings are enforced through managed policies, so Chrome indicates that its settings are managed by the system.
- No Discord, Happ, terminal Telegram, browser keyboard extension or Translate Shell for now.
- Crow Translate is a Qt 6 application. Use the native NixOS package and Stylix Qt integration (`qtct`/`qt6ct` palette) to match Atom One Dark. Do not assume an in-app theme editor exists; verify the main window, settings and tray menu. Prefer the native package over AppImage/Flatpak variants unless they demonstrably inherit the host Qt palette.
- MPD + rmpc, mpv, Parabolic + yt-dlp, FFmpeg, Flameshot + maim, OBS Studio, Shotcut, GIMP, nsxiv. Do not install HandBrake. Keep FFmpeg for screen recording, video previews and multimedia support. No dedicated YouTube client, DaVinci Resolve, LosslessCut, Syncplay.
- Test actual mpv terminal graphics support and performance; GUI playback remains available.

## Documents and storage
- Obsidian, Okular, LibreOffice, Qalculate (CLI too), yad calendar. No Glow, TeX Live, Pandoc, Zathura. LibreOffice and Qalculate remain at application defaults; no settings migration or extra configuration is required.
- Document viewer script: PDF directly in Okular; DOCX/PPTX/XLSX convert headlessly in LibreOffice and open in Okular tabs. Cache under XDG cache/document-viewer, key by content hash (also include format/converter version where needed), 256 MB target, 30-day unused expiration, LRU, manual clear, concurrent conversion protection and atomic output; avoid deleting open PDF, handle oversized files and failure gracefully. Originals unchanged. Verify true inversion and tab behavior. `Shift+I` toggles Okular's inverted color mode and must remain application-local, not a global Sway binding. Conversion fidelity may differ from Office.
- Google Drive is approved through `rclone mount` + FUSE at the target path `~/Data/Local/Google Drive`, exposed as an ordinary filesystem directory to Yazi and other applications. Use a user systemd service and VFS cache. OAuth configuration, tokens and cache remain mutable user data outside Git and the Nix Store. This is an on-demand remote filesystem, not a full offline mirror. Per-file sync indicators for Google Drive and Syncthing in Yazi are deferred future enhancements. Keep Yazi as the only file manager/archive UI. Do not add FreeFileSync, Restic or Borg. Git tracks declarative configuration, not mutable app data or personal files.

### Data directory and Syncthing

- The root user-data directory is `~/Data`, with this approved structure:
  ```
  ~/Data/
  ├── Backup/
  ├── Documents/
  ├── Inbox/
  │   └── Shared/
  ├── Local/
  │   └── Google Drive/
  ├── Media/
  ├── Notes/
  ├── Private/
  └── Projects/
  ```
- Syncthing has exactly two planned shares on the workstation: folder ID `data` at `~/Data`, and folder ID `notes` at `~/Data/Notes`. Folder IDs are lowercase and must match on both peers.
- `Inbox/Shared` is an ordinary subdirectory, not a third Syncthing share. Use KDE Connect for quick device-to-device file exchange.
- The Android phone is the only planned remote peer. Pair it manually; keep its device ID and other mutable Syncthing identity out of Git.
- Approved sync directions: on the workstation, `data` is `sendonly` and the phone's matching `data` share is `receiveonly`; `notes` is `sendreceive` on both peers. Keep the same folder IDs on both devices.
- The `notes` share is physically nested inside `data`. This layout is retained as an explicit trade-off: Syncthing permits nested shares but documents them as unsupported and not recommended. The user will maintain `.stignore`; do not generate or manage it. The parent `data` share must exclude the nested Notes directory and the Google Drive mount path to avoid syncing those contents twice.
- `~/Data/Notes` is the approved Linux Obsidian vault destination and is the same path as the Syncthing `notes` share. Do not initialize an empty vault there before the real notes have been safely transferred.
- VeraCrypt and qBittorrent are package-only applications. No application-specific settings migration or additional configuration is required; leave their Linux defaults unchanged.


Window close shortcut: Alt+F4 closes the focused window. Alt+Q has no custom system action; the old Windhawk Alt+Q/Alt+W remappings are excluded.

## Editor correction
VS Code is the only installed editor for every language, including Java. IntelliJ IDEA and Fresh are not part of the target. Yazi opens text in VS Code; Codex CLI runs in an adjacent Kitty/Sway window. Preserve approved timer/stopwatch wheel controls instead of Windhawk Shift-click.

## Zsh prompt themes

Keep original two-line wrapped prompt, no Git segment. Five Atom One Dark variants original/violet/cyan/amber/green, synchronized prompt and syntax highlighting; theme next/prev/random/reset/name. Preserve original quoted-string yellow on reset. Persist selection per user. Exclude mktext; implement reveal against Yazi, not a separate GUI file manager. Clipboard file helpers and backup paths remain pending. Runtime theme switching requires validation in Zsh/Oh My Posh.
