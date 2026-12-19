# Approved requirements

This document records design decisions, not implementation status.

## System
- NixOS 26.11 stable, x86_64-linux, hostname nixos, user ilumjin, en_US.UTF-8, Europe/Moscow, US/RU keyboard.
- NetworkManager, PipeWire + WirePlumber, Bluetooth, firewall, allowUnfree; Zsh; Nix flakes + Home Manager NixOS module. No automatic system updates. Weekly GC deleting generations older than 30 days; automatic store optimisation.
- Initial target is VM, one monitor. Keep hardware and boot settings generated on target. No SSH server by default.

## Desktop
- i3/Xorg, Ly, Polybar, Vicinae (launcher, files, calculator/history, clipboard), xclip, Dunst, LXQt PolicyKit, i3lock + xss-lock, no compositor, xsetroot for solid background.
- Nine workspaces in order: 1, 2, 3, F1, F2, F3, 4, 5, 6. Auto-assign apps eventually; exact app assignments deferred.
- Inner and screen-edge gaps 1 px, border 1 px, active #888888, inactive #353535, hide normal titlebars; no animations, rounding or transparency. Click/keyboard focus only; dialogs and PiP float.
- Global palette Atom One Dark wherever possible; desktop and terminal #282C34, panel #21252B; FiraCode Nerd Font Mono, Noto Sans, Noto Color Emoji, Papirus Dark, Bibata Modern Classic; closest compatible GTK/Qt themes.
- US/RU by grave, right Alt remapped to left Ctrl, Caps Lock unchanged, mouse acceleration off provisionally. Test layout-independent shortcuts.

## Global keys
- Alt + 1/2/3/F1/F2/F3/4/5/6 selects matching workspace; add Shift to move window.
- Alt+arrows focus, Alt+Shift+arrows move; Alt+S next active workspace; Alt+F4 close; Alt+U/P shrink/grow (initial step 5 percentage points, direction needs testing); Alt+T toggle floating; Alt+Tab focus between floating/tiling; Alt+H/V split; Alt+W tabbed. No Alt+A or Alt+R resize mode. No stacking shortcut. Super+grave fullscreen (resolve layout conflicts).
- Ctrl+Alt+T WezTerm, Super+Space Vicinae, Super+V clipboard history, Super+L lock, Super+Shift+S select screenshot region to clipboard, Super+Alt+C copy path where applicable, Super+E Yazi; Alt+Shift+R restart i3, Alt+Ctrl+R reload.
- ShareX equivalents: region annotation, screenshot file (full screen/active window), screen recording. Prior keys Shift+E, Print, Alt+Print, Shift+X discussed; review conflicts with ordinary typing before enabling.

## Polybar
- Bottom, 25px initial height, one line only; current workspace label only, clickable workspace menu.
- Music controls, timer (35 min initial, wheel +/-1 min, click start/pause, right reset, middle set), stopwatch (start/pause/reset, wheel adjustment, middle copy; exact adjustment step deferred). State survives panel restart; notify on timer completion.
- CPU/RAM/GPU, download/upload rate, network state, volume, brightness, battery, mic, US/RU, tray, time/day-of-week/day/month. Click hardware and speed to open monitor, network to manage connections, battery to select power profile, date/time to open calendar; wheel volume/brightness; mic toggle.
- No separate VPN or CPU temperature indicator. Hide unavailable hardware modules; VM cannot guarantee physical sensors. Shorten labels/spacing before removing modules.
- playerctl or MPD integration, brightnessctl/ddcutil as appropriate, btop, wpctl, nmtui, pavucontrol; test actual hardware and power-profile availability.

## Terminal and files
- WezTerm, Atom One Dark, FiraCode Nerd Font Mono, ligatures OFF, no transparency/header/scrollbar, hide tab bar for single tab, padding 4px, nonblinking bar cursor, scrollback 100000, Zsh. Software rendering fallback if needed.
- Ctrl+N new tab, Ctrl+W close, Ctrl+Tab / Ctrl+Shift+Tab cycle, Ctrl+C copy selection otherwise interrupt, Ctrl+V paste, Ctrl+F search, Ctrl+=/-/0 font size. Provide pass-through for conflicting terminal sequences, verify in Fresh/Yazi/Zsh.
- Adapt existing WSL zsh config and Oh My Posh theme when source files available; autosuggestions, syntax highlighting, shared history 100000, prefix arrow search, fzf and completion. Preserve fzf/zoxide/eza/bat/delta and existing Git aliases; other CLI tools deferred.
- Port opn/reveal/cf/cc/pf/backup/backup_size/git key after inspecting actual original scripts; no secret keys in Git. No tmux/Zellij.
- Yazi primary + Thunar fallback. Hidden files/extensions/sizes, icons and previews for images/PDF/video thumbnails/code, Git and zoxide, Fresh editor, mpv media, trash by default. Arrows/Enter, Ctrl+C/X/V/A/F/N/W, F2, Delete/Shift+Delete, Super+Alt+C; distinguish internal vs system clipboard and terminal interception.

## Editors and development
- Fresh experimental primary; VS Code fallback with original config when supplied; IntelliJ IDEA retained for Java. No Neovim for now. Atom One Dark, mouse, nonmodal, autosave, no minimap, completion on request, diagnostics, project tree; verify Fresh support. Codex CLI in adjacent i3 window.
- GCC, GDB, Clang, clangd, CMake, Ninja, Make, GoogleTest; JDK 25 LTS, Maven, Gradle, JDTLS; Python + uv; Node.js LTS + npm (project-local TypeScript); Docker Engine/Compose/Lazydocker; Git/OpenSSH client/Delta; Posting; nixfmt/nixd; Codex CLI.
- Exclude Go/gopls/Delve, Valgrind, Ruff, Pyright, DBeaver, Harlequin, GitHub CLI, Lazygit, HTTPie, curl as explicit packages.

## Internet and media
- KDE Connect for phone clipboard sync and device integration; pair manually.
- slop + FFmpeg for region recording, Win+Shift+X toggle, Polybar recording timer.
- Chrome primary, Firefox secondary, Telegram Desktop, AmneziaVPN, Bitwarden browser extensions only (manual installation in Chrome and Firefox), Crow Translate; no Discord, Happ, terminal Telegram, browser keyboard extension or Translate Shell for now.
- MPD + rmpc, mpv, Parabolic + yt-dlp, HandBrake + FFmpeg, Flameshot + maim, OBS Studio, Shotcut, GIMP, nsxiv. No dedicated YouTube client, DaVinci Resolve, LosslessCut, Syncplay.
- Test actual mpv terminal graphics support and performance; GUI playback remains available.

## Documents and storage
- Obsidian, Okular, LibreOffice, Qalculate (CLI too), yad calendar. No Glow, TeX Live, Pandoc, Zathura.
- Document viewer script: PDF directly in Okular; DOCX/PPTX/XLSX convert headlessly in LibreOffice and open in Okular tabs. Cache under XDG cache/document-viewer, key by content hash (also include format/converter version where needed), 256 MB target, 30-day unused expiration, LRU, manual clear, concurrent conversion protection and atomic output; avoid deleting open PDF, handle oversized files and failure gracefully. Originals unchanged. Verify true inversion and tab behavior. Conversion fidelity may differ from Office.
- Syncthing, VeraCrypt, 7-Zip, qBittorrent. No Google Drive/rclone, FreeFileSync, Restic or Borg. Git tracks declarative configuration, not mutable app data or personal files.


## Approved Polybar refinements (supersede earlier conflicting panel requirements)

Left edge to center: workspace | Syncthing and KDE Connect (phone battery, charging, connection, actual incoming clipboard event for 3s, incoming/outgoing transfer progress if available) | CPU RAM GPU Docker | timer stopwatch | music | tray. Right center to edge: recording microphone camera | network (Wi-Fi signal/connectivity, SSID, download/upload) | output device/volume, brightness, keyboard layout | weekday DD/MM HH:MM | computer battery. Single muted vertical separator between visible groups, none at edges or center. Hide empty groups and their separators. Fixed visual widths where possible, Unicode-aware truncation with single ellipsis and right padding for names: SSID 5 cells, music title 12 cells; numeric fields left padded, network rates decimal MB/s without units. Tray last on left, priority icons (Telegram, AmneziaVPN) always visible, other genuine app icons behind separate disclosure arrow. No separate Bluetooth indicator.

Workspace and CPU/RAM/GPU/speed have no click action. Syncthing opens UI, KDE Connect opens app, Docker opens Lazydocker. Timer and stopwatch preserve existing controls. Layout click switches. Date/time opens calendar. Battery opens available power profiles. Network opens connection manager. Volume left opens slider and default output selection (HDMI, Bluetooth headphones, built-in speakers etc.), right advanced sound settings, wheel +/-5%; device icon tracks default sink, muted state hides percentage. Microphone left toggles mute, right selects input device, with level/ gain if available. Camera left toggles safe device blocking if supported, right shows visible users; do not claim complete detection. Recording idle icon visible, left selects region/start then pause/resume, right finalizes and saves, elapsed excludes pauses; paused yellow, recording red. Brightness left opens independent monitor sliders, wheel adjusts panel monitor, hardware brightness first then software dimming below hardware minimum; no automatic contrast adjustment. No unsafe privilege escalation.

Music left opens compact graphical MPD interface with Now Playing, Library and Playlists tabs: metadata/artwork, seek, queue, previous/next, play/pause, shuffle/repeat, player volume, search/filter/sort, create/rename/delete/play playlists, add/remove/reorder tracks, M3U import/export, library refresh. Right opens rmpc fallback; wheel adjusts player volume. Hide music group when no active player as applicable, without making access impossible (provide launcher). All popups use Atom One Dark, square corners, no animations. Actual device support, tray split, KDE Connect event interfaces and recording pause semantics require implementation and runtime verification. This section records approved design, not completed implementation.

### Music scope correction
User approved compact popup only: full title and artist, previous/next, play/pause, stop, repeat mode and playback order toggle (assumed shuffle, not destructive sorting). Keep rmpc for library and playlists. No custom library/playlist GUI. Initial grouping uses static separators pending dynamic empty-group handling; fixed widths are incremental, not yet complete.

Window close shortcut: Alt+F4 replaces Alt+Q; Alt+Q is unbound by i3.

## Editor correction
VS Code is the sole general-purpose code editor; Fresh removed. IntelliJ IDEA remains for Java. Yazi opens text in VS Code; Codex CLI remains adjacent. Preserve approved timer/stopwatch wheel controls instead of Windhawk Shift-click.

## Zsh prompt themes

Keep original two-line wrapped prompt, no Git segment. Five Atom One Dark variants original/violet/cyan/amber/green, synchronized prompt and syntax highlighting; theme next/prev/random/reset/name. Preserve original quoted-string yellow on reset. Persist selection per user. Exclude mktext; reveal provisionally Thunar. Clipboard file helpers and backup paths remain pending. Runtime theme switching requires validation in Zsh/Oh My Posh.

## Resource indicators

CPU 󰻠, RAM 󰍛, GPU 󰢮; neutral below 70% (RAM 75%), yellow until 89%, red from 90%. Fixed five-cell labels. Docker 󰡨 only: dim unavailable, neutral running daemon without running containers, green running containers; click Lazydocker. No count. Actual font and runtime validation pending.

## Panel finalization pass

Five-cell timer/stopwatch/recording display MM:SS until 99:59, then HHhMM, overflow 100h+. Recording time precedes icon; separator after recording. Music stays visible with centered no-track icon; click toggles playback. Fixed sync/phone/network fields and neutral healthy colors. Phone shows first available battery, low <=15%; live KDE Connect transfers not yet detected. Native tray still toggles all icons; priority tray, hardware/software brightness unification, actual popup anchoring and runtime layout verification remain open.
