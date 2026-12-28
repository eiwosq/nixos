---
last_source_review: 2026-12-28
branch_reviewed: main
verified_code_revision: 81cd40eeb19e6b608c12fbf665e6084c08f21834
repository: eiwosq/nixos
---

# NixOS workstation — current project state

> **Read this file before every new task.** It describes the checked-in repository; it does not claim that the system was successfully built or run.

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

Target: NixOS 26.11 stable, x86-64, Wayland/Sway, Waybar, Kitty, Yazi as the only file manager, Home Manager as a NixOS module, Stylix with centralized Atom One Dark theme.

Active Flake output:

```text
flake.nix
└── nixosConfigurations.audit
    └── hosts/audit/configuration.nix
        └── modules/workstation.nix
            ├── common / theme / desktop-wayland
            └── Home Manager → home/workstation.nix
                ├── desktop-wayland.nix → sway.nix + kitty.nix
                ├── yazi.nix
                ├── google-drive.nix
                ├── bluetooth.nix
                ├── waybar.nix
                ├── zsh.nix
                ├── editor.nix
                ├── development.nix
                ├── internet.nix
                ├── connect.nix
                ├── multimedia.nix
                ├── documents.nix
                └── storage.nix
```

Only nixosConfigurations.audit exists. It is a deliberately non-deployable, evaluation-only configuration with placeholder hardware. **Never boot, activate or use nixos-rebuild switch with audit.** The physical hosts/workstation and nixosConfigurations.workstation must be created only after collecting actual hardware and boot configuration on the target machine.

## 3. Current implementation matrix

| Area | Repository state | What is still outstanding |
|---|---|---|
| NixOS host / Flake | audit output exists and imports the target profile | No physical workstation output; Nix evaluation and full build are not yet verified |
| Sway | Declared in active desktop module; window rules, workspaces, input helpers, lock/idle, display and wallpaper helpers are represented | GUI behavior, lock/suspend/resume, hotplug, keyboard layouts and physical display identity require runtime checks |
| Waybar | Active module with single-output runner, MPRIS, tray overflow, timer/stopwatch, recording, audio/brightness and device status; Waybar 0.16.0 is version-guarded with the popup geometry patch, GTK4 geometry probe and Bluetooth quick panel | The 11 patch hunks match the complete contents of the four upstream files they modify; earlier Stage 1 geometry/patch tests passed in an isolated harness. New Bluetooth tests, full-checkout git apply --check, C++ compilation, Nix evaluation/build and Sway positioning remain unverified |
| Screen capture / recording | Wayland capture and recorder are declared; region selection is limited to the configured main output; secondary overlays are click-through; recording uses wf-recorder/FFmpeg | Main display EDID must be set on target; actual GTK/Wayland capture, fractional scaling, outline exclusion and pause/resume still require runtime acceptance |
| Kitty | Active Home Manager module; One Dark, shell integration, tabs/panes and Yazi key handoff are configured | Nix build and actual terminal behavior / DnD are unverified |
| Yazi | Active as the only file manager; plugins, previewers, archive support, MIME openers and shared bookmarks are declared | Preview, archive operations, trash, dual-instance bookmarks, clipboard and bidirectional Kitty DnD need runtime checks |
| Zsh | Active; prompt, shell helpers, backup utilities, file-reference clipboard helpers are declared | Prompt rendering, path edge cases, backup behavior and clipboard round-trip are unverified |
| Git Key | Implementation and Home Manager integration are in the active Zsh/Git setup | Import SSH keys locally, register personal profiles and test real SSH authentication |
| VS Code | Active Home Manager module; declarative settings/keybindings/tasks, curated extensions including Makefile Tools, C17/C++17/Make/CMake templates, and global CMake Tools publication of `compile_commands.json` under each workspace `build/` directory are present; Bear is in the active development package set | Current-revision Nix evaluation/build and physical-workstation acceptance; validate Makefile Tools and Bear integration at runtime |
| Development tools | Active packages include C/C++ toolchain, JDK 25, Maven/Gradle/JDTLS, Python/uv, Node, Docker Compose, Codex and Nix tooling; rootless Docker is configured system-wide | Test rootless Docker after login, compose/build/cache; verify language workflows and Codex window/CWD behavior |
| Browsers / communications | Chrome, Firefox, Telegram, AmneziaVPN, Crow Translate and KDE Connect are declared in active modules | Accounts/profiles/VPN, Crow Translate shortcuts, KDE Connect pairing and transfer workflows are manual/runtime tasks; do not restart a separate migration of these apps |
| Bluetooth | BlueZ/Blueman backend and single-glyph Waybar indicator are active; the paired-device panel is a registered GTK4 view owned by the shared Popup Manager. The manager and GTK3 tray host coordinate through one session lock | Backend/view tests are present but not executed; Nix evaluation/build and GTK4 runtime are unverified. Controller power, paired-device connection transitions, focus dismissal and monitor placement require physical-device acceptance |
| Google Drive | Active home/google-drive.nix declares the rclone/FUSE user service at `~/Data/Local/Google Drive`; mountpoint is created safely by preflight | Create OAuth client and local gdrive remote; ensure parent Syncthing `data` share ignores `Local/Google Drive`; test mount/read/write on target |
| Documents | Obsidian, Okular/document-viewer, LibreOffice and Qalculate are declared in active documents.nix. Document Viewer uses a content-addressed 256 MiB cache, 30-day expiry, `fuser`-based protection for PDFs open in Okular and a five-minute launch grace marker. Yazi offers Document Viewer and LibreOffice as Office openers. Thirteen focused tests cover conversion, cache reuse/expiry/limits, real `fuser` detection of an open file, active-file protection and fallback. Okular has an application-local `Shift+I` inversion toggle. Obsidian's Linux vault destination is `~/Data/Notes`. LibreOffice and Qalculate need no settings migration or extra configuration | Runtime-test PDF preferences and `Shift+I`, representative Office fidelity and both Yazi openers; recover the actual Obsidian vault and test it on a copy |
| Storage | Active home/storage.nix installs VeraCrypt and qBittorrent, enables Syncthing with loopback-only GUI, no tray, watcher enabled and one-hour rescan defaults; device and complete folder definitions remain GUI-managed. VeraCrypt and qBittorrent are package-only with default application settings | Pair the single Android peer locally; create `data` (workstation Send Only / phone Receive Only) and `notes` (Send & Receive on both) at the confirmed paths; write user-owned ignore rules and test on disposable copies first |
| Multimedia packages | Active package-only module home/multimedia.nix declares MPD, rmpc, OBS Studio, GIMP, Parabolic and yt-dlp. mpv/nsxiv remain Yazi optional dependencies; FFmpeg/wf-recorder remain recorder/Yazi dependencies | MPD service/music path and MPRIS bridge remain separate; OBS/GIMP settings and Parabolic state are not migrated; Shotcut remains conditional. Nix evaluation/build pending |
| Theme / icons / cursor | Stylix and the single Atom One Dark palette are active; cursor recoloring and Papirus theme are declared; `/etc/workstation/theme` exposes the selected profile ID | Build and visually verify generated cursor and GTK/Qt integrations. The approved `theme list/current/<theme-id>` activation command and per-theme Flake outputs are not implemented; they depend on the future physical workstation output and must not target `audit` |


### Popup System — Stage 1: geometry and technology proof

**Shared manager architecture:** [docs/popup-system-architecture.md](docs/popup-system-architecture.md) records the single GTK4 Popup Manager, versioned Unix-socket IPC contract, shared view/window ownership, geometry and lifecycle boundaries, and staged migration. Stage A manager source is now present and declared in the active Home Manager Waybar module; both the diagnostic and Bluetooth views are registered. Bluetooth content has no toplevel window or private geometry/focus implementation; the manager owns the GTK4 surface and shares its session lock with the separate GTK3 tray host.

**Stage A — manager, IPC and diagnostic-view source added:** `scripts/waybar/popup_protocol.py` validates version-1 newline-delimited JSON requests and bounded success/error responses. `scripts/waybar/popup_transport.py` implements private per-session Unix-socket setup, stale-endpoint checks, current-UID peer verification, bounded request/response exchange and identity-checked cleanup. `scripts/waybar/popup_client.py` exposes the `workstation-popup diagnostic` and `workstation-popup bluetooth` CLI commands; `popup_manager.py` owns the GTK4 Layer Shell window, and `popup_manager_core.py` provides pure request-identity/idempotency rules. The manager is declared as `workstation-waybar-popup.service` in the active Home Manager module and starts with `sway-session.target`. Requests are handed from the socket thread to GTK via GLib's main context; the diagnostic view includes connector matching, shared geometry placement, caret, One Dark styling, Escape and focus-loss handling. `tests/test_popup_protocol.py`, `tests/test_popup_transport.py`, `tests/test_popup_manager.py` and the Waybar Nix static tests cover the source contracts. These tests have been added but have NOT been executed. The GTK3 tray remains a separate host; Bluetooth is routed through its registered content view.

**Stage B — measured geometry and work-area source partially implemented:** the manager measures diagnostic content with GTK4 `Gtk.Widget.measure()`, caps the `Gtk.ScrolledWindow` viewport to the available height, and corrects Layer Shell margins/caret after mapping using the actual allocated toplevel dimensions. If GTK allocates a size outside the usable area, it requests the constrained size with `Gtk.Window.set_default_size()`; one allocation watcher checks the result and closes the popup after five 100 ms checks if the compositor does not apply the requested size. It also rejects allocations below the GTK content minimum width or the shell's minimum height. It obtains the usable area from the visible workspace's Sway `GET_WORKSPACES` `rect`, validated against the exact output geometry. Sway output/workspace events and GDK monitor changes trigger asynchronous work-area refresh. The Sway event watcher reconnects after unexpected IPC loss and refreshes geometry immediately on reconnect. Multiple events are coalesced; stale query results cannot overwrite newer geometry or a replaced view.

View identity is separated from anchor geometry. Reopening the same registered view on the same output/module updates the existing GTK Layer Shell surface and preserves its widget/backend state; a new view still replaces it. Geometry and view callbacks use separate generations, so repositioning invalidates stale Sway queries without invalidating the current view's `notify_content_changed()` callback. View factories return a `PopupView` with an optional idempotent cleanup callback, invoked on replacement, dismissal and shutdown. The output-rebase algorithm remains a heuristic based on normalized horizontal center and bottom-edge inset, not a fresh Waybar module measurement after a layout reflow. The Bluetooth view exercises dynamic content updates with asynchronous BlueZ snapshots and power/connect/disconnect operations; the manager remeasures the content and adjusts the internal scroll viewport after results arrive. Placement already accounts for Sway's usable area, so the surface uses Layer Shell exclusive zone `-1` to avoid a second compositor-side auto-offset. Geometry, Sway IPC and static integration tests have been added but NOT executed; Nix evaluation/build and Sway runtime acceptance remain pending.

**Stage B tests added but not executed:** `tests/test_popup_geometry.py` covers usable-area bounds, top/bottom placement, negative output origins, constrained height, no-space failure and output-anchor rebasing. `tests/test_popup_sway.py` covers visible-workspace selection, malformed/out-of-bounds rectangles, bounded Sway IPC queries, stderr diagnostics and event-stream shutdown. `tests/test_popup_manager.py` covers request identity, same-view geometry changes, reposition coalescing/stale generations and idempotent view cleanup. `tests/test_waybar_nix.py` checks the active GTK/Sway integration, separate view/geometry generations, monitor remapping, bounded resize acknowledgement and allocation-watcher lifecycle.

**Status:** source implementation and active declarative integration are present; the 11 patch hunks were checked against the complete contents of all four upstream Waybar 0.16.0 files they modify. C++ compilation, Nix build and runtime acceptance remain pending.

- The pinned Waybar 0.16.0 package is overridden with `patches/waybar/0001-export-module-geometry-to-event-commands.patch`. Click and scroll child commands receive module, bar and output rectangles in compositor-global logical coordinates. The Waybar parent process environment is not modified.
- GTK4 4.24.1 + gtk4-layer-shell 1.3.0 are selected for new popup windows. The GTK3 tray overflow remains separate, but now shares a runtime popup lock with the Bluetooth quick panel.
- `workstation-popup-probe` and the Bluetooth quick panel are declared in the active Home Manager Waybar module. Both use `scripts/waybar/popup_geometry.py` for output-relative placement.

**Source-level patch check:** all 11 diff hunks matched exactly once against the complete contents of the four affected upstream source files at Waybar 0.16.0; old/new line counts matched each hunk header. This is not a literal git apply --check against a full Git checkout.

**Not yet verified:** C++ compilation, Nix evaluation/build, GTK4 Layer Shell execution, GDK connector matching, multi-monitor coordinate agreement, fractional scaling, focus-loss dismissal, layer stacking and caret alignment. The Bluetooth tests have been added but not executed. The current environment has no Nix executable or Sway session. Do not mark this stage runtime-accepted until those checks pass on the physical workstation.

**Stage C — Bluetooth source migration:** `scripts/waybar/bluetooth_view.py` provides the registered GTK4 content view. It owns only content widgets, asynchronous refresh/action workers and an idempotent cleanup callback; `bluetooth_control.py` remains the BlueZ backend. The Waybar launcher now forwards to `workstation-popup bluetooth` after asking the GTK3 tray host to close and release the shared lock. The legacy `bluetooth_popup.py` path is a compatibility shim; it no longer creates a GTK window or implements geometry/focus handling. The manager owns the window, caret, placement, Escape/focus dismissal and shared popup lock. Paired-device-only scope, power control, connection progress/failures, internal scrolling and Blueman Manager launch are retained. Source integration is declared; tests, Nix evaluation/build and physical Sway/GTK acceptance remain pending.

The `verified_code_revision` field above is intentionally unchanged. The evaluation-only `nixosConfigurations.audit` must never be booted or activated.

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

The active package-only module is `home/multimedia.nix`, imported by `home/workstation.nix`. It declares:
- `mpd` and `rmpc` — packages only. The MPD user service, final music directory, library/state setup and MPRIS bridge (`mpd-mpris`) are deferred until the music-path/service integration step.
- `obs-studio` — application package only. Legacy OBS profiles/scenes and Windows device identifiers are not activated.
- `gimp` — application package only. The legacy first-launch configuration seed is not activated.
- `parabolic` and `yt-dlp` — application and CLI packages. The opaque Windows Parabolic database is not imported.

Already covered elsewhere:
- `mpv` and `nsxiv` are Yazi optional runtime dependencies and are used by its MIME openers; no separate package declaration is required.
- `ffmpeg`/headless FFmpeg and `wf-recorder` are owned by the active Yazi preview and Wayland recording dependencies. Do not add a duplicate global multimedia module for them.

Deferred / excluded:
- Shotcut remains conditional and is not installed unless it is confirmed to be still required.
- HandBrake, Flameshot and maim are excluded. Do not reintroduce the legacy X11 screenshot/capture script.
- No legacy MPD/OBS/GIMP/Parabolic settings, services or mutable application state are activated by the package-only module.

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

The manual workflow is .github/workflows/check.yml:

- Python compilation: python3 -m compileall -q scripts
- Unit tests: python3 -m unittest discover -s tests -v
- Flake input resolution: nix flake metadata --no-update-lock-file
- Nix parse: all *.nix files via nix-instantiate --parse
- Evaluation: nix eval --no-update-lock-file --show-trace .#nixosConfigurations.audit.config.system.build.toplevel.drvPath
- Build plan: nix build --dry-run --no-update-lock-file .#nixosConfigurations.audit.config.system.build.toplevel
- Full build: opt-in full_build=true → nix build --no-link --no-update-lock-file .#nixosConfigurations.audit.config.system.build.toplevel

The workflow is manual-dispatch-only. The latest available historical run inspected during the 2026-12-27 final audit was for commit `1f241fd6f18d91604e89e9dfca9bdbce07ec26ad`: Python compilation passed, but the unit-test job failed on three obsolete `tests/test_panel.py` assertions; the Nix job passed metadata resolution, Nix parsing, audit evaluation and build-plan inspection, while the opt-in full build was skipped. `tests/test_panel.py` was removed in `36055dd898b48a9d3f6fb59d89132f07d6ae1a6b`; the legacy Polybar-specific `tests/test_audio_menu.py` was removed in `b240b0b`. The new 13-test document-viewer suite passed in an isolated local run, but the complete suite has not been run on this revision. No workflow run or status checks exist for the current revision yet. Do not treat historical CI results as current validation. A successful audit build still does not make audit bootable or deployable.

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

The repository still exposes only the evaluation-only `nixosConfigurations.audit`; it must never be activated. Phase 7 physical acceptance is blocked until the real `hosts/workstation` and `nixosConfigurations.workstation` are created from actual hardware and boot configuration. The CLI is declared in active Home Manager source but is not yet installed or runtime-accepted on a physical workstation.


## 10. System settings coverage audit

A source-level inventory of 13 reconstructed system-settings categories is recorded in [docs/system-settings-audit.md](docs/system-settings-audit.md). It maps active NixOS/Home Manager owners, available GUI entry points, persistence boundaries and missing interfaces. The exact labels of the earlier conversational 13-category list were not preserved, so the audit explicitly documents that its category names were reconstructed from approved requirements.

Main findings:
- Network, audio, microphone, brightness and power-profile selection have partial GUI access through Waybar and specialized tools.
- Bluetooth: BlueZ/Blueman backend, single-glyph Waybar indicator and registered GTK4 paired-device view are declared in active modules. Popup Manager owns the view surface and shares its popup lock with the GTK3 tray host; geometry, focus behavior and controller operations still need runtime acceptance.
- Display modes, scale and layout have the `workstation-display` CLI utility but no graphical editor. A Windows-like draggable monitor-layout GUI is approved, subject to integration with the existing EDID-based state/backend; monitor identity still depends on physical hardware.
- Sway window/input behavior, theme and wallpaper are primarily declarative or CLI-managed.
- Dunst is enabled in the active Home Manager module `home/sway.nix`; its runtime behavior and styling still require physical Wayland-session acceptance.
- Waybar is a quick-control surface, not a system settings center. No monolithic custom settings application is planned.

The system-settings inventory originated at HEAD `177dda5e06a98bfe6efddf242d51f80ac3797ae8`. Bluetooth implementation has since advanced: BlueZ/Blueman declarations, the paired-device backend and the GTK4 view under Popup Manager are active at source level; physical controller and popup runtime acceptance remain pending. This source review does not advance `verified_code_revision` and does not claim Nix evaluation, builds or physical runtime acceptance.
