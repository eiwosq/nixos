---
last_source_review: 2026-12-30
branch_reviewed: architecture/modular-profiles
verified_code_revision: 81cd40eeb19e6b608c12fbf665e6084c08f21834
bootstrap_verified_revision: 455823ea30d3c2d1212d2d5047a1c4bcffab4780
bootstrap_validation_run: 52560792728
repository: eiwosq/nixos
---

# NixOS workstation — current project state

> **Read this file before every new task.** It describes the checked-in repository; it does not claim that the system was successfully built or run.

## Current change — independent profile composition

**Implementation branch:** `architecture/modular-profiles`. The profile-composition refactor is source-integrated on this branch but has not yet been evaluated, built or runtime-tested. No Python test suite, Nix parsing/evaluation, closure build or activation has been run for this refactor. Do not advance `verified_code_revision` until repository-level checks pass.

The system module graph has shared `modules/base/` and `modules/desktop/` layers, `modules/host.nix` for host identity and `system.stateVersion`, and a separately exported `modules/boot.nix` for this machine's GRUB/UEFI policy. Bootstrap and Workstation import only their reusable Base/Desktop and profile-specific modules. The machine-local wrapper composes generated hardware + host identity + boot policy + exactly one system/Home Manager profile for each physical target. The root `audit` and `bootstrap-check` outputs remain evaluation-only and intentionally omit physical boot policy.

The old top-level `modules/system.nix`, `modules/networking.nix`, `modules/services.nix`, `modules/common.nix` and `modules/desktop-wayland.nix` were moved into the new layer structure and removed. Physical boot policy is now composed only by the machine-local wrapper. The Bootstrap v2 work below is a separate Home Manager redesign; Workstation's active Home Manager import graph remains independent.

## Current change — Bootstrap v2 desktop foundation

**Implementation branch:** `architecture/modular-profiles`. The first Bootstrap v2 desktop block is source-integrated; Python tests, Nix parsing/evaluation, machine-local closure build and physical runtime acceptance are pending. Do not update `verified_code_revision` based on source edits alone.

The Bootstrap Home Manager profile now imports its own `home/bootstrap-sway.nix` and `home/bootstrap-waybar.nix`, plus the existing final Kitty and Zsh modules. It does not import `home/workstation.nix`, `home/sway.nix` or the full `home/waybar.nix` Popup Manager.

Implemented in source:
- Four neutral Sway workspaces named `1`–`4`, with no app_id/class workspace-routing rules. Win/Mod4 is the window-management modifier; Alt+F4 closes the focused window.
- Tiling/floating, directional focus/move, split and tabbed layouts, fullscreen, Kitty/Chrome/Thunar/Vicinae launchers, manual lock, keyboard layout and character-entry shortcuts.
- Volume, mute, microphone, brightness, touchpad tap/natural-scroll/disable-while-typing, pointer acceleration and scroll-factor settings.
- Existing held-scroll backend plus a GTK4 input-control panel with eight independent switches for Right Alt, Menu/Help, Win+A/Z, speed toggle and mouse side buttons. A bounded root helper invokes only fixed keyd operations; the ordinary user is not added to the privileged keyd socket group. State is persisted under `$XDG_STATE_HOME/workstation/input-actions.json` and restored on Sway startup.
- A small top Waybar with workspace, tray, audio, battery, keyboard-layout and clock modules. A single-output runner selects the saved main output, prefers the internal laptop panel before the first saved selection, and retargets on hotplug. NetworkManager applet supplies the standard Wi-Fi selection/password menu; Workstation tray-state filtering and Popup Manager are not loaded.
- Chrome, final Kitty configuration, Zsh/Oh My Posh, Vicinae, Thunar, Dunst, PolicyKit agent, CLI tools and FiraCode Nerd Font. GTK3/GTK4 consume the One Dark palette through Bootstrap-owned CSS without re-enabling Stylix. Thunar is a Bootstrap-only exception; Workstation continues to use Yazi.
- Shared reproducible Simp1e One Dark cursor package: Bootstrap selects 48 px; Workstation remains at 24 px.
- `bootstrap-apply build|test|switch|rollback` helper, with `test` as the default action. It targets only `/etc/nixos#bootstrap` and does not fetch source or activate Workstation.

The implementation updates `docs/bootstrap.md`, the Bootstrap-specific file-manager exception in `docs/requirements.md`, static regression tests and the Bootstrap workflow path filters. The installed system has not been switched; the currently active generation remains unchanged. No test, evaluation or build result is claimed for this source revision.

## Previous change — temporary Stylix removal (2026-12-30)

Stylix has been removed from the active Flake inputs, NixOS module imports, and Home Manager configuration. Its transitive lock inputs were pruned from `flake.lock`. The existing local palette data in `home/theme.nix`, application-level adapters, cursor recoloring, Papirus icons, Dconf, and required font packages remain. Firefox and VS Code no longer require Stylix-generated themes. This is a temporary installation-stabilization measure, not a change to the approved long-term theme requirement in `docs/requirements.md`.

The machine-local wrapper under `/etc/nixos` exposes both `nixosConfigurations.bootstrap` and `nixosConfigurations.workstation`. Bootstrap is the currently active profile; Workstation has not been activated. Bootstrap validation run [52621337109](https://github.com/eiwosq/nixos/actions/runs/52621337109) passed after the Flake and lock-file changes. During a local install attempt on 2026-12-30, the Workstation system closure built successfully from the dirty working tree; patched Waybar 0.16.0 compiled and its three Meson tests passed. The full repository Python suite ran 399 tests and failed with 23 failures and 2 errors. No CI run exists for current HEAD. The current Codex execution environment has `no new privileges`, so `sudo` cannot activate the built generation; generation 2 (Bootstrap) remains active. Keep `verified_code_revision` unchanged until repository-level validation passes.

The install attempt corrected the explicit Windows EFI UUID to the mounted `/efi` UUID `BDF5-6166`, taught the cursor recolorer to accept transparent cursor frames, repaired the pinned GTK drag action and tray overflow patch hunks, moved GCC to the system package set to keep it alongside Clang without Home Manager linker collisions, and removed duplicate Python and recording wrappers from Home Manager.

## 1. How to trust this status

This file is the **single source of truth for current implementation status**.

At the start of a chat or work session:

1. Read this file and AGENTS.md.
2. Check the current branch and HEAD.
3. Compare HEAD with verified code revision above. Inspect all newer commits. If they change source, imports, tests, packages or workflows, refresh affected status before starting implementation.
4. Check the active import graph. Files outside it are not active, even if they contain working-looking Nix expressions.
5. Check actual GitHub Actions runs before saying tests, evaluation or builds passed.

Use separate states:

- **Declared / active** — referenced by an active module. Not proof of successful evaluation.
- **In repository / inactive** — source exists but is not imported.
- **Manual setup** — requires credentials, pairing, device identity, paths or other mutable local data.
- **Automated validation pending** — no current successful run proves the check.
- **Runtime pending** — GUI, device or physical workstation acceptance has not happened.
- **Excluded** — deliberately not part of the target.

A row may have more than one state. Do not collapse "declared" into "tested" or "accepted".

Advance `verified_code_revision` only after repository-level validation for that revision. Results from an isolated copy or partial harness do not qualify; describe them separately in the relevant workstream section.

## 2. Target and active configuration

Target: NixOS 26.11 stable, x86-64, Wayland/Sway, Waybar, Kitty, Yazi as the only file manager and Home Manager as a NixOS module. Stylix is temporarily removed from the active Flake and Home Manager graph while Workstation installation is stabilized; the approved future design still calls for Stylix with centralized Atom One Dark.

Flake outputs:

```text
flake.nix
├── nixosModules.host → modules/host.nix
├── nixosModules.boot → modules/boot.nix (physical host only)
├── nixosModules.bootstrap → modules/bootstrap.nix
├── nixosModules.workstation → modules/workstation.nix
├── homeManagerModules.bootstrap → home/bootstrap.nix
├── homeManagerModules.workstation → home/workstation.nix
├── nixosConfigurations.bootstrap-check (evaluation-only)
│   ├── modules/host.nix + modules/bootstrap.nix
│   ├── synthetic hardware
│   └── Home Manager → home/bootstrap.nix
└── nixosConfigurations.audit (evaluation-only)
    ├── hosts/audit/configuration.nix
    │   └── modules/host.nix + modules/workstation.nix
    ├── placeholder hardware
    └── Home Manager → home/workstation.nix

hosts/bootstrap/flake.nix (machine-local /etc/nixos wrapper)
├── nixosConfigurations.bootstrap
│   ├── generated hardware + nixosModules.host + nixosModules.boot
│   ├── nixosModules.bootstrap
│   └── Home Manager → homeManagerModules.bootstrap
└── nixosConfigurations.workstation
    ├── generated hardware + nixosModules.host + nixosModules.boot
    ├── nixosModules.workstation (no Bootstrap import)
    └── Home Manager → homeManagerModules.workstation
```

The root repository exposes two evaluation-only outputs: `nixosConfigurations.audit` and `nixosConfigurations.bootstrap-check`. Both are non-deployable and must never be booted or activated. The Bootstrap check uses synthetic tmpfs/ESP mount definitions; the audit target uses placeholder hardware. The machine-local wrapper creates both physical profiles alongside the installer-generated hardware configuration. Bootstrap is installed on the physical laptop; Workstation has not yet been activated successfully.

## 3. Current implementation matrix

| Area | Repository state | What is still outstanding |
|---|---|---|
| NixOS host / Flake | `audit` and `bootstrap-check` are evaluation-only; the machine-local wrapper provides independent Bootstrap and Workstation profiles. Shared Base, Desktop, host and boot modules are source-integrated on branch `architecture/modular-profiles`, pending validation | Existing Windows ESP is mounted at `/efi` with verified UUID `BDF5-6166`; a separate 1 GiB NixOS ESP is mounted at `/boot`. GRUB has a hidden three-second timeout, saves the last selected OS and retains five NixOS generations. Its explicit Windows EFI entry now uses the observed `/efi` UUID; OS Prober is disabled. The machine-local wrapper uses `path:./workstation` inside `/etc/nixos`; `~/Data/Projects/nixos` is a relative symlink to this same private checkout. Redistributable firmware and system-level Amnezia VPN are enabled. Dedicated GRUB Bootstrap run [52560792728](https://github.com/eiwosq/nixos/actions/runs/52560792728) on `455823e` passed Python compilation, all 31 focused tests, Nix parsing, synthetic and machine-local evaluation/build-plan, local checkout/lock/symlink fixture and complete machine-local system closure build. Bootstrap is installed on this PC. Windows dual-boot acceptance, BitLocker protection restoration, Amnezia VPN operation and full Workstation runtime acceptance remain pending |
| Sway | Workstation keeps its full Sway/Home Manager config; Bootstrap v2 now has a separate Sway config with four neutral workspaces, Win-based window management, Alt+F4, touchpad/pointer settings, media keys and held-scroll backend | Both profiles still need current-revision Nix evaluation/build and physical GUI acceptance; Bootstrap's per-action input-control panel is not implemented yet |
| Waybar | Workstation uses the full module with GTK4 Popup Manager and registered Bluetooth, output audio, microphone, brightness, power profile, timer, calendar, recording, MPD Music Manager, Network Manager and SNI tray views. Bootstrap v2 has a separate minimal top panel with workspaces, SNI tray, audio, battery, layout and clock | The local machine-specific Workstation closure built successfully from the dirty checkout; pinned Waybar 0.16.0 compiled and all three Meson test targets passed. The full repository Python suite ran 399 tests with 23 failures and 2 errors; it is not green. No CI run exists for current HEAD. Live SNI/D-BusMenu behavior, GTK4/Sway placement and physical-device behavior remain unverified |
| Screen capture / recording | Wayland selector and wf-recorder/FFmpeg are declared. Region selection source supports one selected connected output, including secondary monitors; Enter without a selection selects the configured main display and switches to full-screen recording. Dimensions are shown in the selector, not in the recording outline. GTK4 recording settings are registered in Popup Manager | The full repository Python suite ran 399 tests with 23 failures and 2 errors, including recording audio-mix coverage. Main display EDID, GTK/Wayland capture, fractional scaling, overlay exclusion, pause/resume, PipeWire audio and secondary-monitor behavior remain unverified at runtime |
| Kitty | Active Home Manager module; One Dark palette, FiraCode Nerd Font Mono at 10 pt, shell integration, tabs/panes and Yazi key handoff are configured | Kitty uses its explicit FiraCode Nerd Font Mono 10 pt setting and an explicit opaque background. It reads its local color values from `home/theme.nix`; there is currently no Stylix dependency. Nix build and actual terminal behavior / DnD are unverified |
| Yazi | Active as the only file manager; plugins, previewers, archive support, MIME openers and shared bookmarks are declared | Preview, archive operations, trash, dual-instance bookmarks, clipboard and bidirectional Kitty DnD need runtime checks |
| Zsh | Active; prompt, shell helpers, backup utilities, file-reference clipboard helpers are declared | Prompt rendering, path edge cases, backup behavior and clipboard round-trip are unverified |
| Git Key | Implementation and Home Manager integration are in the active Zsh/Git setup | Import SSH keys locally, register personal profiles and test real SSH authentication |
| VS Code | Active Home Manager module; declarative settings/keybindings/tasks, curated extensions including Makefile Tools, C17/C++17/Make/CMake templates, and global CMake Tools publication of `compile_commands.json` under each workspace `build/` directory are present; Bear is in the active development package set | Current-revision Nix evaluation/build and physical-workstation acceptance; validate Makefile Tools and Bear integration at runtime |
| Development tools | Active packages include C/C++ toolchain, JDK 25, Maven/Gradle/JDTLS, Python/uv, Node, Docker Compose, Codex and Nix tooling; rootless Docker is configured system-wide | Test rootless Docker after login, compose/build/cache; verify language workflows and Codex window/CWD behavior |
| Browsers / communications | Chrome is installed in both profiles and receives common managed policies for Atom One Dark frame color, download-location prompt, session restore and disabled built-in password saving. Bootstrap remains Chrome-only; Firefox and its Home Manager profile are Workstation-only. Firefox has a Home Manager profile with compact density, migrated navigation/tab toolbar layout, session restore, download prompt and disabled built-in password-save prompt. Its Stylix-generated Firefox Color theme has been removed temporarily. History is retained in Firefox so session restore works | Source-integrated. Seven browser-specific static regression tests passed in an isolated snapshot harness (not a full repository run). Nix parsing/evaluation/build and runtime acceptance remain pending. Chrome's restore-last-session policy disables exit-time browsing-data cleanup; no history cleanup policy is enabled while preserving session restore. Firefox history cleanup is disabled in both legacy and current preferences for the same reason. Verify Chrome policies (`chrome://policy`), save-location dialog, password prompts and session restore; verify Firefox session restore, UI layout and download prompt. Install Bitwarden extension manually in both browsers; keep profiles and credentials outside Git |
| Bluetooth | BlueZ/Blueman backend, single-glyph Waybar indicator and paired-device GTK4 view are active. The view is owned by the shared Popup Manager; the GTK3 tray host has been retired and the GTK4 tray uses the same manager | Backend/view tests are present but not executed; Nix evaluation/build and GTK4 runtime are unverified. Controller power, paired-device connection transitions, focus dismissal and monitor placement require physical-device acceptance |
| Google Drive | Active home/google-drive.nix declares the rclone/FUSE user service at `~/Data/Local/Google Drive`; mountpoint is created safely by preflight | Create OAuth client and local gdrive remote; ensure parent Syncthing `data` share ignores `Local/Google Drive`; test mount/read/write on target |
| Documents | Obsidian, Okular/document-viewer, LibreOffice and Qalculate are declared in active documents.nix. Document Viewer uses a content-addressed 256 MiB cache, 30-day expiry, `fuser`-based protection for PDFs open in Okular and a five-minute launch grace marker. Yazi offers Document Viewer and LibreOffice as Office openers. Thirteen focused tests cover conversion, cache reuse/expiry/limits, real `fuser` detection of an open file, active-file protection and fallback. Okular has an application-local `Shift+I` inversion toggle. Obsidian's Linux vault destination is `~/Data/Notes`. LibreOffice and Qalculate need no settings migration or extra configuration | Runtime-test PDF preferences and `Shift+I`, representative Office fidelity and both Yazi openers; recover the actual Obsidian vault and test it on a copy |
| Storage | Active home/storage.nix installs VeraCrypt and qBittorrent, enables Syncthing with loopback-only GUI, no tray, watcher enabled and one-hour rescan defaults; device and complete folder definitions remain GUI-managed. VeraCrypt and qBittorrent are package-only with default application settings | Pair the single Android peer locally; create `data` (workstation Send Only / phone Receive Only) and `notes` (Send & Receive on both) at the confirmed paths; write user-owned ignore rules and test on disposable copies first |
| Multimedia packages | Active home/multimedia.nix declares MPD/rmpc, OBS Studio, GIMP, Parabolic and yt-dlp. MPD user service uses ~/Music and PipeWire PulseAudio output; mpd-mpris is enabled. The two-pane GTK4 Music Manager is registered in Popup Manager. mpv/nsxiv and FFmpeg/wf-recorder remain Yazi/recorder dependencies | MPD service, MPRIS bridge and Music Manager are source-integrated; initial library indexing, playback, MPRIS discovery, audio routing and Nix evaluation/build still need runtime acceptance. OBS/GIMP settings and Parabolic state are not migrated; Shotcut remains conditional |
| Theme / icons / cursor | Stylix is temporarily absent from the active Flake and Home Manager graph. The local `home/theme.nix` palette remains for manually styled applications; cursor recoloring, Papirus icons, direct font packages, Dconf and `/etc/workstation/theme` remain declared | Revisit Stylix after Workstation installation is stable; restore and validate individual targets without duplicate option ownership. The approved `theme list/current/<theme-id>` activation command and per-theme Flake outputs are not implemented; they depend on the future physical workstation output and must not target `audit` |


### Popup System — source integration status

**Architecture:** [docs/popup-system-architecture.md](docs/popup-system-architecture.md) defines the shared GTK4 Popup Manager, versioned Unix-socket IPC, popup lifecycle, monitor/work-area geometry, view ownership and staged migration. The active Home Manager Waybar module declares one manager process and one popup surface.

**Source-integrated stages at the current branch tip:**
- **Stages A/B — manager and geometry:** Unix-socket protocol/transport, registered view lifecycle, Sway work-area queries, output-relative placement, focus/dismissal and generation-safe content/geometry updates.
- **Stage C — Bluetooth:** paired-device quick panel with BlueZ backend, power/connect/disconnect actions, progress/error states and internal scrolling.
- **Stage D — system tray:** GTK4 StatusNotifierItem host/model and drawer, bounded D-BusMenu actions, persisted manual visibility/order, drag/drop, per-output automatic overflow based on live available bar width, and refresh of open menus on `LayoutUpdated` / `ItemsPropertiesUpdated`. The legacy GTK3 tray host has been removed.
- **Stage E, views 1–6:** output audio, microphone with live PipeWire PulseAudio RMS metering, brightness, power profile, timer, calendar, screen-recording settings, two-pane MPD Music Manager and Network Manager. Domain backends remain separate from the popup shell.

**Tests:** focused protocol, transport, manager, geometry, Sway, Bluetooth, tray, timer, music, network, recording-settings, Waybar integration and microphone RMS tests are present. The recording tests cover selection on secondary outputs, negative monitor origins, output-boundary validation, keyboard focus transfer and the main-screen fallback mode. The latest full Python suite run in CI on `e85128c` ran 400 tests, with 21 failures and 2 errors. The suite has been exercised but is not green; failing cases must be separated into code defects and outdated assertions before accepting the Workstation profile.

**Not verified:** full-checkout application and C++ compilation of the new Waybar 0.16.0 patch; Nix parsing/evaluation/build on the current revision; GTK4 Layer Shell behavior; popup focus/placement under real Sway sessions; SNI registration, live D-BusMenu events, automatic overflow under real bar layouts, microphone capture against real PipeWire sources, and other physical-device behavior. Source integration is not runtime acceptance.

**Remaining popup work:** source implementation is complete; automated tests, full-checkout patch/build, Nix evaluation/build and physical Sway/device acceptance remain. Network Manager is source-integrated as Stage E view group 6. See [docs/popup-system-architecture.md](docs/popup-system-architecture.md) for details.

The `verified_code_revision` field above is intentionally unchanged. The evaluation-only `nixosConfigurations.audit` and `nixosConfigurations.bootstrap-check` must never be booted or activated.

### Bootstrap profile — GRUB baseline historically validated; Bootstrap v2 desktop source integrated; current validation and physical acceptance pending

The repository exports `nixosModules.bootstrap`, `nixosModules.workstation`, `nixosModules.host`, the host-only `nixosModules.boot` module and matching Home Manager profiles. Bootstrap composes Base, the minimal Wayland Desktop and shared managed Chrome policy; it excludes Workstation-only configuration management, theme resources and development services. Base includes system/network settings, PipeWire/Bluetooth, firmware and system-level Amnezia VPN integration. The Bootstrap Home Manager profile now has a separate v2 desktop implementation: `home/bootstrap-sway.nix`, `home/bootstrap-waybar.nix`, shared Kitty/Zsh modules, Chrome, Vicinae, Thunar, NetworkManager applet and the `bootstrap-apply` helper. This source is not yet evaluated, built or runtime-accepted.

Workstation independently composes Base, Desktop and shared managed Chrome policy, then adds configuration management, theme resources and development system services. The machine-local wrapper adds the same host identity, physical boot policy and generated hardware used by Bootstrap. Workstation does not import Bootstrap. Its Home Manager profile remains the full user environment.

Bootstrap keeps the existing Windows EFI System Partition mounted at `/efi`, uses a separate 1 GiB FAT32 NixOS ESP mounted at `/boot`, and stores the Linux root as ext4 inside a LUKS2 container mapped at `/dev/mapper/cryptroot`. The LUKS passphrase is requested by the initrd at each NixOS boot. GRUB is installed only to the NixOS ESP. It uses a hidden three-second timeout, reveals its graphical menu with Esc or Shift, saves the last selected entry, and retains up to five NixOS generations. The explicit Windows EFI menu entry uses UUID `BDF5-6166`, observed on the mounted `/efi`; OS Prober is disabled. On first installation, an idempotent post-install hook sets `windows` as the initial saved default. Physical firmware behavior and saved-entry persistence still require acceptance.

The machine-local template `hosts/bootstrap/flake.nix` composes the installer-generated hardware configuration, host identity and physical GRUB/UEFI policy with either Bootstrap or Workstation; the two profiles do not import boot policy themselves. The private checkout lives at `/etc/nixos/workstation`, inside the machine-local Flake root; `~/Data/Projects/nixos` is a relative symlink to that same checkout. Its `workstation` Flake input is `path:./workstation`, which is allowed in pure evaluation and needs no persistent GitHub token. The installer obtains the private source with a user-provided SSH key or a short-lived read-only GitHub token; credentials are not stored in the repository, Nix configuration or remote URL.

The account password is set locally before the first Ly login. LUKS2 root support is recorded in the approved requirements and installation guide; the generated machine-local `hardware-configuration.nix` must contain the physical LUKS UUID and mount `/` from `/dev/mapper/cryptroot`. The preflight checker validates the opened crypt device, its backing LUKS partition and the matching NixOS LUKS declaration. These LUKS changes still require current-revision CI and physical laptop acceptance.

**Installation guide:** [docs/bootstrap.md](docs/bootstrap.md) contains Windows/BitLocker preparation, the UEFI partition contract, SD ISO boot, private repository checkout, machine-local Flake setup, generated hardware configuration, `bootstrap-preflight`, install commands and first-boot network/VPN/ChatGPT instructions.

**Preflight utility:** `scripts/bootstrap/preflight.py` implements a read-only pre-install checker. It identifies block devices with `lsblk`, inspects exact mountpoints with `findmnt`, checks both ESP and Linux-filesystem GPT types, verifies all three partitions are distinct and belong to one internal disk, checks that the ESP UUIDs differ, checks the Windows Boot Manager specifically on `/efi`, and verifies the generated UUID references, private Git checkout, local Flake lock and user symlink before Nix evaluation and build dry-run. It contains no partitioning, formatting, mount/unmount or install commands. The GRUB revision defines 19 preflight unit tests plus 12 Bootstrap configuration tests (31 total); all 31 passed in the latest dedicated CI run.

**Previous baseline validation (before GRUB migration):** [run 52556824137](https://github.com/eiwosq/nixos/actions/runs/52556824137), commit `bfbab8e7c33ee1dd10b98278b85342a33a1eedc5`, passed Python compile, its 30 focused tests, Nix parsing, synthetic Bootstrap evaluation/build-plan/full closure build, machine-local Git checkout fixture, relative symlink verification, local Flake lock, machine-local evaluation/build-plan and complete closure build. That revision used systemd-boot and is historical evidence only; it does not validate the current GRUB source.

**Current GRUB validation — passed on the recorded revision:** [run 52560792728](https://github.com/eiwosq/nixos/actions/runs/52560792728), merge commit `455823ea30d3c2d1212d2d5047a1c4bcffab4780`, passed Python compilation, all 31 focused tests, Nix parsing, synthetic evaluation/build-plan, machine-local Git clone and relative symlink fixture, Flake lock, machine-local evaluation/build-plan, and complete machine-local Bootstrap closure build. This is historical repository-level validation, not validation of current HEAD or physical laptop acceptance. Never boot or activate `nixosConfigurations.bootstrap-check`.

**Still pending outside the code build:** confirm whether the prior D: data has been backed up or intentionally discarded; create the real SSD partitions only in verified unallocated space; create and open the LUKS2 root container; generate and review the actual `hardware-configuration.nix`; run `bootstrap-preflight` against the mounted laptop disk; install and test GRUB plus both OS entries; verify BitLocker recovery, first login, Wi-Fi, VPN, Chrome/ChatGPT and Sway workspaces.

## 4. Application scope and migration order

The agreed order is:

1. **Finish the desktop foundation** — resolve remaining code-level Waybar gaps and finish the desktop source audit. Separate automated validation from physical-device checks.
2. **Selected multimedia package dependencies** — declared in the active profile; this is not a separate settings-migration project. Do not import home/media.nix wholesale.
3. **Documents and storage** — document packages and the package-only viewer are active; Syncthing, VeraCrypt and qBittorrent are declared selectively in home/storage.nix. Obsidian vault selection, Syncthing pairing/folders and Google Drive OAuth remain local setup and runtime acceptance tasks. VeraCrypt and qBittorrent need no settings migration.
4. **Physical host preparation** — create the actual workstation output after hardware/boot information is collected.
5. **Final Windows-to-NixOS coverage audit** — classify each application/function as active, replaced, manual setup, excluded or pending. Windhawk has already been reconciled and must not be re-audited without a specific reason.

Browser and communication packages are already declared. Do not create a duplicate migration phase for them. Git Key and Google Drive code are already present; only local identity/OAuth setup remains. No secrets, private keys, tokens, browser sessions, VPN profiles or pairing identities belong in Git.

## 5. Multimedia packages and ownership

The legacy `home/media.nix` remains **inactive** and must not be imported wholesale. It contains old service/application settings, first-launch configuration seeds, X11 capture code and explicitly excluded software.

The active multimedia module is `home/multimedia.nix`, imported by `home/workstation.nix`. It declares:
- `mpd` and `rmpc` — packages plus a per-user MPD service with `~/Music` as its library path, automatic library updates and a PipeWire PulseAudio output. The `mpd-mpris` bridge is enabled. Home Manager creates the music directory; the contents and initial library scan remain user/runtime work.
- `obs-studio` — application package only. Legacy OBS profiles/scenes and Windows device identifiers are not activated.
- `gimp` — application package only. The legacy first-launch configuration seed is not activated.
- `parabolic` and `yt-dlp` — application and CLI packages. The opaque Windows Parabolic database is not imported.

Already covered elsewhere:
- `mpv` and `nsxiv` are Yazi optional runtime dependencies and are used by its MIME openers; no separate package declaration is required.
- `ffmpeg`/headless FFmpeg and `wf-recorder` are owned by the active Yazi preview and Wayland recording dependencies. Do not add a duplicate global multimedia module for them.

Deferred / excluded:
- Shotcut remains conditional and is not installed unless it is confirmed to be still required.
- HandBrake, Flameshot and maim are excluded. Do not reintroduce the legacy X11 screenshot/capture script.
- No legacy MPD/OBS/GIMP/Parabolic settings or mutable application state are activated. The MPD service and MPRIS bridge above are intentional new declarations; legacy OBS/GIMP/Parabolic services and profiles remain inactive.

Package attribute names were checked against the repository's pinned Nixpkgs revision. Nix evaluation/build and GUI/runtime acceptance remain pending.

## 6. Documents and storage

The active document module is `home/documents.nix`. It declares Obsidian, Okular, LibreOffice, Qalculate and the `document-viewer` conversion wrapper. Obsidian's Linux vault destination is confirmed as `~/Data/Notes`, the same directory as the Syncthing `notes` share. The supplied Windows export contains only the old `D:\Obsidian` registration, not the vault contents or its full `.obsidian` folder; do not reuse its vault ID or create an empty vault over the target. Once the actual notes have been safely placed there, register that existing folder through Obsidian's **Open folder as vault** action and test a copy before live synchronization. LibreOffice and Qalculate are package-only from a migration perspective: no settings are imported or configured; Qalculate is left at defaults because it has not been used before. No package work is outstanding; PDF/Office conversion, reading preferences and representative document workflows require target runtime acceptance.

The active storage module is `home/storage.nix`. It declares:
- Syncthing user service, local Web UI at `127.0.0.1:8384`, no tray, filesystem watcher enabled, 10-second watcher delay and 3,600-second rescan defaults for newly added folders. `overrideDevices` and `overrideFolders` are false; the phone and complete folder definitions remain GUI-managed.
- VeraCrypt package only; no container migration, password history, privilege changes or application-specific settings.
- qBittorrent package and BitTorrent/magnet MIME associations; no profile migration or custom application settings.

The confirmed Syncthing shares are `data` at `~/Data` and `notes` at `~/Data/Notes`; `Inbox/Shared` is not a separate share. The approved directions are workstation `data` = `sendonly` / phone `data` = `receiveonly`, and `notes` = `sendreceive` on both peers. Only one Android phone is planned as a remote peer. Its Device ID stays outside Git. Do not declare partial folder objects in Nix: the pinned Home Manager implementation POSTs each declared folder as a complete object, so a declaration without its device association can overwrite the GUI-managed share configuration. The user will maintain `.stignore` manually; the parent share must exclude the nested Notes directory and Google Drive mount. Syncthing documents nested shares as possible but unsupported and not recommended.

Google Drive is now declared at `~/Data/Local/Google Drive`. Its mountpoint is inside the Syncthing `data` root and must be excluded by the user-maintained `.stignore`; OAuth setup and runtime mount/read/write acceptance remain outstanding.

Yazi is still the only file manager/archive UI. The existing RAR-capable 7-Zip integration is sufficient; Xarchiver and its MIME overrides are excluded.

See `docs/storage.md` for pairing, folder and acceptance procedures.

## 6. Immediate known gaps

### Newly approved system utilities and GUI requirements — mixed implementation status

The following items have different implementation states. Each bullet describes the current state; a declaration in Nix does not imply successful evaluation, build, setup or runtime acceptance.

- **Bluetooth:** BlueZ, Blueman, the paired-device backend, the Waybar single-glyph indicator and GTK4 quick panel are declared in active modules. The panel lists only paired devices, supports adapter power and connect/disconnect, and leaves discovery/pairing to blueman-manager. The Bluetooth panel and tray overflow share one popup lock. Tests, Nix build, GTK4 focus/positioning and physical controller behavior remain unverified.
- **Removable storage:** UDisks2 and udiskie are not active. Planned design: a tray menu and notifications for manual mount/unmount/safe eject, with automount disabled initially. Browse mounted volumes in Yazi; do not add another file manager.
- **Camera:** KDE Kamoso is selected for webcam preview, photos and video recording. It is not a privacy dashboard and does not replace the existing camera status indicator.
- **Microphone recording:** Audacity is selected for microphone/audio recording and editing. Existing Waybar mute/input controls and the separate screen recorder remain distinct.
- **Advanced audio:** Qpwgraph is only an optional candidate if normal PipeWire control through Waybar and pavucontrol proves insufficient.
- **Display settings:** a Windows-like GUI with draggable monitor rectangles is approved for a later phase. It must control relative logical positions (and thus pointer transitions), resolution/refresh, scale, rotation and enable/disable, with preview/confirmation and automatic rollback. It must integrate with the existing EDID-based `workstation-display` state/backend; `nwg-displays` must not be dropped in unchanged if it creates a parallel connector-based config source.


- UDisks2 and udiskie are not active; the selected future behavior is explicit manual mount/unmount/safe eject through a tray menu, with Yazi remaining the only file manager.
- KDE Kamoso and Audacity are approved package-only additions for camera use and microphone recording, respectively; neither is currently declared in the active profile.
- Waybar resource thresholds, icon-only Docker states and custom network-rate formatting are implemented in the active source. The active Waybar behavior is covered by `tests/test_waybar.py`, `tests/test_waybar_music.py`, `tests/test_waybar_modules.py`, `tests/test_waybar_nix.py`, `tests/test_waybar_resources.py` and `tests/test_waybar_status.py`; the suite has not yet been run against the current revision.
- The obsolete `tests/test_panel.py` was removed in `36055dd` after CI exposed three assertions against the inactive legacy Polybar panel. `tests/test_audio_menu.py` has now also been removed because it exercised the inactive `scripts/polybar` audio menu; the active Waybar audio behavior remains covered by `tests/test_waybar.py` and `tests/test_waybar_modules.py`. Legacy Polybar scripts remain inactive and were not changed.
- `tests/test_storage_nix.py` covers active imports, selected packages, Syncthing defaults, Google Drive's shared mount path and shell quoting, and Yazi-only archive ownership; it has not yet been executed.
- `tests/test_okular_shortcut.py` covers the patched inversion action, active package use by Okular and document-viewer, and the existing initial reading preferences; it has not yet been run in CI. `tests/test_documents.py` adds 13 focused checks for Office conversion, content-addressed cache reuse, expiry, size limits, real `fuser` detection of an open file, launch-marker cleanup and LibreOffice fallback; all 13 passed in the isolated local test run. Yazi's Office MIME rule now offers Document Viewer and LibreOffice. Nix evaluation/build and physical runtime behavior remain unverified.
- `tests/test_vscode.py` adds static regression checks for active VS Code integration, extension exclusions, task JSON and the four reusable project templates; the full repository suite has not yet run against this revision.
- C17 and C++17 starters were compiled and run; the Make starter built and ran; the CMake starter configured with Ninja, built, generated `build/compile_commands.json` and passed its CTest smoke test in the validation environment. The CMake template no longer carries project-level clangd or VS Code settings; global CMake Tools publishes the database under each workspace `build/` directory. Bear was not installed in that environment, so the `bear -- make clean all` capture command still requires runtime acceptance on the NixOS profile.
- Nix parsing/evaluation, build-plan inspection and a full audit build have not been verified on the current source revision.
- Kitty/Yazi DnD, clipboard, trash, preview/archive plugins, and several Sway/Waybar GUI workflows need runtime testing.
- Theme switching is incomplete: the current profile exports `one-dark`, but there is no `theme` command and no per-theme workstation Flake outputs. Implement this only after the real workstation host exists; `audit` must never be used as an activation target.
- The physical host does not yet have its own deployable Flake output.

See docs/waybar-audit.md for the specific Waybar source audit and docs/application-migration-plan.md for the detailed remaining work.

## 7. Validation evidence

The manual workflow is `.github/workflows/check.yml`. Its order is deliberate:

- Python compilation: `python3 -m compileall -q scripts`
- Bootstrap-only static regression tests: `python3 -m unittest discover -s tests -p 'test_bootstrap_nix.py' -v`
- Full Python suite: `python3 -m unittest discover -s tests -v`
- Flake input resolution and Nix parsing
- Bootstrap evaluation and dry-run build plan
- Larger Workstation `audit` evaluation and dry-run build plan
- Optional `full_build=true`: build Bootstrap first, then `audit`

The workflow is manual-dispatch-only. Bootstrap evaluation is intentionally before `audit`, so a failure in the larger Workstation profile cannot prevent CI from reporting whether the minimal Bootstrap target evaluates.

**Latest inspected run:** [52517328755](https://github.com/eiwosq/nixos/actions/runs/52517328755), including its retry, targeted commit `f98c37a340081ebc20b62732bc28efd7da13df17`, not current `main`. Python compilation and Nix parsing passed; the 8 Bootstrap static tests passed as part of the full suite. The complete Python suite ran 400 tests and failed with 21 failures and 2 errors. Nix evaluation stopped at `audit` because `home/zsh.nix` used removed Home Manager Git options, so the earlier workflow never reached `bootstrap-check`. Commit `394032c0138d4b1f0f2a115e884e4829a5e2fe5f` migrates those settings to `programs.git.settings`, but no run has validated that fix or the Bootstrap Nix target yet. Commit `695dc32` reorders the workflow and adds a separate Bootstrap test step. A new manual run on current `main` is still required.

Do not advance `verified_code_revision` based on this run. A successful build of either evaluation-only output would not make it bootable or deployable.
## 8. Document authority

Use each file only for its defined role:

| File | Role | Is it current status? |
|---|---|---|
| PROJECT_STATUS.md | Current implementation, active imports, known gaps, validation state | **Yes — authoritative** |
| AGENTS.md | Mandatory workflow and project constraints | Instructions |
| docs/requirements.md | Approved user intent and non-negotiable choices | Requirements, not implementation proof |
| docs/application-migration-plan.md | Ordered remaining application work | Current plan; verify against this status |
| docs/application-migration.md | Windows settings/source inventory and migration decisions | Source map, not current state |
| docs/implementation.md, docs/stage-2-1.md, docs/stage-2-2.md | Detailed implementation notes and history | Evidence; check current source before asserting status |
| docs/audit.md | Detailed technical checks and validation checklist | Evidence/checklist, not sole status source |
| docs/windows-coverage-audit.md | Dated Windows coverage snapshot | Historical snapshot; known to predate Git Key and Google Drive implementation |
| docs/waybar-audit.md | Focused Waybar implementation audit | Supporting detail; this file overrides it if newer state is established |
| docs/system-settings-audit.md | Coverage of system-level settings, active owners, GUI entry points and gaps | Source-level inventory; no runtime acceptance implied |

If two documents disagree, inspect the active source/import graph and CI evidence, then update this file and the affected document. Do not carry conflicting statements forward.

## 9. Active infrastructure work — configuration management

Phases 1–4 (repository audit, tool integration, settings-store initialization and `workstation` CLI source implementation) are complete at source level. Phase 6 (operating documentation and project-status integration) is complete. The operational entry point is [`docs/workstation-cli.md`](docs/workstation-cli.md); the engineering history and validation record are in [`docs/deferred-configuration-management.md`](docs/deferred-configuration-management.md).

The active NixOS profile imports `modules/configuration-management.nix` and enables native `programs.nh` with nh cleanup disabled. The active Home Manager profile imports `home/configuration-management.nix`, declares chezmoi and a TOML-enabled Python runtime, and exposes the `workstation` launcher. The CLI implements all ten commands: `status`, `doctor`, `update`, `snapshot`, `capture`, `restore`, `preview`, `test`, `apply` and `rollback`. Safety checks include explicit host/output selection, refusal to target `audit`, untracked-Nix detection, allowlist enforcement, path/symlink/binary/hard-link/size validation, confirmations, fast-forward-only updates and operation locking. System-changing commands require the running hostname to equal `workstation`. The allowlist in `workstation.toml` remains empty; no application settings have been captured.

Phase 5 adds 44 CLI regression tests and updates the 5 static Nix integration tests. A temporary isolated harness populated from the reviewed source snapshot passed all 49 tests; Python compilation passed for the isolated workstation package. This is partial validation only. The complete repository Python suite, repository-wide compilation, Nix parsing/evaluation and builds have not been executed against a fresh checkout. No GitHub Actions run exists for the current HEAD; the workflow remains manual-dispatch-only. Do not advance `verified_code_revision` based on isolated validation.

The root repository exposes the evaluation-only `nixosConfigurations.audit`; it must never be activated. The machine-local wrapper exposes both hardware-backed `nixosConfigurations.bootstrap` and `nixosConfigurations.workstation` using the installer-generated hardware configuration. The profile-composition refactor is on branch `architecture/modular-profiles` and still requires Nix parsing, evaluation, build and physical runtime acceptance. The CLI is declared in active Home Manager source but is not yet installed or runtime-accepted on a physical workstation.


## 10. System settings coverage audit

A source-level inventory of 13 reconstructed system-settings categories is recorded in [docs/system-settings-audit.md](docs/system-settings-audit.md). It maps active NixOS/Home Manager owners, available GUI entry points, persistence boundaries and missing interfaces. The exact labels of the earlier conversational 13-category list were not preserved, so the audit explicitly documents that its category names were reconstructed from approved requirements.

Main findings:
- Network, audio, microphone, brightness and power-profile selection have partial GUI access through Waybar and specialized tools.
- Bluetooth: BlueZ/Blueman backend, single-glyph Waybar indicator and registered GTK4 paired-device view are declared in active modules. Popup Manager owns the view surface; the tray is now another GTK4 view in the same manager. Geometry, focus behavior and controller operations still need runtime acceptance.
- Display modes, scale and layout have the `workstation-display` CLI utility but no graphical editor. A Windows-like draggable monitor-layout GUI is approved, subject to integration with the existing EDID-based state/backend; monitor identity still depends on physical hardware.
- Sway window/input behavior, theme and wallpaper are primarily declarative or CLI-managed.
- Dunst is enabled in the active Home Manager module `home/sway.nix`; its runtime behavior and styling still require physical Wayland-session acceptance.
- Waybar is a quick-control surface, not a system settings center. No monolithic custom settings application is planned.

The system-settings inventory originated at HEAD `177dda5e06a98bfe6efddf242d51f80ac3797ae8`. Bluetooth implementation has since advanced: BlueZ/Blueman declarations, the paired-device backend and the GTK4 view under Popup Manager are active at source level; the GTK3 tray host has been replaced by the manager-owned GTK4 SNI drawer. Physical controller and popup runtime acceptance remain pending. This source review does not advance `verified_code_revision` and does not claim Nix evaluation, builds or physical runtime acceptance.
