# Remaining application migration plan

**Snapshot:** 2026-12-28. This is the execution order for the remaining migration work, not a declaration that listed applications have been runtime-validated.

**Updated order:** complete the desktop foundation and declare the selected multimedia package dependencies, then proceed directly to documents and storage. Chrome and Firefox package/profile declarations and the initial browser settings migration are source-integrated in the Workstation modules; browser runtime behavior remains unverified. Seven browser-specific static regression tests passed in an isolated snapshot harness; this is not a full-repository or CI result. Nix parsing/evaluation and runtime checks remain pending. Session restoration takes priority over automatic history deletion in both browsers because their native exit-cleanup mechanisms conflict with restoring the last session. Windhawk has already been reconciled and will not be audited again. Multimedia applications are handled as package dependencies, not as a separate application-settings migration. Google Drive OAuth and Git Key profiles remain one-time local setup tasks.

**Popup / Workstation install checkpoint (2026-12-30):** GTK4 Popup Manager includes the SNI drawer, drag-and-drop and automatic width-aware tray overflow; microphone RMS metering is also source-integrated. The local machine-specific Workstation system closure built successfully after applying all four Waybar patches to pinned Waybar 0.16.0; Waybar's three Meson tests passed. The complete repository Python suite ran 399 tests and failed with 23 failures and 2 errors. Workstation has not been activated, and physical Sway/device acceptance remains pending. The Windows EFI menu entry was corrected to the observed `/efi` UUID `BDF5-6166`.

## How to measure completion

For each application, keep these states separate:

1. **Source reviewed** — relevant Windows preferences and files have been inspected.
2. **Declarative configuration** — package, Linux paths, settings and first-run seed are represented in Nix.
3. **User setup** — account login, pairing, device choice, vault path or other mutable state is completed outside Git.
4. **Runtime accepted** — the workflow has been exercised on the physical Wayland workstation.

A package being present does not imply that its Windows preferences were migrated. A configuration being in Git does not imply that the application has run successfully.

Do not copy entire Windows profiles. Keep credentials, browser sessions, VPN data, SSH keys, pairing identities, databases and mutable application state out of the repository. Reuse the source map in [application-migration.md](application-migration.md); this plan only records the remaining work and its order.

## Phase 0 — close the desktop foundation

This phase completes the applications that provide the environment used by every later migration.

| Area | Current state | Remaining work | Acceptance |
|---|---|---|---|
| Kitty + Yazi | Both are declarative in the active profile; Kitty configuration has now been added | Evaluate/build; verify preview, tabs/panes, clipboard semantics, trash, plugins and bidirectional DnD | Kitty is the only target terminal; Yazi is the only file manager; opening files and directories works from shell, desktop and editor |
| Zsh + Oh My Posh | Zsh, prompt wrapper/themes, history, fzf/zoxide/eza/bat, `cf`/`pf`, backup helpers are declared | Test wrapped two-line prompt, aliases and shell functions; validate backup filters, archive output, clipboard URI round trips and path quoting | No Windows paths or X11 helpers remain; file clipboard sends references, text clipboard uses Wayland |
| Git + SSH profiles | `git key` manager is declarative in Home Manager; OpenSSH agent is enabled | Register personal profiles after importing SSH keys on the target system; test the actual SSH authentication for each one | `add/list/use/status/remove` and the legacy `git key <profile>` form work; no key contents or personal profile data enter Nix/Git |
| VS Code | Active Home Manager module with declarative settings, keybindings, tasks and curated extensions; Makefile Tools is added, Bear is in the development profile, and CMake Tools publishes compile commands under the workspace `build/` directory for clangd | Run current-revision Nix checks; accept extension startup, CMake database refresh and task workflows on the physical workstation; exercise Markdown/PDF/CSV, Java/Python and C/C++ workflows | Linux-native settings and bindings; C17/C++17/Make/CMake templates are available; CMake projects need no per-repository `.vscode` settings for clangd; no Spotless or C/C++ launch.json is required |
| C/C++ project templates | Reusable C17, C++17, Make + C++17, and CMake + C++17 starters are checked in; CMake uses global CMake Tools database export/copy settings and has no project-level clangd configuration | Confirm Bear database generation, global CMake database copying and Makefile Tools integration on the NixOS workstation; runtime-accept each template there | Fresh projects compile and run; CMake/CTest passes; clangd discovers Make and CMake databases without per-project `.vscode` settings |
| Java/Python workflows | JDK 25, Maven, Gradle, JDTLS, Python and uv are installed | Exercise a Maven test project, Gradle project, Python venv and formatting/lint workflows; verify no Java formatter-on-save is forced | VS Code can build, test and debug each language from a clean project |
| Codex | Codex CLI package and Ctrl+Alt+Shift+C Kitty launcher are implemented | Runtime-check that it opens beside the active editor, inherits the current project directory and does not move or replace the editor | CLI launches in a separate tiled Kitty window with the expected project CWD |
| Bluetooth | BlueZ/Blueman backend and single-glyph Waybar indicator are active; the paired-device panel is a registered GTK4 content view owned by Popup Manager. The old GTK3 tray host has been removed; the SNI drawer now shares the GTK4 manager | Automated tests and Nix evaluation/build are still pending; physical acceptance remains pending. Discovery, pairing and forgetting remain in `blueman-manager`; the quick panel lists paired devices only | Pair, connect, disconnect, forget and reconnect representative devices; verify tooltip-only count/names/available battery, power control, connecting/failure states, internal scrolling and tray exclusivity |
| Removable media | No active UDisks2/udiskie integration | Add UDisks2 and udiskie with tray/notifications and automatic mounting disabled initially; use Yazi for browsing mounted volumes | Test explicit mount, unmount, safe eject, permissions, notifications and reinsertion for USB storage and memory cards |
| Display layout GUI | `workstation-display` CLI and EDID-based state are present; no graphical layout editor | Design a Windows-like draggable monitor canvas integrated with the existing `workstation-display` state/backend; include safe apply/confirm/rollback | Move monitors to each side/above/below, confirm cursor crossing, test mode/refresh/scale/rotation, hotplug and automatic revert; no second state file or competing Sway output config |

**Exit gate:** shell, Git identity switching, VS Code build/test tasks, reusable templates, Codex launcher and rootless Docker are accepted. Rootless Docker is already configured in `modules/development.nix`; still test login-time socket activation, `docker compose`, builds, networking limitations and the 20 GB BuildKit cache policy.

## Phase 1 — selected multimedia packages

Multimedia does not require a separate settings-migration phase. Add the needed packages as dependencies of the active workstation profile, without importing the legacy `home/media.nix` module wholesale.

| Package / group | Current state | Action |
|---|---|---|
| MPD / rmpc | Packages are declared in active home/multimedia.nix; the per-user MPD service uses ~/Music, enables automatic library updates and outputs through PipeWire's PulseAudio interface; mpd-mpris is enabled; Home Manager creates the music directory | Runtime acceptance: verify service startup, initial library scan, playback, PipeWire routing, MPRIS discovery and GTK4 Music Manager interactions. Contents of ~/Music remain user data and are not migrated by Nix. |
| mpv / nsxiv | Already provided through Yazi's runtime dependencies and MIME openers | No further migration work required for package availability. |
| OBS Studio | obs-studio package is declared in active home/multimedia.nix | Package-only; do not activate migrated profiles/scenes or Windows device IDs in this phase. |
| GIMP | gimp package is declared in active home/multimedia.nix | Package-only; legacy first-launch seed activation remains separate. |
| Parabolic / yt-dlp | parabolic and yt-dlp packages are declared in active home/multimedia.nix | Package-only; do not import the unreadable source application database. |
| Shotcut | Deliberately deferred; not declared | Add only if the application is confirmed to remain required. |
| FFmpeg / wf-recorder | Already included in the Wayland recorder runtime | Keep recorder dependencies owned by the Wayland capture module. |
| KDE Kamoso | Approved camera application; not yet declared in the active profile | Add `kdePackages.kamoso` as a package-only application for camera preview, photos and video. Do not import Windows state or treat it as a privacy-control module. | Test device enumeration, live preview, photo capture and video recording with the physical camera. |
| Audacity | Approved microphone/audio recording application; not yet declared in the active profile | Add `audacity` as a package-only application. Use PipeWire/PulseAudio input selection; do not change default system devices or migrate old profiles. | Test recording from the intended microphone, source selection, playback and export. |

**Completed source integration:** `home/multimedia.nix` is active. It declares MPD, rmpc, OBS Studio, GIMP, Parabolic and yt-dlp; configures the per-user MPD service with `~/Music`, automatic library updates and PipeWire PulseAudio output; enables `mpd-mpris`; and creates the music directory through Home Manager activation. The GTK4 Music Manager is registered in the shared Waybar Popup Manager and is opened from the music module's right-click action. mpv/nsxiv and FFmpeg/recorder dependencies are covered by Yazi and Wayland capture modules. No legacy MPD database or other application profiles are imported. Service startup, initial indexing, playback, MPRIS discovery, Nix evaluation/build and physical audio behavior remain unverified.

**Additional optional utility:** Qpwgraph is a candidate for advanced PipeWire graph/routing inspection only; do not add it by default while Waybar and `pavucontrol` cover normal audio operations.

**Deferred / excluded:** Shotcut remains conditional. HandBrake, Flameshot and maim are excluded. `home/media.nix` remains inactive because it contains legacy application settings, first-launch seeds, X11 capture code and excluded software. No packages or settings are copied from it wholesale.

Nix evaluation/build and runtime acceptance for the new packages remain pending.

## Phase 2 — documents and storage

| Application/workflow | Current state | Remaining work | Acceptance |
|---|---|---|---|
| Obsidian | Package and global `en-US` spell-check seed are active in home/documents.nix; Linux destination `~/Data/Notes` is confirmed and is the Syncthing `notes` share | No vault can be registered yet: the supplied backup has no vault contents or complete `.obsidian` directory. After the real vault is safely placed at the destination, use **Open folder as vault**; review settings and reinstall only desired plugins from within Obsidian | Existing notes remain untouched; links, attachments, plugins and sync are checked on a copy before live use |
| Okular + document-viewer | Patched Okular package, reviewed reading-preference seed, application-local `Shift+I` inversion toggle and conversion wrapper are active | Automated tests cover Office conversion, cache reuse/expiry/limit, active-file protection and LibreOffice fallback; runtime-test PDF history, `Shift+I`, Fit Page, Office conversion fidelity and both Yazi openers | PDFs and Office documents open from Yazi/desktop and preserve the intended reading workflow |
| LibreOffice | Installed through the active documents module; no settings migration or additional configuration required | No application-specific setup | Package is declared; general document conversion is checked with the document-viewer workflow |
| Qalculate | GUI and CLI packages are active; no settings migration or additional configuration required | No further work; leave defaults unchanged | Package declaration only; no calculator workflow acceptance required |
| Syncthing | User service is active, GUI is loopback-only, tray disabled, watcher and one-hour rescan defaults are configured; complete peer/folder definitions remain GUI-managed | Pair the single Android peer manually. Add `data` at `~/Data` (workstation Send Only, phone Receive Only) and `notes` at `~/Data/Notes` (Send & Receive on both); write the user-owned `.stignore` separately. Test only with disposable data first | Sync direction, deletion handling, ignored paths, peer availability, conflicts and recovery are tested before real folders |
| VeraCrypt | Package is active; no application-specific settings are required or migrated | No further work; use the application defaults | No migration acceptance task |
| qBittorrent | Package and BitTorrent/magnet MIME associations are active; no profile is migrated | No further work; use the application defaults | No migration acceptance task |
| 7-Zip / archives | Yazi archive integration and RAR-capable 7-Zip dependency are configured | Runtime-test create/extract/preview, encrypted archives and Unicode paths | All archive operations occur inside Yazi; no second archive manager |

**Important:** The active storage implementation is selective. `home/storage.nix` does not import the legacy archive GUI, p7zip package or Xarchiver MIME associations. Syncthing's peer ID and complete folder definitions remain local mutable setup. The pinned Home Manager implementation POSTs a declared folder as a complete object; `overrideFolders = false` preserves only folders absent from the Nix declarations, not GUI-managed fields inside a declared folder. Keep peer and folder definitions in the GUI unless the complete device/folder configuration is deliberately moved into local declarative state.

See [storage.md](storage.md) for the confirmed folder IDs, paths, approved sync directions, known nested-share caveat and safe setup procedure. The stable folder IDs are `data` at `~/Data` (workstation Send Only / phone Receive Only) and `notes` at `~/Data/Notes` (Send & Receive on both peers). The parent share's user-maintained `.stignore` must exclude the nested Notes directory and the Google Drive mount. Test with disposable copies before adding real data.

**Exit gate:** Documents are runtime-verified; the real Obsidian path is set; Syncthing is paired and tested with disposable folders before real folders; all archive operations remain inside Yazi. VeraCrypt and qBittorrent require no separate configuration or acceptance work.

## Phase 3 — final integration and acceptance

1. Run Python compilation and the full test suite, including static Nix regression tests.
2. Resolve Flake inputs from the committed lock, parse Nix files and evaluate `nixosConfigurations.audit`.
3. Inspect the build plan and run the full audit build. The `audit` output is evaluation-only; it must never be booted or activated.
4. Complete outstanding desktop runtime tests: Kitty/Yazi DnD, clipboard PRIMARY vs CLIPBOARD, Sway locks/suspend, Waybar SNI overflow/popups, Bluetooth pairing, removable-drive mount/eject, camera preview/capture, microphone recording, display layout GUI/hotplug and automatic display-layout rollback, screenshot and screen recording.
5. On the physical workstation, generate and review the real hardware and boot configuration. Only then add `hosts/workstation` and `nixosConfigurations.workstation`.
6. Test the physical output with `nixos-rebuild test`, retain rollback, and only then switch the active system.
7. Confirm that every application is either accepted, deliberately manual, explicitly excluded or still blocked by a named missing input.

## Explicit exclusions and non-goals

- No IntelliJ IDEA or second graphical IDE.
- No Thunar, Dolphin, Xarchiver, Double Commander or other file-manager fallback.
- No HandBrake, Flameshot/maim X11 capture chain or legacy X11 desktop components in the active profile.
- No copying browser sessions, VPN profiles, Syncthing identities, qBittorrent session databases or encrypted-container passwords into Git.
- No automatic VPN connection, forced browser sign-in, global firewall holes or broad privileged helpers.
- Steam remains outside the initial target unless the user requests it.
- Bitwarden Desktop stays excluded; browser extensions are installed manually.
