# Windows → NixOS migration checklist

Application-specific exports and their migration decisions are tracked separately in [application-migration.md](application-migration.md). Use that audit before implementing each app; this checklist alone does not contain all settings.

The sequenced plan for the remaining groups, current implementation state and acceptance criteria is in [application-migration-plan.md](application-migration-plan.md).


Source: user-supplied inventory of the Windows backup (manifest dated 2026-12-10, supplied 2026-12-19). It describes settings and backup coverage, not the actual contents of each configuration file. This is a migration backlog, not a claim that any settings have already been ported.

## Migration policy

- The goal is equivalent daily workflows, not binary compatibility or an exact Windows UI. Preserve deliberately approved NixOS choices in [requirements.md](requirements.md); ask before reverting them to older Windows defaults.
- Classify each source setting: **reuse** (portable syntax and compatible version), **adapt** (paths, commands, platform-specific settings), **replace** (equivalent Linux mechanism), **exclude** (explicit decision or unnecessary Windows-only behavior), or **review** (needs user decision).
- For every migrated item: inspect original source, record the mapping and any omitted options, implement declaratively when practical, and verify on the target. Separate successful evaluation, full build, and interactive testing.
- Keep the original backup separate. Do not commit raw account profiles, credentials, tokens, cookies, private SSH keys, VPN subscriptions, OBS stream keys, Syncthing identity or API keys, personal data, database contents, browser state, binaries, or machine-specific caches to this repository. Even a private source repository should contain only reviewed/sanitized exports; deleting a committed secret does not erase Git history.
- Do not bulk-activate scripts from the Windows backup. Review them as data. Windows paths, registry entries, drivers, executables, keyboard interception, and device identifiers require Linux equivalents.
- Initial VM tests do not establish two-monitor, physical GPU, HDMI/Bluetooth audio, DDC, battery, webcam, Wi-Fi, or sleep/wake behavior.

## P0 — development and shell (first source batch)

| Item | Windows source / evidence | Migration work | Acceptance |
| --- | --- | --- | --- |
| Zsh and shell helpers | WSL .zshrc, .profile, sourced functions, PowerShell profiles where useful | Reuse portable Zsh; adapt Windows-only helpers and programs, opn/reveal/cf/cc/pf/backup/backup_size and relevant aliases | Same intended shell behavior, path handling and interactive shortcuts |
| Oh My Posh | Zsh/PowerShell themes | Preserve theme and long path behavior; translate Windows-specific segments | Prompt renders correctly in Kitty with its built-in Shell Integration; no duplicate prompt markers, no loss of the wrapped two-line Oh My Posh prompt |
| Git, SSH, Delta and git key | `.gitconfig`, non-secret SSH settings and the legacy `git key` alias were reviewed; the Linux manager is installed declaratively | Register profiles on the target host after importing SSH keys. Test each identity with a real clone/push | `git key add/list/use/status/remove` works, `git key <profile>` remains a shorthand, and no private key or personal identity is stored in Nix/Git |
| eza/fzf/zoxide/bat | WSL and PowerShell profiles | Reuse flags and keybindings compatible with installed versions | Matching interactive search, navigation and output |
| clangd | Windows and WSL config | Prefer WSL settings; preserve strict missing/unused include diagnostics | Diagnostics in C++ project are checked |
| VS Code | settings.json, keybindings.json, tasks/snippets, exported list of 42 extensions | Translate paths and terminal profiles; map extensions to supported versions; preserve Atom One Dark, Fira Code, autosave and formatting where compatible | Equivalent editing/build/debug workflow, no Windows-only commands or paths |
| C/C++ project templates | cpp directory, MSYS2/WSL build/run/debug configs | Prefer native Nix devShell and WSL-equivalent tools; port tasks and launch settings | Compile, debug, test in a representative project |
| IntelliJ IDEA | Legacy Windows source inventory | Excluded: VS Code is the only installed graphical code editor, including for Java. Do not migrate IDEA settings or install another IDE. | No IDEA package or profile in the target system |
| Docker | non-secret CLI/Engine settings, BuildKit and 20 GB GC preference | Translate to rootless Linux Engine where possible; review supported GC settings; document incompatibilities | Build, run, Compose and existing user-approved rootless setup work |
| Codex | non-secret preferences only, if available | Adjacent Kitty OS-window launcher is implemented with Ctrl+Alt+Shift+C; authenticate separately and verify project CWD/window placement | Launch in a separate Sway-managed tiled Kitty window beside the active workspace |

The initial source review has now been performed; see the source audit below. Reviewing a source file is not the same as implementing or testing the migration.

## P1 — daily desktop workflows

| Item | Status / work | Acceptance |
| --- | --- | --- |
| GlazeWM → Sway | Existing i3 file is a legacy reference, not the target. Port only approved mappings and behavior to Sway; use eight workspaces (1/2/3/F1/F2/4/5/6), zero gaps and Alt+F4. F3 is not a workspace; both Alt+F3 and Alt+Shift+F3 stay unbound. Inspect floating/transient rules and monitor behavior. | Test rules with actual applications and two displays; verify both keyboard layouts |
| Windhawk → Sway/Waybar/Yazi | Preserve reviewed useful behaviors: separate system-input controls for Right Alt remapping, Fn-like navigation and held scrolling; keep Sway-owned grave/tilde input, monitor-local Alt+Tab and window shortcuts in Sway; keep selected-path copying in Yazi; adapt volume wheel/mute, media, timer/stopwatch and movable tray. Exclude F1 blocker, Win+Alt+Tab, CapsLock remaps, Alt+Q/Alt+W remaps, Left Win+SC029, standalone Win/Alt blocking and TimeTools Ctrl+Alt+H. | Match the per-action ownership decisions in the Windhawk audit below; do not import rejected or obsolete shortcuts |
| Polybar → Waybar | Reimplement the approved module layout and interactions for Wayland. Existing Polybar scripts are behavior references only; do not carry XRandR/xdotool/stalonetray dependencies into the target. | Stable one-panel placement on main output; widget actions and tray overflow work on actual target |
| PowerToys | PowerToys Run is covered by Vicinae, Explorer helpers by Yazi, and PowerDisplay by Waybar brightness controls | All other uncovered functions (Always on Top, Color Picker, File Locksmith, Find My Mouse, Measure Tool, PowerRename and Image Resizer) are explicitly rejected; do not implement equivalents | No additional packages, scripts or shortcuts for the rejected functions |
| Twinkle Tray | Hardware + software brightness and monitor mapping | Independent display sliders, wheel affects panel display; preserve approved 5% step |
| Windows Terminal / prior WezTerm settings → Kitty | Use the old configs only as references for portable appearance and interaction preferences; recreate them in Kitty's native configuration, not Lua | Verify clipboard, tabs, panes, search, scrollback, keyboard behavior and Yazi DnD in both directions |
| Explorer → Yazi | Yazi is the sole file manager; persistent Yamb favorites, on-demand directory sizes, rich previews, archive browsing and native DnD. Use two independent Yazi instances in separate Kitty windows for side-by-side work; do not add a dual-pane plugin/fork or another file manager | Matching everyday file workflows; verify shared bookmarks and cross-window DnD on Wayland |
| ShareX/Snipping Tool | Existing capture bindings and region recording; compare save preferences, annotation, pause/resume and finalization | Full screen, window, region, pause/resume and save; no data loss on recording stop |
| Hotkeys/AutoHotkey | Original script/mod intent; installed Hotkeys.ini and AHK scripts require user-supplied source if available | Map shortcuts without collisions or changing approved keyboard behavior |
| TimeTools | Implemented in Waybar: 35-minute default timer, 60-second timer adjustment, one-second stopwatch adjustment, finish notification and timestamped event log | Runtime-check timer/stopwatch controls and persistence on the target desktop; no activity categories, daily summaries or productivity statistics |
| KDE Connect | Phone Link replacement; pairing and actual clipboard/transfer behavior | Verify trusted network, pairing, clipboard and real transfer events; do not fake status |
| FogramGuard / Site Blocker | Purpose/config unknown, or backup incomplete; inspect source or user description | Decide whether to implement; no execution of unknown Windows binaries |
| Desktop personalization | Windows theme, font, wallpaper and UI usability | Match approved palette and font; review optional wallpaper without overriding existing decisions |

## P2 — applications and storage

| Item | Source / desired work |
| --- | --- |
| Firefox | Portable prefs, containers, toolbar layout, bookmarks toolbar, download button, new-tab and privacy options; sessions/accounts separately and manually |
| Chrome | No raw configuration reported; preserve separately chosen default browser; sign in or set preferences manually if desired |
| Telegram / AmneziaVPN | Apps already selected; configure manually, keep account/session/VPN data out of Git; priority tray status to test |
| Crow Translate | Read sanitized registry export/settings; adapt translation languages, engine, OCR and hotkeys |
| OBS | Recreate 16:10 (1920×1200, x264/MKV) and actual 16:9 profile (1920×1080, AMD/Hybrid MP4; supersedes the earlier inventory dimensions); 30 FPS, 6000 kbps video, 160 kbps audio, 48 kHz; adapt capture sources and AMD encoder to actual Linux hardware |
| GIMP | Review portable shortcuts, layouts, tools, brushes, filters and presets; import compatible settings |
| Shotcut | Selected replacement for DaVinci; Windows settings absent from report, review needed workflow manually |
| HandBrake | Explicitly excluded from the approved package set. The old Windows preset is retained only as historical source inventory; do not install or migrate it. | No HandBrake package/profile in the target |
| Parabolic / yt-dlp | Source app.db unreadable in report; review desired options rather than overwrite database blindly |
| MusicBee → MPD/rmpc | Preserve intended playback order, ReplayGain and disabled crossfade; evaluate equivalent EQ only if needed; inspect non-secret playlists/settings; approved Polybar popup stays compact |
| VLC → mpv | Translate relevant dark UI, playback/subtitle preferences and shortcuts; no Syncplay unless user revisits exclusion |
| Obsidian | Review non-secret global preferences and vault-local .obsidian settings if supplied; notes and vault data separately |
| SumatraPDF → Okular | Tabs, dark/inverted reading, fit-page preference, saved position; test conversion/viewing workflow |
| Office → LibreOffice | Already selected; templates/macros absent, only review if user needs them |
| Syncthing | Three source folders: Mine (send-only), Shared and Obsidian (send/receive); watch changes and periodic one-hour rescan; map Linux paths carefully before enabling; do not sync whole disk or overwrite/delete existing data; new identity/pairing manually |
| qBittorrent | Translate download paths, categories, network ports, RSS and watched folders; BT_backup absent, do not claim active sessions can be restored |
| VeraCrypt | Disable history and password caching; validate logout dismount; existing encrypted containers handled separately |
| 7-Zip / Yazi | Use Yazi's native 7-Zip extraction integration and ouch for archive preview/compression. Xarchiver is excluded; no standalone archive GUI. | Preview, extract and compress representative formats inside the approved Yazi workflow |
| Steam | Not currently required; review client and save migration only if user requests it; games and off-backup saves need separate handling |

## Previously approved exclusions / decisions

Keep DBeaver, Happ, FreeFileSync, DaVinci Resolve, LosslessCut, Syncplay and Microsoft Office out of the base configuration unless the user explicitly changes the decisions. Google Drive is approved specifically as an `rclone mount` FUSE directory at `~/Data/Local/Google Drive` for Yazi and other applications; per-file sync indicators are deferred. Posting replaces Postman; review API collections only if needed. Edge, Windows ADK/WinPE, Windows drivers, Windbg/Procmon and Windows runtime libraries are not transplanted directly; review a Linux equivalent only when a specific workflow requires it. No automatic game installation. Windows Node version, original workspace count and shortcuts are not automatically restored in preference to approved NixOS choices.

## Source batches

1. First request: sanitized WSL dotfiles and sourced scripts, Oh My Posh themes, .gitconfig, clangd config, VS Code settings/keybindings/tasks/snippets/extensions list, cpp templates, selected PowerShell profile functions needed in Linux. No passwords, auth headers, tokens, private keys or histories.
2. Next: GlazeWM and non-secret PowerToys/Windhawk configuration / source (no executable binaries), Hotkeys/TimeTools settings if actually available, relevant Windows Terminal/WezTerm source preferences for migration to Kitty.
3. Then: Firefox, OBS, GIMP, MusicBee, VLC, Crow Translate, Syncthing, qBittorrent and VeraCrypt settings selectively exported without credentials or personal content. IDEA and HandBrake are excluded; archive settings are reviewed only for the Yazi/ouch workflow.

A separate private, sanitized source repository or batch archives provided by the user are preferable to mixing original backups into the declarative NixOS configuration. Inspect the inventory first and keep a record of every setting migrated, replaced, skipped, or needing clarification.

## Verification

- Evaluate against pinned flake inputs and inspect build plan.
- Run full build, then bootable VM test (the audit configuration is not a bootable host).
- Test keyboard shortcuts, desktop interactions, app workflows and persistence.
- Test physical hardware, audio outputs, two displays, brightness and capture devices separately.
- Update [implementation.md](implementation.md) and [audit.md](audit.md) with actual results. Do not mark rows complete merely because equivalent apps are installed.

## Actual source audit — 2026-12-19

Source: [eiwosq/windows-backups](https://github.com/eiwosq/windows-backups), main, recursive tree `786139cca3b91707179b97ae6063fc8ddb30e42e`, 2,415 file entries, including 29 application directories. Tree inventory is complete; the following is a selective analysis of substantive text configs, not a line-by-line review of every file. No backup scripts, executable files or mods were run. No source files or live NixOS settings were changed during this audit.

| Source files / area | Confirmed settings and migration implications |
| --- | --- |
| `WSL/.zshrc`, `WSL/my_config_wsl.omp.json`, `WSL/omp-wrap.zsh`, `WSL/omp-path-wrap.py` | Eza and Git aliases, prefix-history search, shared/deduplicated history, Zsh completion; port native functions and Unicode-aware wrapped OMP path with its Zsh hooks. Source 10k history vs approved 100k: keep approved 100k. Adapt cf (copy files), cc (copy text/stdin), opn/reveal (open/reveal), pf (paste files), mktext and backup/backup_size; replace Windows clipboard, Explorer, PowerShell and drive-mount dependencies. Keep WSL-specific proxy, cvc and sleep helpers out until needed; do not import login or credential details. |
| `WSL/HomeFiles/.gitconfig`, `WSL/HomeFiles/.config/clangd/config.yaml` | Git aliases and Delta, quotePath=false; review transport and key-related commands before porting. clangd MissingIncludes and UnusedIncludes both Strict: reuse. SSH keys and identities provisioned independently. |
| `Apps/VSCode/User/settings.json`, `keybindings.json`, `Apps/VSCode/extensions.txt`, `cpp/wsl/.vscode/` | 42 extension entries; Atom One Dark, Fira Code with editor ligatures, compact UI, autosave, disabled automatic suggestions and minimap, custom tab/sidebar/terminal controls. Preserve native extensions and portable preferences; remove/adapt Remote WSL, /usr/bin and Windows paths, validate shortcut conflicts. C17/C++17, debug -g -Wall -Wextra, Ninja/CMake, compile_commands, GDB and build output; use native Nix devShell/PATH, not assumed FHS paths. Do not replace Fresh experimental primary. |
| `Apps/IntelliJ IDEA/IntelliJIdea2026.1/options/windows/keymap.xml`, `keymaps/Windows copy.xml` | Active custom Windows copy keymap, including Alt+1, Alt+F12, Alt+arrows, Ctrl+Tab, Ctrl+W. Map against i3 global bindings; review code style, editor and SDK settings next. |
| `Apps/GlazeWM/glazewm/config.yaml` | Actual Alt+1/2/3/F1/F2/F3/4/5/6 maps to Windows workspaces 1–9, plus fixed left-monitor workspace; user approved NixOS layout and gaps take precedence. Port useful app assignment, floating/ignore rules and cursor behavior after review. Source close Alt+Shift+Q does not override agreed Alt+F4. |
| `Apps/Windows Terminal/settings.json` | Actual Atom One Dark, FiraCode Nerd Font Mono; map approved terminal visual choices to Kitty and review sendInput actions. |
| `Apps/PowerToys/settings.json` | Enabled AlwaysOnTop, ColorPicker, File Explorer helpers, File Locksmith, FindMyMouse, Image Resizer, Measure Tool, PowerDisplay, PowerRename, PowerToys Run. Map functionality to Linux tools, not Windows binaries. |
| `Apps/Twinkle Tray/settings.json` | Source hotkey step 10%, scroll step 2%, startup brightness enabled. Approved NixOS controls supersede steps; implement per-display controls with hardware and software dimming. |
| `Apps/ShareX/HotkeysConfig.json` | Source Shift+E region, PrintScreen entire screen, Alt+PrintScreen active window, Shift+X screen recorder. Do not silently replace approved Linux shortcuts; compare coverage. |
| `ProgramsSetup-v16.1/Assets/Windhawk/taskbar-time-tools.wh.cpp` and `Windhawk/UserData.whbackup` | The source is v0.2.3; the saved v0.2.6 settings establish a 35-minute timer, 60-second adjustment, visible timer and stopwatch, visible widget and finish notification. These values are carried into Waybar. The Linux implementation records timestamped timer/stopwatch actions and durations only; categorized sessions, activity labels and daily statistics are intentionally excluded. Ctrl+Alt+H is also excluded. |
| `Windhawk/UserData.whbackup`: Taskbar Volume Control v1.3.1 | Scroll area is taskbar; middle-click mute enabled; Ctrl+scroll disabled; all scroll-anywhere modifiers disabled; full-screen scrolling disabled; volume step is 2. | Adapt taskbar wheel and middle-click mute in Waybar; do not add modifier-based scroll-anywhere behavior. |
| `Windhawk/UserData.whbackup`: Taskbar Fluent Media Player v1.6.0-fix3 | Player left-click opens mini-player, right-click opens context menu; album-art double-left-click opens app; wheel over player switches tracks, wheel over album art switches sessions. Buttons are Repeat/Previous/Play/Next. | Adapt useful controls to the existing MPRIS/Waybar player, preserving the approved compact presentation. |
| `Windhawk/UserData.whbackup`: Alt+Tab per monitor v1.2.1 | Alt+Tab switcher location is cursor monitor and visible windows are from cursor monitor; Win+Alt+Tab settings select primary monitor and all outputs' windows. | Port Alt+Tab only, scoped to the output under the pointer; omit Win+Alt+Tab. |
| Windhawk tray/media source under `ProgramsSetup-v16.1/Assets/Windhawk/` | Split tray and media player sources present; Windows-specific implementation should not be compiled on Linux. Use for behavior comparison only; approved compact Polybar player popup and tray design remain. |
| `Apps/Docker Desktop/CLI/daemon.json` | BuildKit GC enabled, defaultKeepStorage 20GB, experimental=false. Adapt to native rootless Engine; verify support rather than importing blindly. |
| `Apps/Firefox/SafePrefs.js` | Bookmarks toolbar always, download button stays visible, top sites and new-tab widgets disabled. Containers and handlers present; review and selectively map, not raw browser sessions. |
| `Apps/OBS Studio/basic/profiles/1610/basic.ini`, `169/basic.ini` | Actual 1920×1200 x264/MKV and 1920×1080 AMD/Hybrid MP4; both 30fps, 6000 kbps video, 160 kbps audio, 48 kHz. Bitrate fields are configured defaults; actual recording quality depends on mode. Adapt capture sources and encoder; do not assume AMF availability. |
| `Apps/HandBrake/presets.json` | Default Fast 1080p30, x264, RF22, MP4 verified. Reuse compatible preset. |
| `Apps/MusicBee/MusicBee3Settings.ini` | Shuffle enabled, RepeatMode=1 (validate exact enum before mapping), ReplayGain enabled, crossfade disabled. Implement equivalent MPD/rmpc behavior, keep compact Polybar controls. |
| `Apps/Syncthing/SafeSettings.json` | Mine send-only; Shared, Obsidian send/receive; all rescan 3600 s. Map paths before starting sync, pair devices independently. |
| `Apps/VeraCrypt/Configuration.xml` | Password cache disabled; wipe cache on auto-dismount; dismount on logout enabled. Preserve security intent without blindly copying forced dismount behavior. |
| GIMP, VLC, SumatraPDF, qBittorrent | Text configs present/read at preliminary level; SumatraPDF dark theme verified, VLC has active UI/subtitle/playback/key settings. Deeper option-by-option review pending. |
| Obsidian, Steam, DaVinci, PowerToys state, other application data | Inventoried but not exhaustively read. Review only needed settings and selected program-specific configuration; exclude caches/session/account state. The backup includes database/session/cookie filenames and Docker CLI state; this is a risk indicator, not confirmation of exposed live secrets. Do not mirror whole directories into NixOS. |

## Windhawk hotkey and input decision register — 2026-12-27

Source: `Windhawk/UserData.whbackup`, format `windhawk-user-data-v1`, with 16 stored mod records. The backup contains mod IDs, versions, source text and settings, but no explicit per-mod enabled/running flag. The values below are saved settings, not proof that each mod was active at backup time.

| Saved source behavior | Saved setting | Target decision |
| --- | --- | --- |
| Right Alt acts as Left Ctrl | Enabled | Port through a low-level keyboard remapper; test modifier release and chords |
| Ctrl+Esc inserts grave | Enabled | Keep as a system-level Sway binding |
| Ctrl+Alt+G / Ctrl+Alt+Shift+G inserts grave/tilde | Disabled | Exclude; Ctrl+Esc is the grave-entry shortcut |
| Ctrl+Alt+D / Ctrl+Alt+Shift+D inserts ё/Ё | Disabled | Exclude |
| CapsLock tap switches language | Disabled | Exclude; physical grave switches US/RU |
| Ctrl+CapsLock / CapsLock+Ctrl toggles Caps Lock | Enabled | Exclude; preserve native Caps Lock behavior |
| Left Alt+Q → Alt+F4 | Enabled in source settings | Exclude; Alt+F4 remains Sway's close-window shortcut; Alt+Q has no custom action |
| Left Alt+W → Alt+Q | Enabled in source settings | Exclude; Alt+W remains Sway's tabbed-layout command |
| Ctrl+Alt+T launches Windows Terminal | Enabled | Adapt to the already-approved Kitty binding |
| Left Win + physical SC029 → Win+Up | Enabled | Exclude; no replacement needed |
| Win+Alt+C copies Explorer paths | Enabled | Replace with Ctrl+Shift+C inside Yazi only; copy selected filesystem paths |
| Fn-like Menu/Help navigation | Enabled; source=auto (Menu and Help) | Adapt: Menu/Help + arrows → Home/End/Page Up/Page Down; + Backspace → Delete |
| Standalone Win blocking | Enabled | Exclude; no blocking needed in Sway |
| Standalone Left Alt blocking | Enabled | Exclude; no blocking needed |
| Win+A / Win+Z held scroll | Enabled | Adapt to Super+A / Super+Z; preserve hold-to-scroll semantics |
| Win+Alt+A speed toggle | Enabled; slow=20, fast=45 | Adapt to Super+Alt+A; starts in slow mode each session |
| XButton2 / XButton1 held scroll | Enabled | Adapt to mouse-input handler; up/down respectively |
| Alt+Tab monitor-local switcher | cursor output; cursor-output windows | Implemented in Sway using wl-find-cursor pointer coordinates and Sway output rectangles; verify coordinate semantics and monitor behavior on the target session |
| Win+Alt+Tab switcher | primary output; all outputs' windows | Exclude |
| TimeTools Ctrl+Alt+H visibility hotkey | Enabled | Exclude; retain timer/stopwatch widget interactions without this shortcut |
| F1 Blocker | Mod record present; no settings payload | Exclude as requested |
| Taskbar Volume Control | middle-click mute enabled; volume wheel over taskbar | Adapt volume wheel and middle-click mute in Waybar |

The future input-controls panel is limited to behaviors handled by a separate system input backend rather than by Sway or an application. Its independent entries are: Right Alt → Left Ctrl; Fn-like Menu/Help navigation; Super+A and Super+Z held-scroll directions; the Super+Alt+A speed toggle; and XButton2/XButton1 held-scroll directions. Each direction and the speed toggle has its own switch; there is no global all-actions switch.

Sway-owned bindings are not panel entries: this includes the unmodified physical-grave layout switch, Ctrl+Esc grave input, Ctrl+Alt+Shift+T tilde input, Super+grave fullscreen, the monitor-local Alt+Tab switcher, and all workspace/window/launch/microphone/lock/capture shortcuts. Application-owned bindings are also excluded, including Yazi's Ctrl+Shift+C selected-path copy and Kitty's terminal shortcuts. Keep each action in its owning Sway or application configuration. The panel is deferred until the system input handlers exist and must not be used as a prototype for toggling a Sway binding.

The layout switch is the unmodified physical grave key (standard PC keyboard XKB keycode 49). `Ctrl+Esc` types the literal grave; `Ctrl+Alt+Shift+T` types a literal tilde. The latter is retained in the target design even though the saved `graveTilde` setting in this backup is disabled.

## Windhawk audit status — pending

The saved `Windhawk/UserData.whbackup` has now been inspected: it contains 16 mod records with embedded source and saved settings, including the Hotkeys (AHK port) v1.1.0 configuration. The backup does not contain an explicit enabled/running flag per mod, so it establishes saved settings but not which mods were active at the moment of backup. The complete migration of all 16 mods and their non-keyboard behaviors remains pending; accepted and rejected keyboard/input behaviors are recorded in the decision register below.

Before final integration, review the installed mod list and available configuration/source for every active mod. For each one, record its intended user-visible behavior, distinguish portable intent from Windows-only implementation, classify it as Port / Adapt / Recreate / Exclude / Unavailable, map it to a Linux-native component where possible, and document any lost behavior, dependencies, hotkey collisions and runtime acceptance tests. Do not execute Windows mod binaries on Linux.

### Next implementation batches

1. Native Zsh/OMP and CLI helpers, Git/clangd; tests for clipboard, wrapped paths, input quoting, file ops and archive behavior.
2. VS Code and C/C++ templates; selectively map IntelliJ keymap and code styles, checking conflicts with i3.
3. Window assignment, file manager and PowerToys-equivalent workflows; TimeTools timer/stopwatch functionality is already implemented. Only target-session runtime verification remains.
4. Application presets, OBS/HandBrake/media, Firefox, Syncthing, VeraCrypt and Docker; confirm actual hardware/path-dependent settings on booted system.
5. Remaining lesser-priority application preferences, only if relevant. Windhawk binary archives, registry settings and unreviewed program state require separate inspection if necessary; do not execute them.

No setting is marked implemented just because the backup has been inspected.
