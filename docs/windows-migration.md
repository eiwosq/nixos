# Windows → NixOS migration checklist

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
| Oh My Posh | Zsh/PowerShell themes | Preserve theme and long path behavior; translate Windows-specific segments | Prompt renders correctly in WezTerm |
| Git, SSH, Delta | .gitconfig, non-secret SSH settings, aliases and pager preferences | Adapt paths and transport; verify identity with user; provision keys separately | Cloning, diff, aliases and push work without secrets in Git |
| eza/fzf/zoxide/bat | WSL and PowerShell profiles | Reuse flags and keybindings compatible with installed versions | Matching interactive search, navigation and output |
| clangd | Windows and WSL config | Prefer WSL settings; preserve strict missing/unused include diagnostics | Diagnostics in C++ project are checked |
| VS Code | settings.json, keybindings.json, tasks/snippets, exported list of 42 extensions | Translate paths and terminal profiles; map extensions to supported versions; preserve Atom One Dark, Fira Code, autosave and formatting where compatible | Equivalent editing/build/debug workflow, no Windows-only commands or paths |
| C/C++ project templates | cpp directory, MSYS2/WSL build/run/debug configs | Prefer native Nix devShell and WSL-equivalent tools; port tasks and launch settings | Compile, debug, test in a representative project |
| IntelliJ IDEA | non-secret keymaps, schemes, code style, editor/debug/JDK/terminal settings | Selectively import portable XML; adapt SDK and terminal paths | Java project builds and debugs; expected shortcuts and formatting |
| Docker | non-secret CLI/Engine settings, BuildKit and 20 GB GC preference | Translate to rootless Linux Engine where possible; review supported GC settings; document incompatibilities | Build, run, Compose and existing user-approved rootless setup work |
| Codex | non-secret preferences only, if available | Integrate adjacent launcher and user settings; authenticate separately | Launch beside active editing window |

No raw settings in this batch have yet been inspected. Do not guess missing source values.

## P1 — daily desktop workflows

| Item | Status / work | Acceptance |
| --- | --- | --- |
| GlazeWM → i3 | Core layout/bindings implemented; inspect original window assignments, floating/exclusion rules, startup and multi-monitor behavior | Test rules with actual applications and two displays; approved workspace order, gap sizes and Alt+F4 remain |
| Windhawk → i3/Polybar/Yazi/Thunar | Review monitor-local Alt+Tab, classic context menus/file sizes/navigation, F1 blocker, folder picker, menu cleanup; preserve compact panel, volume wheel, media, time tools, tray refinements | Equivalent useful workflows without forcing Windows UI or stealing approved Alt+F1/F2/F3 |
| Polybar | Continue existing refinements: dynamic separators, priority tray, per-monitor brightness, permission indicators, KDE Connect events, fixed widths, popup behavior | Stable alignment; widget actions on actual target; no false device/permission claims |
| PowerToys | Review Always On Top, Color Picker, File Explorer helpers, File Locksmith, Find My Mouse, Image Resizer, Measure Tool, PowerDisplay, PowerRename; Vicinae replaces Run | Select Linux equivalents only for features user still needs; test hotkeys and avoid collisions |
| Twinkle Tray | Hardware + software brightness and monitor mapping | Independent display sliders, wheel affects panel display; preserve approved 5% step |
| Windows Terminal → WezTerm | Existing configuration; compare old copy-on-select and hotkeys against approved WezTerm choices | Verify clipboard, tab management and foreground terminal app pass-through |
| Explorer → Yazi/Thunar | Review quick-access locations, sorting, extension/size display, file operations, clipboard and reveal behavior | Matching everyday file workflows |
| ShareX/Snipping Tool | Existing capture bindings and region recording; compare save preferences, annotation, pause/resume and finalization | Full screen, window, region, pause/resume and save; no data loss on recording stop |
| Hotkeys/AutoHotkey | Original script/mod intent; installed Hotkeys.ini and AHK scripts require user-supplied source if available | Map shortcuts without collisions or changing approved keyboard behavior |
| TimeTools | Current timer/stopwatch widgets; settings.ini and sessions.tsv missing from reported backup | Confirm original timings, state and session history behavior before migration; preserve existing approved controls |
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
| OBS | Recreate 16:10 (1920×1200, x264/MKV) and reported 16:9 profile (1820×1040, AMD/Hybrid MP4; dimensions are not exactly 16:9, confirm intent); 30 FPS, 6000 kbps video, 160 kbps audio, 48 kHz; adapt capture sources and AMD encoder to actual Linux hardware |
| GIMP | Review portable shortcuts, layouts, tools, brushes, filters and presets; import compatible settings |
| Shotcut | Selected replacement for DaVinci; Windows settings absent from report, review needed workflow manually |
| HandBrake | Fast 1080p30, H.264, RF 22, MP4; confirm matching preset |
| Parabolic / yt-dlp | Source app.db unreadable in report; review desired options rather than overwrite database blindly |
| MusicBee → MPD/rmpc | Preserve intended playback order, ReplayGain and disabled crossfade; evaluate equivalent EQ only if needed; inspect non-secret playlists/settings; approved Polybar popup stays compact |
| VLC → mpv | Translate relevant dark UI, playback/subtitle preferences and shortcuts; no Syncplay unless user revisits exclusion |
| Obsidian | Review non-secret global preferences and vault-local .obsidian settings if supplied; notes and vault data separately |
| SumatraPDF → Okular | Tabs, dark/inverted reading, fit-page preference, saved position; test conversion/viewing workflow |
| Office → LibreOffice | Already selected; templates/macros absent, only review if user needs them |
| Syncthing | Three source folders: Mine (send-only), Shared and Obsidian (send/receive); watch changes and periodic one-hour rescan; map Linux paths carefully before enabling; do not sync whole disk or overwrite/delete existing data; new identity/pairing manually |
| qBittorrent | Translate download paths, categories, network ports, RSS and watched folders; BT_backup absent, do not claim active sessions can be restored |
| VeraCrypt | Disable history and password caching; validate logout dismount; existing encrypted containers handled separately |
| 7-Zip / Xarchiver | Review compression level, header-encryption preference, extraction and file manager UX; verify actual archive behavior |
| Steam | Not currently required; review client and save migration only if user requests it; games and off-backup saves need separate handling |

## Previously approved exclusions / decisions

Keep DBeaver, Happ, Google Drive/rclone, FreeFileSync, DaVinci Resolve, LosslessCut, Syncplay and Microsoft Office out of the base configuration unless the user explicitly changes the decisions. Posting replaces Postman; review API collections only if needed. Edge, Windows ADK/WinPE, Windows drivers, Windbg/Procmon and Windows runtime libraries are not transplanted directly; review a Linux equivalent only when a specific workflow requires it. No automatic game installation. Windows Node version, original workspace count and shortcuts are not automatically restored in preference to approved NixOS choices.

## Source batches

1. First request: sanitized WSL dotfiles and sourced scripts, Oh My Posh themes, .gitconfig, clangd config, VS Code settings/keybindings/tasks/snippets/extensions list, cpp templates, selected PowerShell profile functions needed in Linux. No passwords, auth headers, tokens, private keys or histories.
2. Next: GlazeWM and non-secret PowerToys/Windhawk configuration / source (no executable binaries), Hotkeys/TimeTools settings if actually available, relevant WezTerm/Windows Terminal and desktop preferences.
3. Then: IDEA, Firefox, OBS, GIMP, HandBrake, MusicBee, VLC, Crow Translate, Syncthing, qBittorrent, VeraCrypt and archive settings selectively exported without credentials or personal content.

A separate private, sanitized source repository or batch archives provided by the user are preferable to mixing original backups into the declarative NixOS configuration. Inspect the inventory first and keep a record of every setting migrated, replaced, skipped, or needing clarification.

## Verification

- Evaluate against pinned flake inputs and inspect build plan.
- Run full build, then bootable VM test (the audit configuration is not a bootable host).
- Test keyboard shortcuts, desktop interactions, app workflows and persistence.
- Test physical hardware, audio outputs, two displays, brightness and capture devices separately.
- Update [implementation.md](implementation.md) and [audit.md](audit.md) with actual results. Do not mark rows complete merely because equivalent apps are installed.
