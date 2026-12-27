# Remaining application migration plan

**Snapshot:** 2026-12-27. This is the execution order for the remaining migration work, not a declaration that listed applications have been runtime-validated.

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
| VS Code | Home Manager module, theme adapter, curated extensions, settings/keybindings/tasks are present; source migration is partial | Reconcile remaining source settings and 77 retained/adapted bindings; verify all installed extensions; finish C/C++/Maven tasks and launch configs; inspect Markdown/PDF/CSV/Java/Python/C++ workflows | Open representative C17, C++17, Python and Java projects; tasks, debugger, clangd/JDTLS, formatting and extensions work without Windows paths |
| C/C++ project templates | Toolchain is installed; project-specific libraries are expected in devShells | Add/test reusable standalone C17/C++17, Make and CMake templates; ensure compile database generation and GDB launch use project-local paths | Fresh projects compile, debug and test using the pinned Nix toolchain |
| Java/Python workflows | JDK 25, Maven, Gradle, JDTLS, Python and uv are installed | Exercise a Maven test project, Gradle project, Python venv and formatting/lint workflows; verify no Java formatter-on-save is forced | VS Code can build, test and debug each language from a clean project |
| Codex | Codex CLI package and Ctrl+Alt+Shift+C Kitty launcher are implemented | Runtime-check that it opens beside the active editor, inherits the current project directory and does not move or replace the editor | CLI launches in a separate tiled Kitty window with the expected project CWD |

**Exit gate:** shell, Git identity switching, VS Code tasks/debugging, reusable templates, Codex launcher and rootless Docker are all accepted. Rootless Docker is already configured in `modules/development.nix`; still test login-time socket activation, `docker compose`, builds, networking limitations and the 20 GB BuildKit cache policy.

## Phase 1 — browsers, communication and desktop utilities

| Application/workflow | Current state | Remaining work | Acceptance |
|---|---|---|---|
| Chrome | Installed and selected as default HTTP/HTML handler; no Windows profile export | Configure user preferences/extensions manually after first launch; install Bitwarden browser extensions manually | Default handlers work; no Windows profile/session copied |
| Firefox | Six portable preferences are declaratively seeded; secondary browser | Verify profile preferences and bookmarks/toolbar behavior; install desired extensions manually | Clean Linux profile retains the reviewed preferences |
| Telegram | Package and URL handler are declared | Sign in manually; verify tray, autostart policy, file downloads and `tg:` URLs | Telegram opens links and handles files as intended |
| AmneziaVPN | Package is declared | Import VPN profile manually; verify networking and disconnect behavior on the real host | No automatic connection; tunnel and DNS behavior are understood |
| Crow Translate | Portable settings, Tesseract languages and config seed are present | Add approved Sway D-Bus shortcuts; test selection translation, speech, region OCR and tray. Pinned Crow Translate 4.0.2 may lack the upstream Wayland selected-text fix available in 4.1.0 | Selection and region workflows work under Sway without app-owned global shortcut registration |
| KDE Connect | User service and indicator are declared; Waybar status module exists | Pair the phone manually; test clipboard and file transfer; inspect the supported D-Bus transfer signals before adding transfer status. Add firewall rules only for a reviewed trusted interface | Pairing, clipboard and file transfer work; panel does not report unverified activity |
| Google Drive | rclone FUSE mount is implemented declaratively; personal OAuth is not part of Nix | Create a personal Google OAuth client, register the `gdrive:` remote locally, and start `google-drive-mount.service`. Use `~/Cloud/GoogleDrive` in Yazi and other apps. Sync indicators are deferred | The mount is supervised by the user service and behaves as an ordinary directory; OAuth tokens and cache remain outside Git/Nix Store |
| Windhawk behaviours | 16 saved mod records inspected; backup has no per-mod enabled flag | Audit actual enabled mods when their list is available; classify every behavior as Port/Adapt/Recreate/Exclude/Unavailable. Keyboard decisions are already recorded in `windows-migration.md` | Useful behavior is mapped to Sway/Waybar/application owner; rejected shortcuts remain excluded |
| PowerToys equivalents | PowerToys Run/Explorer helpers/PowerDisplay are covered by Vicinae/Yazi/Waybar | No further equivalents are required. Always on Top, Color Picker, File Locksmith, Find My Mouse, Measure Tool, PowerRename and Image Resizer are explicitly rejected | No new packages, scripts or shortcuts are added for the rejected functions |
| FogramGuard / Site Blocker | Purpose and configuration are unknown/incomplete | Keep on hold until intended behavior and source configuration are established | No unknown Windows executable or opaque policy is reproduced |

**Exit gate:** browser and communication setup completed, keyboard/input audit closed, KDE Connect verified. Do not interpret the saved Windhawk records as evidence that all 16 mods were active.

## Phase 2 — multimedia

The existing `home/media.nix` is **not imported into the active workstation profile**. It still contains X11 capture dependencies and rejected software. Do not import it unchanged. First split the useful settings from the legacy capture code and remove HandBrake, Flameshot/maim capture paths and other superseded X11 pieces.

| Application/workflow | Current state | Remaining work | Acceptance |
|---|---|---|---|
| MPD + rmpc | Playback configuration and MusicBee-derived startup policy are present in the non-imported media module | Integrate only after reviewing service ownership; set library path after filesystem decisions; migrate rmpc keymap and queue actions | Local library scans, playback, ReplayGain album mode, repeat/shuffle, paused startup and Waybar MPRIS all behave as specified |
| mpv | Basic settings exist in the media module; Yazi already routes audio/video to mpv | Bring the profile into the active app layer; validate hardware decode and subtitle/audio selection | Yazi opens media in mpv and playback preferences persist |
| OBS Studio | Profile and scene seeds exist in `home/media.nix`; no real device IDs should be copied | Integrate the OBS seed separately; choose actual monitor/camera/microphone and portal sources on the host; check both 16:10 and 16:9 profiles | PipeWire screen/window capture, camera, mic/system audio, recording paths and hotkeys work |
| GIMP | Portable shortcuts/preferences are seeded in the media module | Integrate the seed and inspect UI/tool behavior after first run; import only compatible brushes/presets if separately reviewed | Preferences survive app updates and image editing workflow works |
| Shotcut | Package is listed in the non-imported module; settings export is absent | Install only if the editing workflow is still needed; configure UI and export presets manually | A representative project can be edited/exported with the selected codecs |
| Parabolic + yt-dlp | Packages are listed; source application database was unreadable in the backup | Recreate desired download preferences manually; keep histories and authentication outside Git | Downloads, format selection, subtitles and destination behave correctly |
| nsxiv | Used as Yazi image opener | Validate standalone and Yazi integration | Image viewing and multi-image navigation work |

**Explicit exclusion:** HandBrake is not part of the target. FFmpeg remains required for Wayland recording segmentation/merge and media processing. Region screen recording is implemented by the desktop's `wf-recorder` workflow and is independent of OBS.

**Exit gate:** media packages are in clean, Wayland-compatible modules; no X11 screen capture helper, HandBrake, Flameshot or maim dependency is reintroduced.

## Phase 3 — documents and storage

| Application/workflow | Current state | Remaining work | Acceptance |
|---|---|---|---|
| Obsidian | Package and global preference seed are in the active documents module | Set the real vault location after filesystem planning; migrate vault-local settings/plugins selectively | Existing notes remain untouched; links, attachments, plugins and sync are checked on a copy first |
| Okular + document-viewer | Package, reviewed reading preferences and conversion wrapper are in the active profile | Test PDF history, inverted colors, fit-page defaults, Office conversion fidelity, cache expiry and fallback behavior | PDFs and Office documents open from Yazi/desktop and preserve intended reading workflow |
| LibreOffice | Installed through the documents module | Review templates/macros only if needed; verify fonts and common Office files | Open/edit/export representative DOCX/XLSX/PPTX documents |
| Qalculate | GUI and CLI packages are installed | Verify key calculator/conversion workflows and desktop launcher | Both GUI and CLI are accessible |
| Syncthing | Service configuration exists in unimported `home/storage.nix` | Remove old archive GUI/MIME entries before integration. Pair devices manually. Configure the three reviewed folders after filesystem paths are fixed: Mine = send-only, Shared = send/receive, Obsidian = send/receive. Preserve file watching and one-hour rescan. | Sync direction, deletion handling, ignored paths, peer availability and recovery are tested with disposable data before real folders |
| VeraCrypt | Package is listed in unimported storage module | Integrate without broad sudo permissions; migrate no container/password history; test logout/unmount and device permissions | Encrypted containers mount/unmount safely and password caching/history remain disabled |
| qBittorrent | Package is listed in unimported storage module | Recreate download paths, categories, RSS and watched folders manually; BT_backup/session state was not available | Downloads go to the selected data paths; no stale Windows paths or restored sessions |
| 7-Zip / archives | Yazi archive integration and RAR-capable 7-Zip dependency are configured | Runtime-test create/extract/preview, including encrypted archives and Unicode paths | All archive operations occur inside Yazi; no second archive manager |

**Important:** do not import `home/storage.nix` before removing `xarchiver` and its MIME associations. The target requirement is Yazi as the only file manager/archive UI.

**Exit gate:** documents verified, storage services configured only after the filesystem and data directories are decided, and all synchronization tests done on disposable copies first.

## Phase 4 — full integration and acceptance

1. Run Python compilation and the full test suite, including static Nix regression tests.
2. Resolve Flake inputs from the committed lock, parse Nix files and evaluate `nixosConfigurations.audit`.
3. Inspect the build plan and run the full audit build. The `audit` output is evaluation-only; it must never be booted or activated.
4. Complete outstanding desktop runtime tests: Kitty/Yazi DnD, clipboard PRIMARY vs CLIPBOARD, Sway locks/suspend, Waybar SNI overflow/popups, display hotplug, audio, camera/mic, screenshot and recording.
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
