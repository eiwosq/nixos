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
| VS Code `tasks.json` | Maven verify/test, a Spotless task, and C/C++ create-build/build-active-file tasks. Some commands already have Linux variants, while others use `.cmd` or Windows paths. | Keep Linux C/C++ tasks and Maven verify/test using project wrappers and tool names from PATH. The Spotless task is intentionally omitted from the final target. Do not assume a global compiler path such as `/usr/bin/g++`; use the Nix-provided toolchain. |
| VS Code `extensions.txt` | 42 listed extensions, including Java, Python, C/C++, CMake, Markdown, YAML/XML/TOML, spell-checking, Error Lens, Git Graph, Project Manager and draw.io. It also contains WSL/Dev Containers, SQLTools and AI-related extensions. | Curate rather than bulk-install. Keep extensions that support the approved languages and daily document/code workflows. Exclude Remote WSL; review Dev Containers and SQLTools against the deliberately minimal system and selected Docker/Posting tools. Verify marketplace availability and pinning strategy. The current Nix module now contains the final curated set of 33 extensions; see the final decision record below. |
| `Apps/clangd/config.yaml` | Strict diagnostics for missing and unused includes. | Preserve both strict diagnostic settings in the native clangd configuration. |
| `Apps/Git/Home/.gitconfig` | Includes `quotePath = false`, GitHub SSH-over-443 URL rewrite, and a `git key` alias switching global Git name/email and SSH key among named identities. | The Linux `git key` manager is installed declaratively with `add/list/use/status/remove` and the compatible `git key <profile>` shorthand. Profiles live under XDG config as mutable user data. Keep private SSH key contents outside Nix/Git. |
| `Apps/Docker Desktop/CLI/daemon.json` | Build cache garbage collection is enabled with a 20 GB retention target; Docker experimental mode is disabled. | Migrated to `virtualisation.docker.rootless.daemon.settings`: BuildKit GC enabled with `defaultKeepStorage = "20GB"`, and `experimental = false`. No Docker Desktop contexts, buildx state or Windows-specific paths are imported. |

### Internet and communication

| Source | Relevant findings | Target migration |
| --- | --- | --- |
| Firefox `SafePrefs.js` | Standard content blocking, compact density (`browser.uidensity=1`), visible downloads button, disabled new-tab Top Sites/widgets, and `browser.uiCustomization.state` with navigation-bar and tab-bar placement. The exported state contains extension action IDs and Windows-specific preferences. | Home Manager creates a clean secondary Firefox profile, applies the compact density and portable preferences, and imports the navigation/tab toolbar layout. The bookmarks toolbar is deliberately left untouched. Extension IDs are retained as placement slots only; install extensions manually. Exclude `PersonalToolbar`, `browser.toolbars.bookmarks.visibility`, `browser.tabs.inTitlebar`, window geometry, profile/session data and container identities. Add session restore, download-location prompt, disabled built-in password-save prompt, Stylix Atom One Dark theme and history-only cleanup on exit. Mozilla documents that clearing browsing/download history on shutdown can prevent automatic session restore; both requested settings are declared pending runtime verification. |
| Crow Translate `Registry/CrowTranslate.reg` | The exported settings include a visible tray icon, start-minimized behavior, UI locale, global selection/speech/OCR shortcuts, translation and OCR behavior, source/target auto-detection, a selected translation engine and a custom Mozhi instance. | Recreate the settings in Crow Translate's native Qt settings format; do not import the Windows registry file. Preserve the tray/startup behavior, useful shortcuts, OCR options and translation preferences where supported. Validate shortcut conflicts with Sway and the availability of the custom service. The font in the backup is Segoe UI; use the system font and Stylix palette on NixOS instead. |
| Telegram Desktop, Chrome | No portable per-application settings directory was found in `Apps/`. | Keep the approved packages. Configure accounts, browser profiles and extensions manually; no settings migration is needed. Keep credentials and mutable profiles outside Git. |
| AmneziaVPN | No portable per-application settings need to be migrated. | Keep the approved package installed; skip settings migration and manual profile/credential transfer. |
| KDE Connect / Phone Link | Phone Link data is not a transferable KDE Connect profile. KDE Connect is already enabled through Home Manager (`home/connect.nix`) with its indicator. | No settings transfer. Keep the existing service and indicator; pair the Android device manually and recreate trust. Do not import Windows pairing state. The NixOS firewall is enabled but currently does not allow KDE Connect's TCP/UDP port range; review this against the trusted LAN interface on the physical workstation before opening it. |
| Google Drive | No account credentials or OAuth data are migrated from Windows. The user approved normal-folder access from Yazi. | `rclone mount` + FUSE is integrated at `~/Data/Local/Google Drive` as a Home Manager user service. Create a personal OAuth client and the `gdrive:` remote on the actual machine. Keep tokens and cache outside Git/Nix Store. This is a remote filesystem, not a full offline mirror. Per-file Yazi indicators are deferred. |

### Multimedia and capture

| Source | Relevant findings | Target migration |
| --- | --- | --- |
| MusicBee `MusicBee3Settings.ini` | Shuffle random by track is enabled; repeat-all is enabled; album ReplayGain is enabled; crossfade/EQ/DSP are disabled. Startup is configured to do nothing and not resume the previous position. Stream normalization is enabled; a 500 ms fade-in is configured. Global shortcuts are Ctrl+Alt+Left/Down/Right. | MPD now gets random/repeat-all, album ReplayGain, crossfade off, startup paused and current track reset to its beginning. The exact global hotkeys are documented for the future Sway module; they are not yet active because that module does not exist. MPD's stream normalization is not enabled because its implementation is global and restricted to 16-bit PCM, unlike MusicBee's stream-only setting. There is no direct MPD equivalent for the fade-in. Recreate MusicBee-local UI shortcuts in rmpc only where useful. Do not migrate plugins, device volume, database, Windows paths or removable-device definitions. |
| OBS Studio `basic/profiles`, `basic/scenes`, `global.ini`, `user.ini` | Two profiles: 16:10 at 1920×1200/30 FPS with MKV, and 16:9 at 1920×1080/30 FPS with Hybrid MP4. Both use 6000 kbps video, 160 kbps AAC, stereo 48 kHz and `veryfast`; the scene collections contain one and five scenes respectively. The source has no assigned OBS global hotkeys. | Migrated both profiles and both scene collections. Preserve scene names/transforms/text; map capture sources to PipeWire portal, PulseAudio-compatible PipeWire sources, V4L2 and FreeType 2. Use x264 in both profiles because the old AMD encoder is hardware-specific and target GPU is not selected. New hotkeys: Ctrl+Shift+F9 start/stop recording and Ctrl+Shift+F10 pause/unpause. Save under `~/Videos/Recordings`. Windows monitor/window/camera IDs, geometry, WASAPI/DirectShow/GDI+ backends, service credentials and inactive Windows-only modules are excluded. |
| ShareX `HotkeysConfig.json` and `ApplicationConfig.json` | The backup includes screen, window and region capture actions, region recording, and uploader destination settings. | Retain only the approved local screenshot/annotation/recording workflows and their new Sway shortcuts. Do not import uploader destinations, cloud credentials or automatic upload actions. The approved Wayland recorder uses `slurp`, `wf-recorder` and FFmpeg; OBS remains independent. |
| Twinkle Tray `settings.json` and `known-displays.json` | Three Windows display records are present. Source preferences include startup brightness restore, a 10% hotkey step and 2% scroll adjustment. | Preserve the intent of per-monitor brightness control, but use the already approved NixOS interaction and 5% adjustment step. Do not copy Windows monitor IDs, EDID paths or brightness levels. Discover actual outputs and DDC support on the physical workstation before mapping controls. |
| VLC `vlc-qt-interface.ini` | The captured file mainly stores toolbar layout, window geometry, playlist/status-bar visibility and Windows recent file paths. | VLC is replaced by mpv. No valuable codec/playback preference was found in this UI-only export. Configure mpv from the approved Linux baseline; do not import recent file paths or Qt window geometry. |
| Parabolic `app.db` | Only an opaque 470 KB binary database was found. Its header does not identify a plain SQLite database, and the export contains no separate text preferences file. | Do not import the database: its contents cannot be safely separated into portable preferences versus runtime/download state. Install Parabolic with a clean Linux profile and configure any desired preferences after first launch. |
| GIMP `Apps/GIMP/3.0/` | GIMP 3 configuration includes four active custom zoom shortcuts and portable fill/stroke defaults. The captured `theme.css` refers to Windows installation paths. | Migrated the four zoom shortcuts and portable fill/stroke options into writable first-run seeds under `home/gimp/`. Home Manager seeds the stable GIMP 3.x config directory `~/.config/GIMP/3.0`; GIMP owns the files after first launch. Do not copy Windows CSS, plug-in paths, DPI/window geometry, named resource selections or plug-in binaries. |
| HandBrake | Windows presets and settings exist, including Fast 1080p30. | **Exclude.** The user explicitly rejected HandBrake. Do not install it or migrate its presets. FFmpeg remains required for recording, previews and multimedia support. |

### Documents and knowledge management

| Source | Relevant findings | Target migration |
| --- | --- | --- |
| SumatraPDF `SumatraPDF-settings.txt` | Dark interface, inverted PDF page colors, fit-page default zoom, tabs enabled, per-document reading state remembered, session restore disabled, and prevent-sleep in fullscreen enabled. | Migrated the portable preferences into `home/okular/okularpartrc`: invert page colors, fit-page default zoom, open new files in tabs, and continue from the last viewed page per document. Dark application chrome follows the shared Qt/One Dark theme. Do not copy Windows file history, window geometry or document-specific page positions. Okular has no direct equivalent for SumatraPDF's fullscreen prevent-sleep preference; full-session restore behavior is left at the Linux application's default. |
| Obsidian `Apps/Obsidian/Global/` | Global appearance is dark with a custom accent/background palette; spell checking lists en-US. Eight community-plugin script folders are present, but only compiled `main.js` files are included. The global vault path points to `D:\Obsidian`. | Migrated the portable global spell-check preference (`en-US`) into `home/obsidian/Preferences`. The Linux vault destination is now confirmed as `~/Data/Notes` (the Syncthing `notes` share). The legacy purple accent is superseded by the approved Atom One Dark palette. Do not copy the old vault ID/path, per-vault window geometry, IndexedDB, cookies or compiled plugin scripts. Vault contents, full `.obsidian` settings, plugin manifests and plugin data are absent from the export. After the real vault is safely placed at the Linux destination, open the existing folder with **Open folder as vault**, review local settings on a copy, and reinstall desired plugins through Obsidian. |
| LibreOffice, Qalculate | No corresponding portable application settings export was found in `Apps/`. | No settings migration is requested. Keep LibreOffice at its defaults; Qalculate is left at defaults because it has not previously been used. No additional configuration is planned. |

### Storage and downloads

| Source | Relevant findings | Target migration |
| --- | --- | --- |
| Syncthing `SafeSettings.json` | Three folder policies are defined: **Mine** is send-only; **Shared** and **Obsidian** are send/receive. All use a 3600-second rescan interval, filesystem watching and a 10-second watcher delay. | Preserve these synchronization policies. Create fresh folder/device identities and pair manually. Map the actual Linux folder paths only after checking where the data will live. Never copy Windows paths, folder IDs, device IDs or the complete Syncthing database. Sync is not backup. |
| VeraCrypt `Configuration.xml` | The Windows export contains volume-history and dismount/cache preferences. | No settings migration is requested. Install VeraCrypt and leave its Linux configuration at defaults; do not migrate containers, passwords or Windows device state. |
| qBittorrent `qBittorrent.ini`, `categories.json`, RSS and watched-folder exports | A small GUI settings file exists. Categories, RSS feeds and watched folders are empty in the supplied exports; no portable torrent session/BT backup was found in this app directory. | No settings migration is requested. Install qBittorrent and leave the Linux profile at its defaults; do not import Windows paths, network port values, UI geometry or torrent/session state. |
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

Application settings migrated so far are first-run seeds, not read-only links: the application may update its own configuration after launch.

- `home/editor.nix` and `home/vscode/` contain the curated VS Code extension set and migrated settings/tasks/keybindings. The final editor workflow still needs to be checked in the target Linux session.
- `home/internet.nix` seeds Crow Translate preferences and English/Russian Tesseract data; its global shortcuts are intentionally deferred to Sway, and its Qt/One Dark appearance still depends on the shared Stylix integration.
- `home/media.nix` seeds the GIMP zoom shortcuts and portable fill/stroke defaults, MusicBee playback behavior in MPD, and both OBS profiles/scenes. Sway hotkeys, rmpc-local MusicBee shortcuts, OBS portal/device selection and runtime capture tests remain pending. The current module still contains legacy HandBrake and X11 screenshot tooling that must be removed during the desktop migration.
- `home/documents.nix` seeds Okular's inverted page colors, fit-page zoom, tabs and per-document reading position, plus Obsidian's global `en-US` spell-check preference. Obsidian's vault-specific theme and plugin installation remain pending because the backup does not contain the vault and its full `.obsidian` settings.
- `home/storage.nix` enables Syncthing but does not yet declare the three folder policies. Their Linux paths and fresh folder/device identities must be established before enabling those folders; the module also still references the excluded Xarchiver.
- `modules/development.nix` now applies the reviewed 20 GB BuildKit cache limit to the rootless daemon. Docker build/GC behavior still needs runtime verification.
- The Sway/Waybar/Kitty/Yazi target modules are not implemented, so GlazeWM, Windows Terminal, Twinkle Tray and ShareX behaviors remain source references only.

## Required order for application migration

Before implementing or replacing an application's Nix module:
1. Read its relevant source export from `windows-backups`.
2. Extract user-visible preferences and classify each as port/adapt/recreate/exclude/unavailable.
3. Check the currently approved target requirements; later explicit decisions override Windows settings.
4. Recreate only portable and safe preferences in the Linux-native format. Keep account state, secrets and mutable application data outside Git.
5. Verify the resulting application behavior and record the result separately from Nix evaluation/build success.

This audit does not authorize copying any raw source profile into the Nix repository. Hardware-specific settings, account logins, device pairing and filesystem paths must be completed on the physical Linux machine.


## Full `Apps/` directory disposition

The source tree contains 28 application directories. This inventory records an explicit outcome for every one; a directory's presence in the backup is not an instruction to install that Windows application.

| Backup directory | Disposition | Reviewed result |
| --- | --- | --- |
| DBeaver | Exclude | The app is not in the approved base set. Its single global settings export is not migrated. |
| DaVinci Resolve | Exclude | Shotcut was selected instead. Do not install Resolve or import its Windows Fairlight/device/editor state. |
| Docker Desktop | Adapt | Keep the 20 GB builder cache-GC target and experimental=false preference from `CLI/daemon.json`. Discard Desktop contexts, buildx cache/refs and Windows-specific daemon data. |
| Firefox | Adapt | Port selected safe UI preferences from `SafePrefs.js`. Profiles contain six container identities and handlers tied to existing extensions/services; recreate only when needed, not by copying the profile. |
| FreeFileSync | Exclude | Syncthing is the approved synchronization tool. Do not install FreeFileSync or copy its last-run jobs. |
| GIMP | Adapt | Review portable tool defaults and the four explicit zoom shortcuts; do not copy Windows theme CSS, device state or plug-in binaries. |
| Git | Adapt | Preserve `core.quotePath = false` and review aliases. SSH command in the source is Windows-specific; no usable portable aliases were found in the exported file. |
| GlazeWM | Replace | Use as behavioral source for Sway only. Preserve only already approved behavior; workspace assignments and application rules remain deferred. |
| HandBrake | Exclude | Explicitly rejected. Its 1080p30 Fast preset is not migrated. |
| IntelliJ IDEA | Exclude | VS Code is the only graphical editor. Do not install IDEA or import its keymap/UI/runtime settings. The IDE's code-style XML may be consulted later only if a concrete Java formatter preference is missing from VS Code. |
| MusicBee | Replace | Transfer to MPD/rmpc: random on, repeat-all on, ReplayGain album mode, crossfade off and EQ off. Initialize shuffle/repeat/crossfade once; MPD state then persists user changes. |
| OBS Studio | Adapt | Both profiles and scene collections are now migrated to Linux-native seed files. Replace capture sources with PipeWire/Pulse/V4L2/FreeType and use x264 until the target GPU is known; verify portal/device selection on the physical Sway system. |
| Obsidian | Adapt | Retain dark appearance and English spell checking; review eight present plugin scripts. Vault path, session, browser storage and plugin state are not portable exports. |
| Parabolic | Recreate | Only an opaque `app.db` is supplied; do not import it. Configure the approved downloader after first launch. |
| Phone Link | Replace | KDE Connect is the selected Linux/Android integration. Pair the device manually. |
| PowerToys | Baseline mappings only | PowerToys Run/Explorer helpers/PowerDisplay are represented by Vicinae/Yazi/Waybar. The user explicitly rejected all other uncovered functions; do not add analogues or import the Windows PowerToys profile. |
| ShareX | Replace | Retain local screen/window/region capture behavior only. Uploaders and cloud destinations are not migrated. |
| Snipping Tool | Unavailable | Its settings are opaque binary data; ShareX provides the reviewed workflow source. No import. |
| Steam | Not approved | The directory includes runtime data, game-specific saves and account-scoped state. No Steam client or game data is added to the base NixOS configuration. |
| SumatraPDF | Replace | Transfer the dark UI, inverse page colors, tabs, fit-page zoom and per-document reading state to Okular. Do not copy file history/positions tied to Windows paths. |
| Syncthing | Adapt | Preserve the three folder policies, watcher setting and 3600-second rescan interval. Create new device/folder IDs and Linux paths manually. |
| Twinkle Tray | Replace | Port the per-monitor brightness workflow to Waybar. The three captured display records are Windows hardware state; do not reuse IDs, brightness levels or EDID bindings. Preserve the intent of step adjustments, but the approved Sway/Waybar step is 5%, not the old 2%/10%. |
| VLC | Replace | mpv is the selected player. `vlc-qt-interface.ini` is mostly geometry/toolbar/recent-file state; the exported `vlcrc` has no meaningful uncommented playback overrides. The Syncplay Lua extension is excluded. |
| VS Code | Migrate | The source preferences, tasks, keybindings and extension list have now been curated into the Nix module; details below. |
| VeraCrypt | Package only | No settings or encrypted-container migration; leave application defaults unchanged. |
| Windows Terminal | Replace | Kitty is the approved terminal. Retain the One Dark palette/FiraCode intent; recreate interactions in native Kitty syntax, not Windows Terminal JSON. |
| clangd | Port | Preserve strict missing/unused include diagnostics. VS Code uses the pinned clangd package path. |
| qBittorrent | Package only | No application-specific settings migration; leave the Linux profile at defaults. |

### Additional findings by application

#### PowerToys

The exported settings show ten enabled modules. The retained mappings are:
- PowerToys Run → Vicinae (Super+Space).
- File Explorer helpers → Yazi.
- PowerDisplay → Waybar brightness controls.

The user explicitly rejected the remaining uncovered functions: Always on Top, Color Picker, File Locksmith, Find My Mouse, Image Resizer, Measure Tool and PowerRename. Do not implement equivalents, add packages or create shortcuts for them. FancyZones, Workspaces and Keyboard Manager were disabled in the source and remain excluded.

#### ShareX

Five hotkey records exist: Print Screen for full-screen capture, Alt+Print Screen for active-window capture, Win+Shift+E for rectangular capture with a save dialog, and Win+Shift+X for screen recording; a GIF recorder entry has no assigned key. The first two copy and save the captured image; region capture opens the save flow. Preserve only the already approved local workflows, whose final Sway bindings take precedence over the Windows shortcut combinations. Do not import uploader configuration, cloud services, API credentials or automatic upload destinations.

#### GIMP

The exported `shortcutsrc` contains exactly four active custom actions (the remaining action lines are comments documenting stock actions). These are now migrated into `home/gimp/shortcutsrc`:

- `view-zoom-2-1` → `2`.
- `view-zoom-1-16` → `Shift+Keypad 5`.
- `view-zoom-1-4` → `Shift+Keypad 3`.
- `view-zoom-1-8` → `Shift+Keypad 4`.

The portable `fill-options` and `stroke-options` blocks from `gimprc` are curated into `home/gimp/gimprc`: foreground solid fill with antialiasing and no feather; foreground solid stroke, antialiasing, 6 px line width, butt caps and miter joins. Windows plug-in paths, version/update timestamps and monitor DPI are excluded.

The context export selects the `z Pepper` brush, `Pressure Size` dynamics, `Pine` pattern, and other named resources, but no matching brush/dynamics/pattern asset files are present in the backup; those selections are therefore not seeded. Crop-tool aspect ratio and session/window geometry are treated as last-used or machine-specific state. The dark `theme.css` imports CSS from Windows installation directories and is not portable; use the shared One Dark system appearance instead.

Home Manager seeds `shortcutsrc` and `gimprc` only when absent, so GIMP can update them normally after launch. GIMP 3.x uses the stable `~/.config/GIMP/3.0` user-configuration directory; the activation script targets that schema directory rather than deriving it from the package's patch/minor version.

#### Okular (migrated from SumatraPDF)

The portable SumatraPDF reading preferences are seeded in `home/okular/okularpartrc`:

- `[Document] ChangeColors=true` and `RenderMode=Inverted` reproduce the inverted PDF page colors.
- `[Zoom] ZoomMode=2` selects the Fit Page default for documents without saved state.
- `[General] ShellOpenFileInTabs=true` opens newly opened documents in tabs.
- `[Core General] ContinueFromLastViewedPage=true` remembers the last page per document.
- `Shift+I` toggles the `color_mode_inverted` action in Okular's own XMLGUI action collection. The package is patched at build time; this is an application-local shortcut, not a compositor/global binding. Because the initial config selects `RenderMode=Inverted`, the same key switches between inverted and normal colors.

The Okular handbook documents its invert-colors mode and default zoom behavior: https://docs.kde.org/stable_kf6/en/okular/okular/configaccessibility.html and https://docs.kde.org/stable_kf6/en/okular/okular/configgeneral.html. The application is seeded only when `okularpartrc` does not exist, so later UI changes remain writable. The old SumatraPDF recent-file list, Windows file paths, window geometry and saved page positions are excluded. There is no direct migrated equivalent for its fullscreen prevent-sleep preference or whole-session restore flag.

#### Obsidian

The export contains three distinct kinds of state:

- The global `Preferences` file includes `spellcheck.dictionaries=["en-US"]`; this portable part is seeded into `~/.config/obsidian/Preferences` by Home Manager, only when the file is absent. Other Chromium host zoom/partition state is omitted.
- The per-vault appearance record selects dark mode and a purple accent. Keep the dark appearance, but use the shared Atom One Dark palette instead of the old colors. This record is keyed by a Windows vault ID and includes Windows window geometry, so it is not copied.
- Eight community-plugin script folders are present: OA File Hider, Cmdr, Custom Sort, Charts, Hotkeys for Specific Files, Linter, Quick Date Picker and QuickAdd. The backup contains compiled `main.js` files but not a complete vault-local `.obsidian` directory with plugin manifests and data. Reinstall desired plugins through Obsidian after the actual Linux vault is selected; do not copy these compiled scripts directly.

The only registered Windows vault points to `D:\Obsidian`. Its contents and full `.obsidian` settings are not part of this export. The approved Linux destination is now `~/Data/Notes`, matching the Syncthing `notes` share. Do not reuse the Windows vault ID or create a new empty vault in place of the source data. Once the real notes are safely copied/recovered to the Linux destination, use Obsidian's **Manage Vaults → Open folder as vault** action. The eight exported community plugins contain only compiled `main.js` files; their manifests and data are missing, so desired plugins must be reinstalled through Obsidian.

#### VLC / mpv

The UI export mainly contains window geometry, toolbar arrangement, playlist visibility and recent media paths. The main `vlcrc` contains only commented defaults in the inspected playback/subtitle/interface areas. It does not provide active subtitle, audio or playback overrides worth transferring. The old Syncplay Lua interface is excluded, matching the approved no-Syncplay decision.

#### Firefox

The reviewed `SafePrefs.js` contains six portable UI preferences, now managed by Home Manager in the declarative `default` profile:
- `browser.contentblocking.category = "standard"` — standard content blocking.
- `browser.download.autohideButton = false` — keep the Downloads button visible.
- `browser.newtabpage.activity-stream.feeds.topsites = false` — hide Top Sites.
- `browser.newtabpage.activity-stream.widgets.enabled = false` — disable new-tab widgets.
- `browser.toolbars.bookmarks.visibility = "always"` — always show the bookmarks toolbar.
- `browser.uidensity = 1` — compact density.

The Windows titlebar preference `browser.tabs.inTitlebar=1` remains excluded because it describes Windows frame integration. The `browser.uiCustomization.state` JSON is migrated selectively: navigation-bar and tab-toolbar placements are retained, but `PersonalToolbar` and the bookmarks-toolbar visibility preference are omitted as requested. Window geometry from `xulstore.json`, profile/session data and the six Firefox container identities are not imported. Extension action IDs are kept as toolbar placement slots only; the extensions themselves are not installed by Nix. If Firefox discards a slot for an extension that is not installed yet, recreate the order after manually installing that extension.

Home Manager owns Firefox profile registration and writes its declared preferences through the generated `user.js`. The profile is a clean Linux profile under the XDG configuration directory; no Windows cookies, bookmarks, passwords, history, download records, handlers or session state are copied. Bitwarden remains a manually installed extension in both Chrome and Firefox. The history-cleanup preferences are explicitly disabled because Mozilla's current session-restore guidance requires browsing/download history to remain available for previous tabs to reopen. Firefox therefore does not automatically clear history on exit.

Chrome's RestoreOnStartup policy has a similar documented interaction: choosing to restore the last session disables settings that perform actions on exit, including clear-browsing-data-on-exit. The NixOS policy set therefore preserves session restore and does not configure exit-time history cleanup in Chrome either.

#### Parabolic

The backup contains only `Apps/Parabolic/app.db` (approximately 470 KB). It is an opaque binary database and does not expose a standard SQLite header; there is no separate portable text preferences export. Do not copy this database into the Linux profile because its application/runtime state cannot be safely separated from transferable preferences. Install Parabolic with a clean profile and configure any desired options after first launch.

#### qBittorrent

The source export has an empty categories object, empty RSS feeds and empty watched-folder list. Queueing is disabled. A fixed incoming port and Windows save-path history are present, but no settings are being migrated; the Linux application is left at its defaults. No completed torrent session or portable content path map is supplied.

#### Crow Translate

The registry export is outside `Apps/`. It records tray visibility, start-minimized, source/target auto-detection, OCR line-break conversion and magnifier disabled. The translation popup timeout is 3 seconds; the saved popup geometry is 260×200. Global shortcuts are enabled:
- Ctrl+Alt+E — translate selection.
- Ctrl+Alt+S — speak selection.
- Ctrl+Alt+F — speak translated selection.
- Ctrl+Alt+G — stop speech and toggle playback (the export assigns the same key to both actions; resolve this conflict instead of copying it).
- Ctrl+Alt+C — show the main window.
- Ctrl+Alt+I — recognize a screen region.
- Ctrl+Alt+O — translate a screen region.

Internal translation actions use Ctrl+Enter, Ctrl+R, Ctrl+Q, Ctrl+S, Ctrl+Shift+S and Ctrl+Shift+C. The saved UI font is Segoe UI and must be replaced by the system font. The selected translation engine and custom Mozhi instance are user preferences, but the remote service's availability and trustworthiness must be checked before using it on the target.

## First application migration: VS Code

The first Linux application config pass is now in Git. It deliberately ports behavior rather than copying the Windows profile.

### Ported into Nix

- Portable editor/workbench preferences: compact interface, no minimap, no automatic suggestions/parameter hints, explicit manual completion, disabled ligatures, FiraCode Nerd Font Mono, hidden tab close button, no preview tabs, restored editor view state, and bottom activity bar.
- Autosave retains the source's delayed mode but uses the approved **30-second** delay.
- Preserve English/Russian spell-check preference, built-in diagnostics, indentation colors, user dictionary words, and Git blame UI choices. Error Lens was explicitly removed.
- Zsh is the default integrated terminal; Bash remains available. No PowerShell, Command Prompt, Git Bash or WSL profile is installed.
- Chrome is the external browser.
- Preserve file formatting, workspace restore, file exclusions, safe workspace trust prompt and disabled telemetry.
- C/C++ uses clangd for completion/diagnostics/formatting; its arguments include the build compile-commands directory, background indexing and include insertion policy. Microsoft's C/C++ extension is retained for its GDB debugging adapter, while its IntelliSense engine remains disabled.
- Java 25/JDTLS with Maven and Gradle support; Python interpreter/uv with Python environment and debug extensions.
- Ported generic tasks: create build directory, compile the active C++ file with C++20 warnings/debug flags, compile C with C17 warnings/debug flags, and Maven verify/test. Maven wrapper `./mvnw` is preferred, with installed `mvn` fallback. The Spotless task was removed from the target VS Code task list by the final user decision.

### Curated extensions

The source extension inventory contains 42 entries. The final Nix profile declares 33 extensions: 22 retained baseline extensions, 10 pinned Marketplace extensions (including Java Extension Pack, PDF Viewer, Russian Code Spell Checker, Codex Audio, ChatGPT, SQLTools, its PostgreSQL driver, JetBrains Icon Theme, Markdown Checkboxes and EditorConfig), and the custom ReprEng.csv extension. Atom One Dark remains excluded as requested. The added Marketplace packages are pinned through nix-community/nix-vscode-extensions at a fixed flake revision and filtered against the pinned VS Code 1.150.0 engine compatibility. ReprEng.csv is built from a pinned Open VSX VSIX with a patched PapaParse 5.7.2 dependency.

The following are not installed from the Windows list:
- Remote WSL and WSL-related commands: not relevant to native Linux.
- Pylance: excluded because it uses the Pyright language-server route, while Pyright was explicitly excluded.
- GitHub Copilot: not used; built-in VS Code AI features and Copilot extensions are disabled with `chat.disableAIFeatures = true`. OpenAI ChatGPT and Codex Audio remain separately selected extensions.
- The standalone Atom One Dark extension remains excluded because Stylix now generates the VS Code theme from the central Base16 profile. JetBrains Icon Theme is included from the pinned Marketplace extension set.
- Containers and MagicPython: omitted from the minimal base set. SQLTools and ReprEng.csv are retained in the final extension list.
- Russian Code Spell Checker is now included from the pinned Marketplace extension set; its dictionary version is fixed alongside the other extensions.

### Not ported literally

- Windows terminal profiles, WSL, MSYS2 and absolute executable paths.
- The source `launch` object was nested in `settings.json`; VS Code launch configurations are workspace-specific, so it was not copied as a user setting. Recreate a proper `.vscode/launch.json` only for projects that need it.
- The source set untrusted workspace files to `open`; target retains `prompt` rather than weakening workspace trust.
- The source's ChatGPT-specific terminal key skip and remote commands were removed.
- The standalone Atom One Dark extension is not installed: Stylix supplies the theme using the shared Base16 palette and is enabled in the target profile.

Files changed:
- `home/editor.nix` — declarative extension set, JDK 25/JDTLS and clangd paths, global tasks source.
- `home/vscode/settings.json` — portable settings, Linux terminal, 30-second autosave, shared palette and language settings.
- `home/vscode/tasks.json` — Linux C/C++/Maven tasks.

The profile uses a pinned nix-vscode-extensions overlay for additional Marketplace packages and a custom, hash-pinned ReprEng.csv derivation. Automated checks are deferred until final integration, and actual VS Code runtime behavior has not yet been verified.


### Follow-up: required extensions and keyboard layout

The VS Code profile has been finalized after reviewing the original 42-item export and the user's explicit requirements. The final selected set is 33 extensions:
- Retained development baseline: 22 extensions.
- Additional Marketplace extensions: Java Extension Pack, PDF Viewer (`tomoki1207.pdf`), Russian Code Spell Checker, Codex Audio, OpenAI ChatGPT, SQLTools, SQLTools PostgreSQL driver, JetBrains Icon Theme, Markdown Checkboxes (`bierner.markdown-checkbox`) and EditorConfig (`editorconfig.editorconfig`).
- Additional CSV extension: ReprEng.csv 1.5.2 from Open VSX, built from a pinned VSIX.

The flake pins `nix-community/nix-vscode-extensions` at `14fb3b69a2d05dc4bfe8ba2ef394e9d5170ae62a`; the overlay selects release packages compatible with the exact Nixpkgs VS Code version (1.150.0). OpenAI ChatGPT and Codex Audio are enabled as actual VS Code extensions, not merely installed as CLI tools. `chat.disableAIFeatures` is true to hide/disable VS Code's built-in AI features and GitHub Copilot extensions. OpenAI ChatGPT and Codex Audio remain separate entries in the declarative extension set. The JetBrains icon theme selects `vscode-jetbrains-icon-theme-2023-dark`. The separate Atom One Dark extension remains excluded; color overrides continue to provide the Atom One Dark palette until Stylix is integrated.

ReprEng.csv does not exist in either generated extension cache at the pinned NVE revision, so it is built separately. Its VSIX and PapaParse archive are hash-pinned. The extension's bundled PapaParse dependency is replaced during the derivation with 5.7.2 to include the fix for CVE-2026-127056; the derivation asserts the installed package version after replacement.

Keyboard changes:
- `Ctrl+D` no longer toggles the integrated terminal; the combination is available to the shell for EOF.
- `Ctrl+;` toggles the integrated terminal.
- `Alt+D` toggles the left sidebar both with editor focus and with terminal focus. The command is added to `terminal.integrated.commandsToSkipShell`.
- Custom bindings for `Ctrl+J`, `Ctrl+Shift+9`, `Ctrl+Shift+=` and `Ctrl+Shift+-` have been removed. The default F5 debug/continue actions are explicitly unbound again.
- `Ctrl+Alt+Shift+G` and `Ctrl+Alt+Shift+T` are system-level Sway shortcuts for inserting a literal backtick and tilde. They are deliberately absent from VS Code keybindings and are now configured in `home/sway.nix`; runtime verification remains pending.
- Other previously reviewed keybindings remain unchanged.


### Final decision record: VS Code

The final declarative profile contains **33 extensions**. The previous intermediate list of 35 is superseded.

- Retained baseline: 22 extensions.
- Additional pinned Marketplace packages: `chadalen.vscode-jetbrains-icon-theme`, `mtxr.sqltools`, `mtxr.sqltools-driver-pg`, `openai.codex-audio`, `openai.chatgpt`, `streetsidesoftware.code-spell-checker-russian`, `tomoki1207.pdf`, `vscjava.vscode-java-pack`, `bierner.markdown-checkbox`, `editorconfig.editorconfig`.
- Custom package: `ReprEng.csv` 1.5.2.

Removed from the earlier draft: Path IntelliSense, Markdown All in One, markdownlint and Error Lens. The associated Error Lens settings were removed from `home/vscode/settings.json`. Nix IDE and Bash IDE were considered but not selected. No extra language linters were added: clangd remains the C/C++ language server and can integrate clang-tidy; Python and Java retain their current language tooling without a second diagnostic stack.

Final custom keyboard decisions:
- `Ctrl+;` toggles the integrated terminal.
- `Ctrl+Alt+Shift+G` and `Ctrl+Alt+Shift+T` are global Sway input shortcuts, not VS Code commands. They must insert the literal characters in any focused application and work under both keyboard layouts.
- The standalone backtick key is the user's keyboard-layout switch and must never be remapped.
- `Alt+D` toggles the left sidebar.
- `Ctrl+D` is left unbound in VS Code so the terminal shell can receive EOF.

### Final user corrections — AI features, tasks and global input shortcuts

- Restored the Windows source value `chat.disableAIFeatures = true`. VS Code's built-in AI features and GitHub Copilot are disabled. The separately selected OpenAI ChatGPT and Codex Audio extensions remain in the Nix extension list.
- Removed the `Maven: Spotless current file` task. The target keeps the C/C++ build tasks and Maven `verify`/`test`; no Spotless task or related VS Code hotkey is configured.
- Removed `Ctrl+Alt+Shift+G` and `Ctrl+Alt+Shift+T` from VS Code keybindings. These are global Sway shortcuts for inserting a literal backtick and tilde in any focused application. They are specified in `docs/requirements.md` and will be implemented with the Sway session; they are not active yet.
- Restored explicit VS Code unbindings for the default F5 debug/continue actions and the development-mode reload action, so F5 remains unused in all contexts.

### Crow Translate: migrated preferences

The Nixpkgs revision pinned by this flake supplies Crow Translate **4.0.2**. The Windows registry export is not imported; it is translated into the application's native Qt `QSettings` INI format at `~/.config/crow-translate/crow-translate.conf`.

The repository stores the seed file at `home/crow-translate/crow-translate.conf`. Home Manager copies it only when the user's config file does not yet exist. This is deliberate: Crow Translate writes preferences itself, so a read-only Nix-store symlink would prevent normal UI changes. Existing user settings are preserved on subsequent activations.

Ported settings:
- Show the tray icon and start minimized when the app is launched. Automatic startup is disabled; the exported settings did not enable Crow Translate autostart.
- Use the translation popup window; preserve popup size 260×200, opacity 1.0, 3-second notification timeout and no automatic popup timeout. Windows window position/geometry is not portable.
- Preserve the Yandex engine selection (`MainWindow/CurrentEngine=1`) and Mozhi backend, with the user's `https://mozhi.ducks.party` instance. The instance is listed by the Mozhi project and was independently reported working on 2026-11-09, but it is a third-party server: its operator can observe request metadata and text, and downstream translation services may process submitted text. Do not translate confidential material through a public instance.
- Keep source/target autodetection enabled, auto-translation disabled, source transcription, translation options and examples enabled; transliteration and source simplification disabled.
- Keep OCR line-break conversion, 1,000 ms capture delay, light selection mask, no magnifier, no confirm-on-release and never remember the last capture region.
- OCR language IDs from the Windows export were numeric and do not match the ISO language-code format in the current release. The Linux profile explicitly selects English and Russian instead.
- The package is built with Piper TTS support; Piper is selected. Voice models are not included in the package configuration and must be downloaded/selected once in Crow Translate settings before speech can work. The custom Mozhi server is not relied upon for speech.
- Replace the Windows Segoe UI font with the system Qt font and use the system locale. Do not carry over Windows window geometry, registry binary values or proxy settings.

Tesseract OCR data:
- Add Tesseract 5 with only `eng`, `rus` and `osd` traineddata to the user profile.
- Export `TESSDATA_PREFIX` to the packaged data directory and configure Crow to recognize `eng+rus`.
- These models make the OCR language data available without fetching models at runtime. Tesseract needs both its engine and traineddata to perform OCR.

Global shortcuts and Wayland:
- Disable Crow's own global shortcut registration (`GlobalShortcutsEnabled=false`). Wayland does not provide the X11-style global hotkey registration Crow uses.
- Intended Sway bindings retain the Windows combinations: Ctrl+Alt+E translate selection; Ctrl+Alt+S speak selection; Ctrl+Alt+F speak translation; Ctrl+Alt+G stop speech; Ctrl+Alt+C show the main window; Ctrl+Alt+I recognize a screen region; Ctrl+Alt+O translate a screen region.
- The exported collision on Ctrl+Alt+G is resolved in favor of **stop speech**; play/pause is left unbound.
- Sway should invoke the D-Bus methods on `org.kde.CrowTranslate`, object `/org/kde/CrowTranslate/MainWindow`, interface `org.kde.CrowTranslate.MainWindow`. These bindings are documented for the future Sway module; the existing repository still has the older i3 prototype, so they are not added to that prototype.
- Known compatibility limitation: upstream Crow Translate 4.1.0 (released 2026-08-18) includes a fix for translating selected text on Wayland, but the pinned Nixpkgs package remains 4.0.2. Therefore selected-text D-Bus actions must be tested on the actual Sway session and may require a package update. Screen-area OCR/translation also needs physical Wayland testing; the packaged build includes KWayland support, but its screenshot integration is KWin-oriented and cannot be assumed to work on wlroots/Sway.
- The app's tray icon depends on the Waybar system-tray module, which is part of the planned desktop configuration.

Files:
- `home/crow-translate/crow-translate.conf` — migrated user preferences.
- `home/internet.nix` — first-run settings seeding, Tesseract OCR models and environment.


### Firefox: migrated profile preferences

Firefox is now managed by Home Manager instead of being added directly to `home.packages`. The declarative profile is `programs.firefox.profiles.default` (ID 0, default profile). Only the six reviewed portable preferences are written to its generated `user.js`:
- Standard content blocking.
- Compact UI density.
- Bookmarks toolbar always visible.
- Downloads button remains visible.
- Top Sites hidden on the new-tab page.
- New-tab widgets disabled.

The Windows toolbar customization, extension UUIDs, titlebar preference, browser containers and mutable profile data are not copied. The browser's profile is generated cleanly on Linux. Home Manager 26.11 uses the XDG Firefox data directory under `$XDG_CONFIG_HOME/mozilla/firefox` for this `home.stateVersion`; no Windows profile path or state is involved.

Implementation:
- `home/internet.nix` — `programs.firefox.enable` and the declarative `default` profile with the six preferences.
- `firefox` removed from the explicit `home.packages` list; Home Manager now installs its managed package.

The existing `BROWSER` and HTML/HTTP MIME defaults still point to Google Chrome. Firefox is installed as a secondary browser; this migration does not change the default browser.


### AmneziaVPN: settings migration skipped

AmneziaVPN remains in the installed package set. The user does not need its settings migrated or documented; VPN profiles and credentials are outside this application-settings migration.


#### MusicBee playback preferences

The source `Apps/MusicBee/MusicBee3Settings.ini` was parsed in full as XML. The following playback-related values were checked separately from Windows UI state and the saved current-track state.

**Playback behavior**

- `PlayerShuffleEnabled=true`, `PlayerShuffleMode=1`, `PlayerShuffleBy=0`, `PlayerShuffleSameArtistBias=0`, `PlayerShuffleInAlbum=false`: random track shuffle is on, with no artist bias and no album grouping.
- `PlayerRepeatMode=1`: `MBRM_All`, repeat the entire queue.
- `PlayerReplayGainActive=true`, `PlayerReplayGainType=2`: `MBRGM_Album`, use album ReplayGain.
- `PlayerCrossfadeEnabled=false`: crossfade is off. The stored 5,000 ms duration and exclude-albums option are inactive while crossfade is disabled.
- `PlayerEqualiserEnabled=false`; manual EQ bands are all zero and DSP state is empty: no EQ or DSP effect is active.
- `PlayerTempo=0`, `PlayerRate=0`, `PlayerPitch=0`, `PlayerStereoBalance=0`: normal speed/pitch and centered balance.
- `PlayerResampleRate=0`, `PlayerUpmixChannelCount=0`, `PlayerTrimSilence=false`, `PlayerAddSilence=0`: no forced resample rate, upmix, silence trimming or added silence.
- `AutoDjEnabled=false`: Auto-DJ is off. MPD random mode only shuffles the current queue; it does not automatically refill the queue.

**Implemented in MPD**

- `replaygain "album"` enables album ReplayGain.
- A one-time marker initializes `random on`, `repeat on`, `single off` and `crossfade 0`. Later user changes are retained in MPD's state file.
- `restore_paused "yes"` prevents MPD from automatically resuming playback after daemon startup.
- On every MPD start, a small helper moves the restored current track to position zero, while retaining the saved queue. This adapts MusicBee's `PlayerStartupResumePrevious=false` and `PlayerStartupResumePosition=false` ("do nothing on startup") together with `FormNowPlayingClearList=false` (do not clear the Now Playing list on restart).
- The default PipeWire output replaces the Windows DirectSound/WASAPI/device selection. The old Windows output device ID, 32-bit DirectSound and WASAPI event settings are not portable.

**Not migrated / no direct equivalent**

- `PlayerNormaliseStreamVolume=true`: MusicBee's preference is specifically for streams. MPD has `volume_normalization`, but it applies simple normalization globally and supports 16-bit PCM only. Enabling it would affect local files too and would not preserve the source scope, so it is left disabled. Album ReplayGain remains enabled for tagged music.
- `PlayerFadeInPeriod=500`: MusicBee stores a 500 ms fade-in. MPD has no direct matching per-track fade-in option. Crossfade remains off; this fade-in is not reproduced.
- `PlayerVolume=0.0872727...`: the saved Windows output volume is device/profile state and is not copied to a different PipeWire mixer.
- `PlayerSoundEnhancerLevel=2`: a level value is present, but no active DSP state is serialized; do not infer that an effect was enabled.
- `PlayerBufferMs=0` and `PlayerLoadEntireFile=false`: player buffering/streaming internals are left to MPD's own defaults.

**Queue actions and hotkeys**

- `PlayerNowPlayingWhenStoppedAction=0` and `PlayerNowPlayingWhenStartedAction=0` select MusicBee's `Play Now` behavior both when stopped and when already playing. `PlayerNowPlayingPlayNowAction=0` selects the default "clear the list and play all tracks" behavior.
- `FormNowPlayingClearList=false` means the Now Playing list is not cleared on MusicBee restart. MPD's state file likewise retains the current queue.
- rmpc's default Enter action plays/adds the selected item according to its browser context; it is not an exact replacement for MusicBee's bulk "Play Now" action. This queue interaction has not been customized.
- The numeric key field uses the Windows Forms `Keys` layout: the upper bits encode modifiers and the lower bits encode the key. The three entries marked `IsGlobal=true` are **Ctrl+Alt+Left** (previous track), **Ctrl+Alt+Down** (Play/Pause), and **Ctrl+Alt+Right** (next track). These are not `XF86Audio*` hardware media keys; the earlier suggestion to map them as such was incorrect.
- These three global shortcuts are recorded for the future Sway configuration. They are not active yet because the Sway module has not been created.
- Local MusicBee shortcuts include `Space` for Play/Pause, `F1`/`F2` for previous/next, `Enter` for Play Now, `Ctrl+Enter` for Play Last, `Ctrl+Shift+Enter` for Play Next, `Ctrl+Alt+Up` for volume up and `Ctrl+Alt+V` for mute.
- Mouse X1/X2 are assigned to previous/next track. These application-local actions are not yet recreated in rmpc.
- Other bindings operate MusicBee-specific functions (ratings, library rescan, editing, tabs, file properties and Windows Jump List); they do not map one-to-one to MPD.
- The rmpc interface currently uses its default keymap. No custom MusicBee-inspired rmpc keymap has been installed yet.

**UI and runtime state**

- MusicBee's dark gray slim skin, borderless window, always-visible tray icon, tray single-/double-click actions and disabled track popups do not have a direct equivalent in the MPD daemon. rmpc is a terminal interface and currently uses its default theme. The future Waybar/MPRIS integration is the target for system-level media status and controls; it is not yet implemented/verified.
- MusicBee's startup preference is "do nothing": `PlayerStartupResumePrevious=false` and `PlayerStartupResumePosition=false`. MPD is configured with `restore_paused "yes"` and a startup helper resets the restored current track to position zero, but keeps the queue. This prevents auto-resume while preserving the Now Playing list.
- `PlayerPopupEnabled=false` is consistent with not introducing track popups. MusicBee's `SystemCheckForUpdates=true` is replaced by the Nix-managed update workflow, not an application auto-updater.
- The current song, Windows file URL, playlist origin, saved volume, player cache, MusicBee plugins and saved device synchronization records are mutable or machine-specific state and are not copied.
- MusicBee's Theater Mode and Windows Media Control plugins are not migrated as binaries. The MPD MPRIS bridge is already configured separately.

Files:
- `home/media.nix` — MPD playback modes, album ReplayGain, startup pause/position handling and the one-time settings marker.
- `home/i3.nix` is not edited for these keys; the target bindings belong in the future Sway module.


#### KDE Connect integration

KDE Connect is already configured in `home/connect.nix` through Home Manager:
- `services.kdeconnect.enable = true` starts `kdeconnectd` with the graphical user session.
- `services.kdeconnect.indicator = true` starts the tray indicator, which is intended to be displayed by the planned Waybar system tray.

No KDE Connect application preference export is present in the Windows backup. Phone Link does not provide transferable pairing or trust data; pair the Android device manually on the Linux system.

Firewall note: `modules/networking.nix` enables the NixOS firewall but currently does not allow KDE Connect's TCP/UDP ports 1714–1764. Do not open this range globally without reviewing the real network interfaces and trust boundary on the physical workstation. Device discovery and communication may require a LAN-scoped firewall exception.


### OBS Studio: migrated Linux configuration

OBS Studio is already installed through `programs.obs-studio.enable`. Home Manager now seeds a complete initial profile under `$XDG_CONFIG_HOME/obs-studio`, but does not manage the live files as read-only symlinks. OBS remains free to edit its own settings after first launch; activation copies each file only when that file does not already exist.

**Profiles**

Both exported profiles are retained:
- `16:10`: 1920×1200 canvas/output, 30 FPS, MKV recording.
- `16:9`: 1920×1080 canvas/output, 30 FPS, Hybrid MP4 recording; this is the selected default profile and scene collection.

Both profiles use Simple output, H.264 via x264, the `veryfast` preset, 6,000 kbps video, AAC at 160 kbps, 48 kHz stereo, bicubic scaling and NV12 / BT.709 partial-range video. The original 16:9 profile selected an AMD encoder; this is replaced by x264 because the physical GPU has not yet been identified and the Windows AMF encoder selection is not portable. Inactive Advanced Output settings and Windows output locations are not copied. Recording files are directed to `~/Videos/Recordings`; Home Manager creates this directory.

No RTMP service profile or stream key was present in the reviewed export, so no streaming account or credential is added. OBS auto-updates are disabled because the package is managed through Nix.

**Scene collections**

- `16:10`: one scene, `Запись экрана`.
- `16:9`: five scenes, `Запись экрана`, `Запись приложения`, `Вебка`, `Вебка + Монитор`, and `Отошел`.

Scene names, order, current selection, transforms, crop values, quick transitions and text content are retained. Platform-specific sources are adapted:
- Windows Display Capture becomes OBS PipeWire screen capture.
- Windows Window Capture becomes OBS PipeWire window capture.
- WASAPI input/output becomes `pulse_input_capture` / `pulse_output_capture`, which uses the PipeWire PulseAudio-compatible server.
- DirectShow webcam becomes `v4l2_input`; its device is intentionally unselected until the actual Linux camera is known.
- GDI+ text becomes FreeType 2 text using the system Noto Sans font.

The old monitor EDID, window title/process, camera hardware identifier and WASAPI device IDs are removed. PipeWire screen/window sources do not contain a saved restore token: OBS must prompt for portal access and the user must select the relevant monitor/window on the target Wayland session. Camera selection must likewise be completed in OBS. The planned Sway session must provide a working ScreenCast portal backend (typically `xdg-desktop-portal-wlr`) and PipeWire. The pinned Nixpkgs OBS 32.2.2 build enables Linux PipeWire and PulseAudio-compatible capture support; this is package capability, not proof that the actual portal/compositor setup is working.

**Hotkeys**

The backup did not contain assigned OBS global hotkeys, so these are new defaults added to the `[Hotkeys]` section of both profile `basic.ini` files:
- `Ctrl+Shift+F9`: start / stop recording (same key on both sides of OBS's recording hotkey pair).
- `Ctrl+Shift+F10`: pause / unpause recording.

The original `HotkeyFocusType=NeverDisableHotkeys` preference is retained. No stream, replay-buffer or scene-switching hotkeys were added because those actions had no saved assignments in the export and no streaming/replay workflow was present to preserve.

**Application UI**

The portable UI preferences are retained: preview visible, Studio Mode off, scene duplication/swap enabled, snapping enabled with 10 px distance, side docks and status/toolbars visible, system tray icon enabled, dock toolbars shown, and the mixer hides inactive/hidden channels. Windows-specific window geometry, dock-state blobs and Direct3D renderer selection are discarded. The system-tray icon is intended for the future Waybar tray.

The OBS WebSocket plugin remains disabled; authentication remains required and its alert notifications remain off. The exported plugin-manager list was empty; no third-party OBS plugins or Windows plugin binaries are installed. The Windows-only captions provider (Microsoft Speech API) and virtual-camera selection are not copied.

**Files**

- `home/obs-studio/global.ini` and `user.ini` — application/UI defaults.
- Both `basic.ini` profile files — recording-profile settings and the OBS hotkeys.
- `home/obs-studio/basic/profiles/1610/basic.ini` and `169/basic.ini` — two output/video profiles.
- `home/obs-studio/basic/scenes/1610.json` and `169.json` — two Linux-adapted scene collections.
- `home/obs-studio/plugin_config/obs-websocket/config.json` — keep WebSocket server disabled.
- `home/media.nix` — Home Manager first-run seeding and recording directory.

The config has not been launched on the physical Wayland workstation. Verify screen/window portal prompts, webcam selection, microphone and desktop audio capture, recording hotkeys, and both canvas profiles after first activation.
