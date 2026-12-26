# Approved requirements

This document records design decisions, not implementation status.

## System
- NixOS 26.11 stable, x86_64-linux, hostname nixos, user ilumjin, en_US.UTF-8, Europe/Moscow, US/RU keyboard.
- NetworkManager, PipeWire + WirePlumber, Bluetooth, firewall, allowUnfree; Zsh; Nix flakes + Home Manager NixOS module. No automatic system updates. Weekly GC deleting generations older than 30 days; automatic store optimisation.
- Primary target is a physical workstation with support for one or two monitors. The previous VM host remains useful as a reference or optional smoke-test target, but it is no longer the primary deployment target. Keep hardware and boot settings generated on the actual target; do not invent device identifiers. No SSH server by default.

## Desktop
- Wayland with Sway as the initial compositor/window manager. Hyprland is a possible future migration only if Sway proves insufficient; it is not part of the initial system. The target is a physical workstation, not a single-monitor VM.
- Ly remains the display manager. Waybar replaces Polybar. Vicinae provides application launch/search, file search, calculator/history and clipboard history. Keep Dunst and an LXQt PolicyKit authentication agent, subject to Wayland runtime verification.
- Use Wayland-native clipboard and capture tools. Replace X11-only utilities such as xclip, maim, slop, xsetroot, i3lock and xss-lock with compatible alternatives; preserve the approved screenshot, annotation, recording and clipboard workflows. Use swaylock/swayidle for screen locking and a Wayland-compatible background mechanism where needed. Do not add a separate compositor: Sway provides compositing.
- Nine workspaces remain in this order: 1, 2, 3, F1, F2, F3, 4, 5, 6. Application assignment can be added later; exact application-to-workspace assignments remain deferred.
- Default new application windows to tiling. Provide a dedicated Vicinae command for per-application window behavior with three actions: Always tile, Always float, Reset to default. Persist the user's rules in mutable state outside the Nix store and apply changes to the active window immediately as well as future windows. Match applications using stable Wayland app IDs, with XWayland class matching where necessary. Keep Alt+T as a temporary toggle for the active window. Dialogs, utility windows and PiP float by default.
- Support one- and two-monitor use, including frequent monitor connect/disconnect and displays with different physical sizes, resolutions and pixel densities. Configure position, resolution and scale per output, identifying displays by stable output identity where possible. Exact scale factors must be chosen after collecting the real monitor models/EDIDs; do not guess them. Test fractional scaling and XWayland applications for blur or inconsistent sizing before deciding whether an exception or alternative compositor is needed.
- Inner gaps 1 px, outer gaps 0 or 1 px as appropriate, border 1 px, active #888888, inactive #353535, hide normal titlebars; no animations, rounded corners or transparency. Focus follows explicit click/keyboard input, not mouse hover. Preserve the compact, keyboard-first visual style.
- Centralize the Atom One Dark palette through Stylix using a custom Base16-compatible scheme derived from the existing palette. Apply it to Sway, Waybar, Kitty, VS Code, GTK and Qt where supported; for unsupported applications, consume the same palette explicitly rather than inventing a different theme. Keep the shared background #282C34 and panel #21252B.
- Remove the standalone Adwaita-dark GTK override. GTK and Qt should obtain their theme from Stylix where supported; document any libadwaita or other application-specific limitations instead of silently accepting a different palette.
- Keep FiraCode Nerd Font Mono, Noto Sans, Noto Color Emoji and Papirus Dark. Replace Bibata Modern Classic with a custom Simp1e cursor theme generated reproducibly from the Simp1e project's cursor generator and styled with the Atom One Dark palette. Initial design colors: pointer fill #ABB2BF, outline #282C34, with One Dark accents #61AFEF, #98C379, #E5C07B, #E06C75 and #56B6C2 for appropriate cursor roles. Package the generated theme reproducibly and select it through Stylix.
- US/RU by grave, right Alt remapped to left Ctrl, Caps Lock unchanged, mouse acceleration off provisionally. Verify layout-independent shortcuts, both keyboard layouts, monitor hotplug and scale persistence on the physical machine.

## Global keys
- Alt + 1/2/3/F1/F2/F3/4/5/6 selects the matching workspace, except Alt+F3 is unbound. Add Shift to move the focused window, including Alt+Shift+F3. No replacement is assigned for Alt+F3.
- Alt+arrows focus, Alt+Shift+arrows move; Alt+S next active workspace; Alt+F4 close; Alt+U/P shrink/grow (initial step 5 percentage points, direction and floating-window behavior need testing); Alt+T temporary floating toggle; Alt+Tab focus between floating/tiling; Alt+H/V split; Alt+W tabbed. No Alt+A or Alt+R resize mode. No stacking shortcut. Super+grave fullscreen (resolve layout conflicts).
- Ctrl+Alt+T Kitty, Super+Space Vicinae, Super+V clipboard history, Super+L lock, Super+Shift+S select screenshot region to clipboard, Super+Alt+C copy path where applicable, Super+E Yazi. Revalidate all bindings for Sway and both keyboard layouts.
- Preserve the approved ShareX-equivalent workflows: region annotation, full-screen and active-window screenshots, and screen recording. Use Wayland-compatible capture tools and review key conflicts; do not globally intercept ordinary typing.

## Waybar
- Replace the X11 Polybar implementation with Waybar. Preserve the approved 25 px bottom, single-line layout and functional behavior where Waybar and helper scripts allow it.
- Retain the approved module order, interactions, timer/stopwatch behavior, resource indicators, audio and microphone controls, brightness controls per monitor, network information, camera/recording status, music controls, tray priorities and popup styling described in the approved panel refinements below.
- Use Wayland-native workspace, tray, screenshot and monitor integrations. Hide unavailable hardware modules and empty groups; do not fake sensor, camera, phone-transfer or device status. Preserve fixed widths and compact labels where practical.
- Validate module availability, popup positioning, tray behavior, per-monitor brightness, one-line fit, hotplug and real hardware on the physical target. The old Polybar scripts and X11-specific commands are a prototype, not the target implementation.

## Terminal and files
- Kitty replaces the earlier WezTerm selection and is the primary terminal under Sway, using its native Wayland backend. The deciding requirement is native, bidirectional drag-and-drop with Yazi through the Kitty Drag and Drop protocol. Keep Kitty's tabs, split panes, searchable scrollback and configurable keyboard workflow; no tmux or Zellij.
- The current pinned Nixpkgs 26.11 revision provides Kitty 0.51.1 and Yazi 26.9.1. Yazi's built-in drag-and-drop requires Kitty >= 0.47.1 and Yazi >= 26.8.15. Preserve these minimums when updating the lock; verify actual package versions and protocol operation after updates.
- Kitty uses its own configuration format rather than WezTerm's Lua. Recreate approved terminal behavior using Kitty configuration and Kittens only where needed; do not carry over WezTerm-specific Lua. Preserve Atom One Dark via Stylix, FiraCode Nerd Font Mono, ligatures OFF, opaque background, no visible titlebar or scrollbar, hide the tab bar with one tab, 4 px internal padding, a nonblinking vertical beam cursor and 100000 lines of scrollback. Hiding the scrollbar must not disable access to scrollback.
- Kitty keybindings: Ctrl+N new tab, Ctrl+W close tab, Ctrl+Tab / Ctrl+Shift+Tab cycle tabs, Ctrl+C copy selected text or interrupt when there is no selection, Ctrl+V paste, Ctrl+F search, Ctrl+=/-/0 adjust font size. These bindings intentionally take precedence over ZLE's default Ctrl+N (next history entry), Ctrl+W (delete word backward) and Ctrl+F (move cursor forward); no remapping is required. Preserve explicit pass-through behavior for foreground TUIs such as Yazi where needed.
- Yazi is the only file manager. Do not install Thunar, Dolphin or Double Commander as alternate file managers; Dolphin's embedded KonsolePart terminal is not part of the target. Keep the agreed Yazi workflow: hidden files, extensions and sizes; icons and previews for images/PDF/video thumbnails/code; Git and zoxide; VS Code for text; mpv for media; trash by default; keyboard file operations and system clipboard integration. Super+E opens Yazi.
- Use Yazi's native bidirectional drag-and-drop with Kitty: drag selected files from Yazi to graphical applications and drop files from graphical applications into Yazi. This replaces the proposed ripdrag workaround; do not add ripdrag unless native DnD proves insufficient for a specific app. Test native Wayland applications and XWayland applications separately, since cross-boundary behavior may differ. Distinguish Yazi's internal file operations from the system clipboard.
- Adapt the existing WSL Zsh configuration and Oh My Posh theme to native Linux rather than preserving Windows/WSL interoperability. Keep autosuggestions, syntax highlighting, shared history of 100000 commands, prefix-aware arrow history search, fzf and completion. Preserve fzf/zoxide/eza/bat/delta and useful Git aliases; do not import Windows PATH/interoperability, drive mounting, PowerShell or WSL-only helpers.
- Keep the two-line Oh My Posh prompt and five persistent theme variants: original, violet, cyan, amber and green. Prompt and Zsh syntax-highlighting colors should switch together and derive from the central Atom One Dark palette. Preserve the original quoted-string yellow when resetting to the original variant.
- Port opn/reveal/cf/cc/pf/backup/backup_size with native Linux/Wayland behavior after inspecting their original implementations. The reveal helper must target Yazi rather than a separate GUI file manager. No secret material or private keys in Git.
- Extend the existing 'git key' command into a dynamic SSH identity manager. Proposed interface: 'git key add <id> <private-key-path> --name <git-name> --email <git-email>', 'git key list', 'git key use <id>', 'git key status', 'git key remove <id>'. Each ID maps to a private-key path and Git author identity. Registration must not copy private-key contents; keys remain in the user's private SSH directory, and the profile registry is mutable user configuration outside the repository/Nix store. Switching a profile updates the active Git SSH command and Git author identity. Never log or commit private key contents.

## Editors and development
- VS Code is the sole general-purpose code editor; IntelliJ IDEA is retained for Java. No Fresh or Neovim. Atom One Dark via Stylix, mouse, nonmodal, autosave, no minimap, completion on request, diagnostics and project tree. Codex CLI in an adjacent Sway window.
- GCC, GDB, Clang, clangd, CMake, Ninja, Make, GoogleTest; JDK 25 LTS, Maven, Gradle, JDTLS; Python + uv; Node.js LTS + npm (project-local TypeScript); Docker Engine/Compose/Lazydocker; Git/OpenSSH client/Delta; Posting; nixfmt/nixd; Codex CLI.
- Exclude Go/gopls/Delve, Valgrind, Ruff, Pyright, DBeaver, Harlequin, GitHub CLI, Lazygit, HTTPie, curl as explicit packages.

## Internet and media
- KDE Connect for phone clipboard sync and device integration; pair manually.
- Wayland-compatible region recording (replace X11-only slop capture), Win+Shift+X toggle, Waybar recording timer.
- Chrome primary, Firefox secondary, Telegram Desktop, AmneziaVPN, Bitwarden browser extensions only (manual installation in Chrome and Firefox), Crow Translate; no Discord, Happ, terminal Telegram, browser keyboard extension or Translate Shell for now.
- MPD + rmpc, mpv, Parabolic + yt-dlp, HandBrake + FFmpeg, Flameshot + maim, OBS Studio, Shotcut, GIMP, nsxiv. No dedicated YouTube client, DaVinci Resolve, LosslessCut, Syncplay.
- Test actual mpv terminal graphics support and performance; GUI playback remains available.

## Documents and storage
- Obsidian, Okular, LibreOffice, Qalculate (CLI too), yad calendar. No Glow, TeX Live, Pandoc, Zathura.
- Document viewer script: PDF directly in Okular; DOCX/PPTX/XLSX convert headlessly in LibreOffice and open in Okular tabs. Cache under XDG cache/document-viewer, key by content hash (also include format/converter version where needed), 256 MB target, 30-day unused expiration, LRU, manual clear, concurrent conversion protection and atomic output; avoid deleting open PDF, handle oversized files and failure gracefully. Originals unchanged. Verify true inversion and tab behavior. Conversion fidelity may differ from Office.
- Syncthing, VeraCrypt, 7-Zip, qBittorrent. No Google Drive/rclone, FreeFileSync, Restic or Borg. Git tracks declarative configuration, not mutable app data or personal files.


## Approved Waybar refinements (migrated from the former Polybar design; supersede earlier conflicting panel requirements)

Left edge to center: workspace | Syncthing and KDE Connect (phone battery, charging, connection, actual incoming clipboard event for 3s, incoming/outgoing transfer progress if available) | CPU RAM GPU Docker | timer stopwatch | music | tray. Right center to edge: recording microphone camera | network (Wi-Fi signal/connectivity, SSID, download/upload) | output device/volume, brightness, keyboard layout | weekday DD/MM HH:MM | computer battery. Single muted vertical separator between visible groups, none at edges or center. Hide empty groups and their separators. Fixed visual widths where possible, Unicode-aware truncation with single ellipsis and right padding for names: SSID 5 cells, music title 12 cells; numeric fields left padded, network rates decimal MB/s without units. Tray last on left, priority icons (Telegram, AmneziaVPN) always visible, other genuine app icons behind separate disclosure arrow. No separate Bluetooth indicator.

Workspace and CPU/RAM/GPU/speed have no click action. Syncthing opens UI, KDE Connect opens app, Docker opens Lazydocker. Timer and stopwatch preserve existing controls. Layout click switches. Date/time opens calendar. Battery opens available power profiles. Network opens connection manager. Volume left opens slider and default output selection (HDMI, Bluetooth headphones, built-in speakers etc.), right advanced sound settings, wheel +/-5%; device icon tracks default sink, muted state hides percentage. Microphone left toggles mute, right selects input device, with level/ gain if available. Camera left toggles safe device blocking if supported, right shows visible users; do not claim complete detection. Recording idle icon visible, left selects region/start then pause/resume, right finalizes and saves, elapsed excludes pauses; paused yellow, recording red. Brightness left opens independent monitor sliders, wheel adjusts panel monitor, hardware brightness first then software dimming below hardware minimum; no automatic contrast adjustment. No unsafe privilege escalation.

Music left opens compact graphical MPD interface with Now Playing, Library and Playlists tabs: metadata/artwork, seek, queue, previous/next, play/pause, shuffle/repeat, player volume, search/filter/sort, create/rename/delete/play playlists, add/remove/reorder tracks, M3U import/export, library refresh. Right opens rmpc fallback; wheel adjusts player volume. Hide music group when no active player as applicable, without making access impossible (provide launcher). All popups use Atom One Dark, square corners, no animations. Actual device support, tray split, KDE Connect event interfaces and recording pause semantics require implementation and runtime verification. This section records approved design, not completed implementation.

### Music scope correction
User approved compact popup only: full title and artist, previous/next, play/pause, stop, repeat mode and playback order toggle (assumed shuffle, not destructive sorting). Keep rmpc for library and playlists. No custom library/playlist GUI. Initial grouping uses static separators pending dynamic empty-group handling; fixed widths are incremental, not yet complete.

Window close shortcut: Alt+F4 replaces Alt+Q; Alt+Q is unbound by the compositor.

## Editor correction
VS Code is the sole general-purpose code editor; Fresh removed. IntelliJ IDEA remains for Java. Yazi opens text in VS Code; Codex CLI remains adjacent. Preserve approved timer/stopwatch wheel controls instead of Windhawk Shift-click.

## Zsh prompt themes

Keep original two-line wrapped prompt, no Git segment. Five Atom One Dark variants original/violet/cyan/amber/green, synchronized prompt and syntax highlighting; theme next/prev/random/reset/name. Preserve original quoted-string yellow on reset. Persist selection per user. Exclude mktext; implement reveal against Yazi, not a separate GUI file manager. Clipboard file helpers and backup paths remain pending. Runtime theme switching requires validation in Zsh/Oh My Posh.

## Resource indicators

CPU 󰻠, RAM 󰍛, GPU 󰢮; neutral below 70% (RAM 75%), yellow until 89%, red from 90%. Fixed five-cell labels. Docker 󰡨 only: dim unavailable, neutral running daemon without running containers, green running containers; click Lazydocker. No count. Actual font and runtime validation pending.

## Waybar finalization pass

Five-cell timer/stopwatch/recording display MM:SS until 99:59, then HHhMM, overflow 100h+. Recording time precedes icon; separator after recording. Music stays visible with centered no-track icon; click toggles playback. Fixed sync/phone/network fields and neutral healthy colors. Phone shows first available battery, low <=15%; live KDE Connect transfers not yet detected. Native tray still toggles all icons; priority tray, hardware/software brightness unification, actual popup anchoring and runtime layout verification remain open.
