# NixOS workstation — current project state

> **Read this file before every new task.** It describes the checked-in repository; it does not claim that the system was successfully built or run.
>
> Last source review: **2026-12-27**  
> Branch reviewed: **main**  
> Verified code revision: **c4d33140f60b725ddb48df4e50488e414e35e0ea**  
> Repository: **eiwosq/nixos**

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
                ├── waybar.nix
                ├── zsh.nix
                ├── editor.nix
                ├── development.nix
                ├── internet.nix
                ├── connect.nix
                └── documents.nix
```

Only nixosConfigurations.audit exists. It is a deliberately non-deployable, evaluation-only configuration with placeholder hardware. **Never boot, activate or use nixos-rebuild switch with audit.** The physical hosts/workstation and nixosConfigurations.workstation must be created only after collecting actual hardware and boot configuration on the target machine.

## 3. Current implementation matrix

| Area | Repository state | What is still outstanding |
|---|---|---|
| NixOS host / Flake | audit output exists and imports the target profile | No physical workstation output; Nix evaluation and full build are not yet verified |
| Sway | Declared in active desktop module; window rules, workspaces, input helpers, lock/idle, display and wallpaper helpers are represented | GUI behavior, lock/suspend/resume, hotplug, keyboard layouts and physical display identity require runtime checks |
| Waybar | Active module with single-output runner, modules, audio/brightness controls, movable SNI overflow, timer, stopwatch and screen-recording indicator | CPU/RAM thresholds, compact Docker icon/status and custom network-rate formatting are not implemented; panel fit, popup positions and device-specific behavior need runtime checks |
| Screen capture / recording | Wayland capture and recorder are declared; region selection is limited to the configured main output; secondary overlays are click-through; recording uses wf-recorder/FFmpeg | Main display EDID must be set on target; actual GTK/Wayland capture, fractional scaling, outline exclusion and pause/resume still require runtime acceptance |
| Kitty | Active Home Manager module; One Dark, shell integration, tabs/panes and Yazi key handoff are configured | Nix build and actual terminal behavior / DnD are unverified |
| Yazi | Active as the only file manager; plugins, previewers, archive support, MIME openers and shared bookmarks are declared | Preview, archive operations, trash, dual-instance bookmarks, clipboard and bidirectional Kitty DnD need runtime checks |
| Zsh | Active; prompt, shell helpers, backup utilities, file-reference clipboard helpers are declared | Prompt rendering, path edge cases, backup behavior and clipboard round-trip are unverified |
| Git Key | Implementation and Home Manager integration are in the active Zsh/Git setup | Import SSH keys locally, register personal profiles and test real SSH authentication |
| VS Code | Active; curated extensions, settings, keybindings, tasks and language tooling are declared | Source migration is partial; reconcile remaining settings/bindings, finish project templates and verify task/debug flows |
| Development tools | Active packages include C/C++ toolchain, JDK 25, Maven/Gradle/JDTLS, Python/uv, Node, Docker Compose, Codex and Nix tooling; rootless Docker is configured system-wide | Test rootless Docker after login, compose/build/cache; verify language workflows and Codex window/CWD behavior |
| Browsers / communications | Chrome, Firefox, Telegram, AmneziaVPN, Crow Translate and KDE Connect are declared in active modules | Accounts/profiles/VPN, Crow Translate shortcuts, KDE Connect pairing and transfer workflows are manual/runtime tasks; do not restart a separate migration of these apps |
| Google Drive | home/google-drive.nix is active; rclone/FUSE mount and user service are declared | Create OAuth client and local gdrive remote; test mount/read/write on target |
| Documents | Obsidian, Okular/document-viewer, LibreOffice and Qalculate are in active documents.nix | Set actual vault path; test document conversion, reading preferences and representative office documents |
| Storage | home/storage.nix exists but is inactive | Review and integrate Syncthing, VeraCrypt and qBittorrent selectively after filesystem/path decisions; do not import wholesale because it includes Xarchiver/MIME ownership |
| Multimedia packages | home/media.nix exists but is inactive. mpv/nsxiv are included in Yazi optional runtime dependencies; FFmpeg/wf-recorder are in Wayland capture tooling | Add selected standalone packages as direct dependencies only; do not import old settings/services wholesale |
| Theme / icons / cursor | Stylix and One Dark are active; cursor recoloring and Papirus theme are declared | Build and visually verify generated cursor and GTK/Qt integrations |

## 4. Application scope and migration order

The agreed order is:

1. **Finish the desktop foundation** — resolve remaining code-level Waybar gaps and finish the desktop source audit. Separate automated validation from physical-device checks.
2. **Selected multimedia package dependencies** — account for the selected packages in active Nix dependencies; this is not a separate settings-migration project. Do not import home/media.nix wholesale.
3. **Documents and storage** — continue from docs/application-migration-plan.md. Documents already active should be verified; inactive storage services must be integrated selectively.
4. **Physical host preparation** — create the actual workstation output after hardware/boot information is collected.
5. **Final Windows-to-NixOS coverage audit** — classify each application/function as active, replaced, manual setup, excluded or pending. Windhawk has already been reconciled and must not be re-audited without a specific reason.

Browser and communication packages are already declared. Do not create a duplicate migration phase for them. Git Key and Google Drive code are already present; only local identity/OAuth setup remains. No secrets, private keys, tokens, browser sessions, VPN profiles or pairing identities belong in Git.

## 5. Multimedia: what is active and what is not

The legacy home/media.nix is **not imported**. Its old declarations include MPD/rmpc, mpd-mpris, Parabolic, yt-dlp, OBS Studio, HandBrake, FFmpeg, Flameshot, maim, Shotcut, GIMP, nsxiv and an X11 capture script. Do not use the file as an active module.

Current active/runtime ownership:
- mpv and nsxiv are included as optional Yazi dependencies/openers, not necessarily standalone global packages.
- wf-recorder and ffmpeg are dependencies of the active Wayland recording wrapper.
- Waybar uses MPRIS / playerctl; this does **not** mean MPD or rmpc are installed.
- MPD/rmpc, OBS Studio, GIMP, Parabolic/yt-dlp and Shotcut are not currently provided by an active multimedia module. Add selected packages directly to the correct active package list when executing the package step.
- HandBrake, Flameshot and maim are excluded. No legacy X11 capture code should be reintroduced.

## 6. Immediate known gaps

- Waybar CPU and memory still use stock Waybar modules without custom threshold/color behavior.
- Docker widget still shows the number of running containers; the compact count-free icon behavior has not been implemented.
- Network module still uses stock compact byte-rate placeholders; no project-specific rate formatter exists.
- The Waybar resource refinements mentioned in the previous chat have not been implemented.
- Nix parsing/evaluation and full audit build have not been proven on the current source snapshot.
- Expanded Python tests have not been proven on the current source snapshot.
- Kitty/Yazi DnD, clipboard, trash, preview/archive plugins, and several Sway/Waybar GUI workflows need runtime testing.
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

The workflow is manual-dispatch-only. Do not claim a step passed unless a corresponding successful workflow run or local command result exists. A successful audit build still does not make audit bootable or deployable.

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

If two documents disagree, inspect the active source/import graph and CI evidence, then update this file and the affected document. Do not carry conflicting statements forward.
