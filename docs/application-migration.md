# Application settings migration audit

This document maps the user-specific application settings found in the Windows backup to the approved NixOS applications. It is a migration source map, not a request to copy entire application profile directories and not proof that any setting has been implemented.

## Source inventory and handling rules

Source: [`eiwosq/windows-backups`](https://github.com/eiwosq/windows-backups), branch `main`, tree snapshot `d58fde39e09f8ad9379564d4cd93d030fe0343f7d` (2026-12-26 review). The repository tree contains 2,860 entries; `Apps/` contains 2,307 files across 28 application directories. Crow Translate settings are stored separately in `Registry/CrowTranslate.reg`.

The `Apps/` directory is a mixed backup: it contains portable preferences, Windows-specific paths and device references, profiles, application databases, caches, logs, histories, and other runtime state. Only reviewed preferences should be migrated. Do not copy whole profile directories or import registry files wholesale.

For every application, classify each setting as:
- **Port** — portable user preference that should be retained.
- **Adapt** — retain intent but translate paths, commands, devices, formats or platform-specific features.
- **Recreate** — rebuild manually in the Linux application because the original configuration embeds Windows-only device or plugin identifiers.
- **Exclude** — no longer needed or explicitly rejected.
- **Unavailable** — required user setting is not present in the backup and must be configured manually if needed.

Never migrate cookies, browser sessions, account credentials, API keys, access tokens, private keys, machine identifiers, Windows absolute paths, application caches, telemetry databases or temporary histories into the declarative repository. Keep mutable account data and secrets outside Git. No raw application profile is a Nix configuration input.

## Approved applications

### Development and coding

| Source | Relevant findings | Target migration |
| --- | --- | --- |
| VS Code `Apps/VSCode/User/settings.json` | User preferences include disabled automatic suggestions and parameter hints, compact layout, FiraCode without ligatures, no minimap, autosave, spell checking in English/Russian, Error Lens, indentation colors, Git blame, terminal profile, CMake/clangd, Java and Python settings, and editor behavior. | Port the portable preferences. Keep Linux Zsh as the integrated terminal; discard Windows PowerShell, Command Prompt, Git Bash and WSL paths/profiles. Keep Java 25/JDTLS and the installed Nix toolchain paths. Reconcile every setting against the current `home/vscode/settings.json`, which is a partial port: the Windows source is about 15 KB while the current Linux settings file is about 5.5 KB. Do not assume the current file contains every useful preference. |
| VS Code `keybindings.json` | 89 keybinding entries, including terminal copy/paste, editor navigation, window behavior, task invocation and WSL-specific reopen commands. | Review and port only useful bindings. Remove WSL/Windows actions, preserve relevant editor and terminal behavior, and resolve conflicts with Sway and Kitty. Do not copy all 89 entries blindly. |
| VS Code `tasks.json` | Maven verify/test, a Spotless task, and C/C++ create-build/build-active-file tasks. Some commands already have Linux variants, while others use `.cmd` or Windows paths. | Rebuild Linux tasks using project wrappers and tool names from PATH. Keep project-local Maven wrappers where present; do not assume a global compiler path such as `/usr/bin/g++`. Use the Nix-provided toolchain and current project folder. |
| VS Code `extensions.txt` | 42 listed extensions, including Java, Python, C/C++, CMake, Markdown, YAML/XML/TOML, spell-checking, Error Lens, Git Graph, Project Manager and draw.io. It also contains WSL/Dev Containers, SQLTools and AI-related extensions. | Curate rather than bulk-install. Keep extensions that support the approved languages and daily document/code workflows. Exclude Remote WSL; review Dev Containers and SQLTools against the deliberately minimal system and selected Docker/Posting tools. Verify marketplace availability and pinning strategy. The current Nix module declares only three extensions, so extension migration is incomplete. |
| `Apps/clangd/config.yaml` | Strict diagnostics for missing and unused includes. | Preserve both strict diagnostic settings in the native clangd configuration. |
| `Apps/Git/Home/.gitconfig` | Includes a non-secret Git path-quoting preference and user-specific identity/SSH configuration. | Preserve portable aliases and `quotePath = false` after reviewing the full alias set. Rebuild SSH identity handling for Linux. Do not copy the Windows executable path, private-key path, or personal identity values into the shared Nix configuration. |
| `Apps/Docker Desktop/CLI/daemon.json` | Build cache garbage collection is enabled with a 20 GB retention target; Docker experimental mode is disabled. | Retain these daemon preferences for the rootless Docker Engine if the pinned NixOS options support them. Do not import Docker Desktop state, contexts, buildx references or Windows-specific settings. |

### Internet and communication

| Source | Relevant findings | Target migration |
| --- | --- | --- |
| Firefox `SafePrefs.js` | Standard content blocking, compact density, bookmarks toolbar visible, download button kept visible, and new-tab top-site/widgets disabled. | Reapply these interface preferences in a clean Linux profile. Do not copy the full Windows Firefox profiles, extension state, container IDs, cookies, handlers or session database. Recreate containers manually only if they are still needed. Install Bitwarden and other browser extensions deliberately. |
| Crow Translate `Registry/CrowTranslate.reg` | The exported settings include a visible tray icon, start-minimized behavior, UI locale, global selection/speech/OCR shortcuts, translation and OCR behavior, source/target auto-detection, a selected translation engine and a custom Mozhi instance. | Recreate the settings in Crow Translate's native Qt settings format; do not import the Windows registry file. Preserve the tray/startup behavior, useful shortcuts, OCR options and translation preferences where supported. Validate shortcut conflicts with Sway and the availability of the custom service. The font in the backup is Segoe UI; use the system font and Stylix palette on NixOS instead. |
| Telegram Desktop, Chrome, AmneziaVPN | No portable per-application settings directory was found in `Apps/`. | Install the approved packages and configure accounts, browser profiles, VPN connections and extensions manually. Keep credentials and mutable profiles outside Git. |
| KDE Connect / Phone Link | Phone Link data is not a transferable KDE Connect profile. | Install KDE Connect and pair the Android device manually. Recreate trust and device integration on the target network; do not import Windows pairing state. |

### Multimedia and capture

| Source | Relevant findings | Target migration |
| --- | --- | --- |
| MusicBee `MusicBee3Settings.ini` | Shuffle is enabled; repeat has a stored numeric mode that still needs semantic verification; ReplayGain is enabled (type value 2); crossfade is disabled; the equalizer is disabled. The backup also contains stock EQ presets and Windows plugins. | Map playback behavior to MPD/rmpc and supported ReplayGain handling. Keep crossfade disabled and do not enable EQ by default. Verify the exact meaning of the stored repeat-mode value before choosing MPD repeat/random behavior. Do not migrate MusicBee plugins or Windows library/cache paths. |
| OBS Studio `basic/profiles` and `basic/scenes` | Two profiles are present (16:10 and 16:9). The saved output preferences include MKV / hybrid MP4, 6000 kbps video, 160 kbps audio, x264 / AMD encoder selection and a veryfast preset. Scene collections contain display/window capture, microphone/camera/audio-output sources, text elements, and named nested scenes for screen, application, webcam and away states. | Preserve the useful profile names, quality intent and scene structure, but recreate sources on Linux. Replace Windows monitor IDs, WASAPI, DirectShow, GDI+ and window selectors with verified Wayland/PipeWire/V4L2 equivalents. Choose the encoder only after identifying the actual GPU. The advanced OBS workflow remains separate from the quick `slurp + wf-recorder` region recorder. |
| ShareX `HotkeysConfig.json` and `ApplicationConfig.json` | The backup includes screen, window and region capture actions, region recording, and uploader destination settings. | Retain only the approved local screenshot/annotation/recording workflows and their new Sway shortcuts. Do not import uploader destinations, cloud credentials or automatic upload actions. The approved Wayland recorder uses `slurp`, `wf-recorder` and FFmpeg; OBS remains independent. |
| Twinkle Tray `settings.json` and `known-displays.json` | Three Windows display records are present. Source preferences include startup brightness restore, a 10% hotkey step and 2% scroll adjustment. | Preserve the intent of per-monitor brightness control, but use the already approved NixOS interaction and 5% adjustment step. Do not copy Windows monitor IDs, EDID paths or brightness levels. Discover actual outputs and DDC support on the physical workstation before mapping controls. |
| VLC `vlc-qt-interface.ini` | The captured file mainly stores toolbar layout, window geometry, playlist/status-bar visibility and Windows recent file paths. | VLC is replaced by mpv. No valuable codec/playback preference was found in this UI-only export. Configure mpv from the approved Linux baseline; do not import recent file paths or Qt window geometry. |
| Parabolic `app.db` | Only a binary SQLite database was found; it was not treated as a portable preferences export. | Start with the approved default Parabolic configuration. Recreate user preferences manually after first launch; do not copy the opaque database or download history. |
| GIMP `Apps/GIMP/3.0/` | GIMP 3 configuration includes tool defaults and a 42 KB shortcut file. Four explicit custom shortcuts were found: zoom 2:1, 1:16, 1:4 and 1:8. The captured `theme.css` refers to Windows installation paths. | Preserve the four zoom shortcuts and review portable tool defaults. Recreate the theme through Stylix/system theme integration; do not copy the Windows CSS, plug-in binaries or absolute paths. |
| HandBrake | Windows presets and settings exist, including Fast 1080p30. | **Exclude.** The user explicitly rejected HandBrake. Do not install it or migrate its presets. FFmpeg remains required for recording, previews and multimedia support. |

### Documents and knowledge management

| Source | Relevant findings | Target migration |
| --- | --- | --- |
| SumatraPDF `SumatraPDF-settings.txt` | Dark interface, inverted PDF page colors, fit-page default zoom, tabs enabled, per-document reading state remembered, session restore disabled, and prevent-sleep in fullscreen enabled. | Map to Okular's dark UI, page color inversion, fit-page behavior, tabs and per-document state. Preserve the decision not to restore the previous Windows session. Do not copy the Windows recent-file list or old absolute paths. Verify actual inversion behavior in Okular. |
| Obsidian `Apps/Obsidian/Global/` | Global appearance is dark with a custom accent/background palette; spell checking lists en-US. Plugin script files exist for OA file hiding, Cmdr, Custom Sort, Charts, Hotkeys for Specific Files, Linter, Quick Date Picker and QuickAdd. The global vault path points to a Windows location. | Retain dark appearance and spelling preference, while matching the system One Dark palette where supported. Review and reinstall desired community plugins through Obsidian rather than copying compiled plugin scripts blindly. The actual vault content and vault-local `.obsidian` settings are not present as a complete portable vault under this app export; keep the vault data separate and map its Linux path through Syncthing after checking the real folder. |
| LibreOffice, Qalculate | No corresponding portable application settings export was found in `Apps/`. | Use the approved package baseline and configure manually. Do not infer undocumented templates or preferences. |

### Storage and downloads

| Source | Relevant findings | Target migration |
| --- | --- | --- |
| Syncthing `SafeSettings.json` | Three folder policies are defined: **Mine** is send-only; **Shared** and **Obsidian** are send/receive. All use a 3600-second rescan interval, filesystem watching and a 10-second watcher delay. | Preserve these synchronization policies. Create fresh folder/device identities and pair manually. Map the actual Linux folder paths only after checking where the data will live. Never copy Windows paths, folder IDs, device IDs or the complete Syncthing database. Sync is not backup. |
| VeraCrypt `Configuration.xml` | Volume history is disabled; cache is wiped on automatic dismount; dismount on logoff and forced automatic dismount are enabled. | Preserve the security intent where the Linux build supports equivalent behavior. Verify logout dismount and cache wiping on the actual package; do not import unrelated device/hotkey state. |
| qBittorrent `qBittorrent.ini`, `categories.json`, RSS and watched-folder exports | A small GUI settings file exists. Categories, RSS feeds and watched folders are empty in the supplied exports; no portable torrent session/BT backup was found in this app directory. | Start with a clean qBittorrent profile and the standard Linux download location. Do not import Windows save paths, network port values, UI geometry or nonexistent torrent/session state. |
| 7-Zip / archive workflow | No portable archive GUI settings are needed for the approved design. | Use Yazi's native 7-Zip extraction integration and `ouch` for archive preview/compression. Xarchiver is excluded. |

### Window manager, terminal and launcher

| Source | Relevant findings | Target migration |
| --- | --- | --- |
| GlazeWM `config.yaml` | Contains workspace behavior, focus policy, cursor behavior, app/window rules, startup commands and non-zero gaps. | Use it as a source of behavioral requirements, not as a direct config translation. Approved Sway workspace order, zero gaps, Alt+F3 being unbound and explicit floating rules supersede conflicting Windows settings. Application assignments remain deferred until reviewed. |
| Windows Terminal `settings.json` and previous WezTerm config | Includes the Atom One Dark colors, FiraCode Nerd Font Mono, control-character actions and terminal interaction preferences. | Recreate the approved appearance and behavior in Kitty's native config. Do not port Windows profiles, shell paths or WezTerm Lua. |
| PowerToys | Per-feature configuration exists for Always on Top, Color Picker, FancyZones, Find My Mouse, PowerToys Run and other utilities. | Treat as a backlog of possible workflows only. Port only functionality already approved for Sway, Waybar, Yazi or Vicinae. Do not enable every PowerToys feature by default or recreate Windows hotkeys that conflict with the agreed bindings. |

## Explicitly excluded source applications

The source backup also includes DBeaver, DaVinci Resolve, FreeFileSync, IntelliJ IDEA, HandBrake and other applications that are not part of the approved base system. Their settings are historical source data only. Do not install or migrate them unless the user explicitly reopens the decision.

## Gaps in the current Nix files

The current Nix files are still largely the earlier X11 prototype. In particular:
- `home/editor.nix` contains only three packaged extensions and the current Linux VS Code settings are a partial port; the source extension list, tasks and keybindings still need curation.
- `home/internet.nix` installs Crow Translate, but the exported Crow preferences and Qt/One Dark integration have not been configured.
- `home/media.nix` does not recreate the OBS profiles/scenes or MusicBee playback preferences, still includes the now-excluded HandBrake package, and still contains X11 screenshot tooling.
- `home/documents.nix` installs Obsidian and Okular, but does not yet map the observed Obsidian and SumatraPDF preferences.
- `home/storage.nix` enables Syncthing but does not encode the three reviewed folder policies; it still references Xarchiver.
- `modules/development.nix` enables rootless Docker but does not yet encode the reviewed 20 GB build-cache retention preference.
- The Sway/Waybar/Kitty/Yazi target modules are not implemented, so GlazeWM, Windows Terminal, Twinkle Tray and ShareX behaviors remain source references only.

## Required order for application migration

Before implementing or replacing an application's Nix module:
1. Read its relevant source export from `windows-backups`.
2. Extract user-visible preferences and classify each as port/adapt/recreate/exclude/unavailable.
3. Check the currently approved target requirements; later explicit decisions override Windows settings.
4. Recreate only portable and safe preferences in the Linux-native format. Keep account state, secrets and mutable application data outside Git.
5. Verify the resulting application behavior and record the result separately from Nix evaluation/build success.

This audit does not authorize copying any raw source profile into the Nix repository. Hardware-specific settings, account logins, device pairing and filesystem paths must be completed on the physical Linux machine.
