## Approved terminal and shell decisions — 2026-12-26

- WezTerm remains the selected terminal. Its cross-platform nature is not a requirement; the deciding factors are its tabs, panes, searchable scrollback and Lua customization. Under Sway, use the Wayland backend. Ghostty is not selected.
- Keep the 4 px padding on all four internal edges, hide the scrollbar without disabling scrollback, and use a nonblinking vertical rectangular bar cursor (SteadyBar).
- Keep Ctrl+N/W/F for WezTerm tab/search actions even though these intercept the corresponding default ZLE bindings. Ctrl+C/V and tab cycling retain their approved semantics; pass through keys to foreground TUIs where required.
- Adapt the WSL Zsh and Oh My Posh configuration for native Linux. WSL/Windows interop is not carried over. Preserve the useful shell features, helpers and five prompt variants as specified in requirements.md.
- Extend git key into a user-managed registry of SSH identity profiles with add/list/use/status/remove operations. Private key contents remain in the user's SSH directory; only paths and Git author metadata are registered in mutable user configuration.
- The previous VM-specific software-rendering fallback is not the default for the physical Wayland workstation; use it only if hardware rendering proves problematic.

These are approved design decisions. They have not yet been implemented or runtime-tested.
## Approved architecture update — 2026-12-26 (decision recorded; migration not implemented)

The target desktop architecture has changed from the original Xorg/i3/Polybar VM prototype to a physical Wayland workstation:

- Sway is the selected initial compositor. Hyprland is a possible later migration, not an initial dependency.
- Waybar replaces Polybar. Preserve the approved panel behavior and migrate it rather than redesigning its functions.
- Ly, Vicinae, Dunst and the LXQt PolicyKit agent remain selected, subject to Wayland runtime checks.
- Replace X11-specific clipboard, screenshot, recording, background and screen-lock tools with Wayland-compatible equivalents.
- Support one or two monitors, hotplug and per-output scale/position. Exact scale values are deferred until the physical displays are identified.
- Add a Vicinae command for per-application Always tile / Always float / Reset to default rules. Store mutable rules outside the Nix store. This is approved design, not implemented.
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
8. Test GTK, Qt, VS Code, WezTerm, Vicinae and notification/authentication dialogs against the shared palette.
9. Perform a real build and hardware tests before activation.

# Implementation status

## Legacy X11 desktop foundation — prototype superseded by the approved Wayland design

Implemented: Xorg/i3 session, Ly, US/RU layouts, keyd right-Alt remap, baseline i3 bindings and window rules, palette, dark GTK fallback, fonts and cursor, Dunst, Vicinae startup/shortcuts, PolicyKit agent, i3lock, screenshot-to-clipboard command and initial WezTerm configuration.

Pending:
- Full shared GTK/Qt and Vicinae/Ly themes and app assignments.
- Super+Alt+C outside Yazi and additional ShareX-style capture bindings.
- Alt+U/P currently resize width; verify vertical and floating resizing before finalising.
- Physical X11 grave key (49) switches layout; Super+grave toggles fullscreen. Verify keyboard mapping and both languages; bare grave is reserved for layout switching.
- The old VM prototype forced WezTerm to X11 and software rendering. For the physical Sway workstation, enable native Wayland; use software rendering only as a fallback. Keep the approved Ctrl+N/W/F WezTerm shortcuts, intentionally overriding those ZLE defaults; retain Yazi pass-through where needed.
- Existing Zsh and Oh My Posh config files have not been supplied.
- Hardware/boot modules and flake.lock must be generated on the target. No Nix evaluation, build or GUI tests performed yet. Inspect the exact locked Nixpkgs/Home Manager revision before claiming compatibility.

References:
- https://wiki.nixos.org/wiki/I3
- https://docs.vicinae.com/quickstart/generic
- https://docs.vicinae.com/os-support
- https://wezterm.org/config/lua/keyassignment/ClearSelection.html
- https://wezterm.org/config/lua/config/front_end.html

## Legacy Polybar — prototype to be migrated to Waybar

Implemented initial bottom 25px single-line bar, current workspace label/menu, music controls (MPRIS), timer/stopwatch, CPU/RAM, optional GPU and battery/backlight/DDC, network status and default-route interface throughput, sound and microphone, layout, tray, calendar, monitoring and power-profile actions. Timer/stopwatch state in XDG_RUNTIME_DIR is protected by flock and atomic replacement; persists across panel restarts within a login, not reboot. Timer alarm is evaluated by panel polling, so notification can be delayed if panel is stopped. Stopwatch wheel adjusts by one second. MPD MPRIS integration will be added with media. GPU supports AMD sysfs and NVIDIA when nvidia-smi is available; Intel GPU reporting deferred. DDC requires an accessible I2C device and compatible display; no broad device permissions are granted automatically. Network rates are bytes/sec, default route only, not total of all interfaces. Battery percentage is average if multiple batteries exist. Test actual module actions, labels, fonts, one-line fit, GPU, power profiles, audio and DDC on target. No Nix evaluation or runtime tests yet.

References:
- https://polybar.readthedocs.io/en/latest/user/actions.html
- https://polybar.readthedocs.io/en/stable/user/modules/tray.html
- https://github.com/polybar/polybar/wiki/Module%3A-script

## Shell and file managers

Added Home Manager Zsh with completion, autosuggestions, syntax highlighting, shared history, prefix-based arrow search, fzf/zoxide, eza/bat/delta and provisional two-line Oh My Posh prompt. Basic Git aliases and provisional Linux-native opn/reveal/cc helpers; cf/pf, backup/backup_size, git key and exact alias/prompt migration deferred until original files are supplied. No credentials or invented Git identities.

Added Yazi (primary) with hidden files, size linemode, previews dependencies, shared palette, Zsh wrapper y, Windows-like file operation keys and Thunar (fallback) with GVfs/tumbler/udisks2. Super+E opens Yazi. WezTerm passes Ctrl+C/V/N/W/F to a foreground local Yazi process; Super+Alt+C forwards Alt+C to copy path in Yazi. In other processes normal WezTerm bindings remain. Clipboard file transfer between Yazi and graphical apps is not implemented (internal yank/paste is not system clipboard). Yazi uses the default opener until Fresh/mpv and document-viewer associations are implemented. Git status plugin, exact file extension/icon display and full theme, Thunar preferences, select-file reveal and cross-app path copy remain pending. fd, ripgrep, Poppler, FFmpeg, ImageMagick, 7-Zip and jq installed as preview/search dependencies; confirm 7-Zip package name at locked revision and consolidate with media/storage modules. No actual Nix evaluation or interactive key tests performed.

References:
- https://yazi-rs.github.io/docs/configuration/keymap/
- https://yazi-rs.github.io/docs/configuration/yazi/
- https://nix-community.github.io/home-manager/options/home-manager/programs/zsh.html
- https://nix-community.github.io/home-manager/options/home-manager/programs/yazi.html
- https://wezterm.org/config/lua/pane/get_foreground_process_name.html
- https://wiki.nixos.org/wiki/Thunar

## Editors and development

Added a preliminary editor configuration, managed partial Atom One Dark theme, auto-save every 30 seconds, nixd configuration, VS Code settings, IntelliJ IDEA and Codex CLI. The current approved design supersedes the old Fresh-first approach: VS Code is the sole general-purpose editor, with IntelliJ IDEA for Java. Fresh uses its native nonmodal defaults and default C/C++ and Java language-server definitions (clangd and jdtls on PATH). Automatic completion is off by upstream default; confirm with installed version. Full theme, project tree defaults, exact VS Code settings/keybindings/extensions and Fresh LSP behaviour still need verification. Fresh's managed config is read-only; edit Nix source and rebuild rather than relying on settings GUI to persist it. No global TypeScript, Pyright, Ruff or Go.

Added GCC/GDB/Clang/clangd/CMake/Ninja/Make/GoogleTest, JDK 25, Maven/Gradle/JDTLS, Python/uv, Node.js 26, Docker Compose/Lazydocker, Posting, nixfmt/nixd. Rootless Docker selected for safer access, with DOCKER_HOST set; privileged containers, some network operations and low ports may need different setup. Test Docker and Compose after login. Project-specific libraries (including GTest) should be explicitly supplied in a Nix devShell; installing a library in the user profile does not guarantee automatic header/library lookup.

Repaired malformed WezTerm configuration from the prior commit and added Fresh foreground handling alongside Yazi. Ctrl+N/W/C/V/F are passed to either TUI; Ctrl+Shift+N/W operate WezTerm tabs in those apps. Yazi text editor opener now runs Fresh. Verify process names, default keybindings, clipboard and editor opening with real apps. No Nix evaluation, build or actual GUI tests yet; validate package names on locked 26.11 revision.

References:
- https://getfresh.dev/docs/features/lsp
- https://getfresh.dev/docs/features/editing
- https://getfresh.dev/docs/features/themes
- https://wiki.nixos.org/wiki/Docker

## Internet and communications

Added Chrome (default HTTP/HTTPS and HTML handler), Firefox, Telegram Desktop, AmneziaVPN and Crow Translate. No Discord, extra VPN client, terminal Telegram or keyboard-navigation extensions. Browser profiles and credentials remain mutable and outside Git. No forced browser policies or automatic VPN connection. Bitwarden Desktop is intentionally excluded; the user will install the Bitwarden extensions manually in Chrome and Firefox. Other browser extension installation, Crow Translate selection shortcuts, Telegram URL handler and tray behavior remain to be tested/configured. AmneziaVPN package availability and privileged networking helper integration must be checked on the locked Nixpkgs revision and target; no broad sudo or device permissions added. Package names and desktop IDs are provisional until evaluation and runtime checks. No Nix build performed.

## Multimedia

Added MPD with local-only TCP listener and PipeWire output, rmpc, mpd-mpris bridge started by i3 for Polybar, mpv, Parabolic, yt-dlp, HandBrake, FFmpeg, OBS Studio, Shotcut, GIMP, nsxiv and Flameshot. Music directory defaults to ~/Music; create/populate it and run mpc-equivalent library update in rmpc. No automatic playback. Yazi media opener uses mpv; GUI playback is the baseline, terminal video rendering deferred. MIME associations provisional until desktop IDs are checked.

Print saves the whole screen, Alt+Print saves the active window, Super+Shift+E opens Flameshot region annotation, Super+Shift+X opens OBS (does not start recording automatically). Existing Super+Shift+S clipboard capture retained. Bare Shift+E/X not intercepted to preserve typing. Screenshot directory ~/Pictures/Screenshots chosen provisionally; unique filenames and cleanup on capture failure. OBS recording profiles and hotkeys need target setup; no automatic recording. rmpc theme/keymap, MPD bridge behavior, audio output, actual screenshot bindings and package availability require runtime checks. Fixed Polybar script path from home/ to repository scripts/. No Nix evaluation or build performed.

## Phone integration and region recording

KDE Connect Home Manager service and indicator enabled; pair manually. Firewall ports TCP/UDP 1714-1764 are not opened globally; allow on a trusted interface after identifying it. Android clipboard restrictions apply. Win+Shift+X now toggles slop/FFmpeg recording using a transient user service, 30 fps H.264 MKV, no audio by default, ~/Videos/Recordings. Odd dimensions rounded down. Polybar displays elapsed recording time. OBS remains installed. Test service stop/finalization, X11 selection, package and module availability, clipboard and firewall on target. No runtime or Nix tests performed.

## Documents

Added Obsidian, Okular, LibreOffice, Qalculate GUI and CLI. document-viewer opens PDFs directly and converts DOCX/XLSX/PPTX with an isolated LibreOffice profile, SHA-256 content/format/converter identity, atomic cache publication and serialized access. Cache PDF budget 256 MiB, 30-day expiry and LRU pruning on invocation. Current-login previews are conservatively protected until runtime directory removal; --clear-cache removes only unprotected previews. Oversized/full-cache or failed conversions fall back to LibreOffice view mode with notification. Temporary conversion files are outside the PDF budget but removed after normal completion. Stable paths support Okular reading history; Okular metadata is not cleared. Enable opening files in tabs and color inversion in Okular settings on target; verify reading position after reconversion, conversion fidelity, MIME associations and Yazi rule schema. No Nix build or GUI tests performed.

## Storage and synchronization

Added user Syncthing service (no tray), VeraCrypt, p7zip, qBittorrent and Xarchiver as graphical archive frontend. Thunar archive plugin and Yazi archive opener configured; verify plugin discovery, package names and desktop IDs. Syncthing devices and folders are configured manually via local GUI at http://127.0.0.1:8384; no credentials, device IDs, or folders invented. No global firewall ports opened; direct LAN sync may need trusted-interface rules. qBittorrent and VeraCrypt are manual launch only. VeraCrypt privilege/mount integration needs target testing; no blanket sudo permissions. No separate backup service. Syncthing progress Polybar module and other additional indicators pending. No Nix evaluation or runtime tests performed.

## Additional Polybar indicators

Added running Docker container count (hidden at zero; click Lazydocker), Syncthing weighted byte completion across local and connected remote folder copies (unknown if any configured peer unavailable; click local GUI), phone connectivity and battery via KDE Connect CLI/D-Bus, and microphone active direct source-to-running-capture-stream link detection via PipeWire (may miss indirect/filter graphs). Syncthing activity is inferred from local syncing state or traffic delta while incomplete; not exact file-transfer proof. API key read locally from standard Syncthing XML config, never logged. Custom GUI address/config paths not supported yet. KDE Connect incoming clipboard and file transfer events deliberately pending actual D-Bus interface inspection; generic clipboard changes cannot establish origin. No outgoing clipboard indicator. Verify package names, D-Bus property, Polybar formatting, rootless Docker socket environment, microphone graph and Syncthing API on target. No build or runtime tests performed.

## Compact panel

Reordered optional modules toward center; left workspace/timer/stopwatch/phone/sync/music/docker/recording, right camera/battery/brightness/GPU/CPU/RAM/speed/network/mic/volume/layout/tray/date. Nerd Font glyphs provisional, 2px margin each side, music 12 characters, decimal MB/s without units, DD/MM HH:MM. NetworkManager connectivity color and cached Wi-Fi signal; connectivity check availability depends on NetworkManager configuration. Camera detects running PipeWire video sources and visible V4L2 open descriptors (amber for access, not proof of capture); no unsafe global camera toggle. Right click shows visible process IDs. KDE Connect charging property provisional; clipboard and transfer events still pending. Variable width labels and tray can still move adjacent modules; no fixed-width guarantees. No build/runtime tests.

### Audio and network iteration
Added provisional WirePlumber output icon and input/output selection dialogs, fixed-width SSID (iwgetid, connection name fallback), numeric padding. Audio dialog applies changes on confirmation, not live; gain meter, proper brightness menu, dynamic separators, and split tray pending. No runtime verification.

### Recording and display iteration
Recorder now captures independent H264 MKV segments, pauses by finalizing a segment, resumes with a new segment, and joins using concat stream copy on explicit stop. Failed joins retain segments. Idle/paused/recording indicators; right click stops, Win+Ctrl+Shift+X stops (new provisional shortcut). Display popup exposes independent XRandR software dimming (10–100%, confirmation applies); hardware wheel path retained, software fallback when hardware unavailable. Combined hardware/software scale and output-to-DDC mapping still pending; popup and wheel may represent different quantities. No runtime tests.

### Tray and device status iteration
Added a provisional separate tray arrow invoking Polybar IPC module_toggle for the native tray. This toggles the entire tray, not a priority subset; keep the tray visible until a selective host is verified. KDE Connect battery charging probes both candidate property names; incoming clipboard and file progress are not implemented because the event interface has not been verified. Camera process detection probes each device separately; no privileged blocking action is installed. These limitations are intentional rather than displaying invented events or claiming privacy protection. Runtime verification pending.

### Optional panel groups and fixed labels
The music and battery group separators now belong to the corresponding script modules, so an empty module hides its own preceding separator. Other groups retain static separators because each contains an always-present module under normal operation. Music may be absent; the remaining timer and tray groups still have exactly one separator. SSID and track name padding uses nonbreaking spaces to survive ASCII whitespace trimming. Python unit tests cover truncation, padding, and absent/stopped player states. Actual rendered widths, glyphs and separator spacing still require an X11 test.

### Audio device menu iteration
The volume and microphone dialogs now separate device switching from level and mute adjustments. Selecting a new device and pressing Switch changes the WirePlumber default without setting its volume or mute state; the menu then reloads its current values. Gain and mute on a stale dialog are rejected if the default changed or the node disappeared/reused its ID (compare object.serial and node.name). Empty or unidentified defaults fall back to pavucontrol. The compact slider applies after confirmation; live input levels and advanced routing are exposed via pavucontrol. Output icon recognizes HDMI/DisplayPort before generic headphone hints, and Bluetooth via explicit properties. A capture connection can still be active when the default microphone is muted; red muted icon plus ! means a visible direct capture link is active, not proof of audible recording or that all sources are muted. No continuous background audio sampling was added. Device profiles, current stream migration, actual meter and visual behavior still require PipeWire/X11 runtime testing.

### Muted output indicator
The output widget preserves exactly one device-type icon (speakers, HDMI/display, headphones, USB or generic). When the current output is muted, show the same icon in the muted palette color without volume percentage or a separate mute glyph. Unmuted output continues to show its actual level. This correction does not change mute or default-device switching behavior.

Bluetooth headphones use the single Nerd Font glyph U+F0970; wired headphones retain U+F02CB. Actual font rendering remains to be checked.

Software brightness dialog rejects non-finite or out-of-range slider values and clamps initial slider display to its supported range. Hardware/software unified scale and monitor mapping remain pending.
