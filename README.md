# NixOS workstation

Personal terminal-first, keyboard-first NixOS environment for `ilumjin`, targeting a physical workstation with one or two monitors.

Approved target: NixOS 26.11 stable, x86-64, Wayland/Sway, Waybar, Kitty, Yazi as the sole file manager, Home Manager as a NixOS module, with Stylix planned for the long-term centralized Atom One Dark theme (temporarily disabled during Workstation installation). Hyprland remains a possible future alternative, not the initial target.

- [Current project status](PROJECT_STATUS.md)
- [Bootstrap architecture and installation](docs/bootstrap.md)
- [New-chat starter prompt](docs/new-chat-prompt.md)
- [Approved requirements](docs/requirements.md)
- [Theme profiles and switching](docs/themes.md)
- [Stage 2.1 implementation](docs/stage-2-1.md)
- [Stage 2.2 Sway implementation](docs/stage-2-2.md)
- [Implementation status](docs/implementation.md)
- [Project instructions](AGENTS.md)
- [Windows migration backlog](docs/windows-migration.md)
- [Application settings migration audit](docs/application-migration.md)
- [System settings coverage audit](docs/system-settings-audit.md)
- [VS Code project templates](templates/vscode/README.md)
- [Remaining application migration plan](docs/application-migration-plan.md)
- [Documents and storage setup](docs/storage.md)
- [Technical audit](docs/audit.md)
- [Profile architecture](docs/profile-architecture.md) — shared system layers and independent Bootstrap/Workstation composition
- [Workstation CLI operating guide](docs/workstation-cli.md) — commands, safe workflows, bootstrap and recovery
- [Configuration-management implementation record](docs/deferred-configuration-management.md) — source changes, tests and validation status

## Current project state

**Start with [PROJECT_STATUS.md](PROJECT_STATUS.md).** It is the single current-state summary for new chats and contributors. Follow [AGENTS.md](AGENTS.md) before making changes. The implementation and audit documents contain detailed and sometimes historical notes; they are not substitutes for the current status file.

The active system is NixOS 26.11 x86-64 with Sway, Waybar, Kitty, Yazi and Home Manager. Stylix has been removed temporarily from the active Flake and Home Manager graph while Workstation installation is stabilized; the local application palette and other manual settings remain. Bootstrap is physically installed. The machine-local wrapper under `/etc/nixos` provides both `nixosConfigurations.bootstrap` and `nixosConfigurations.workstation`. These are now independent profiles: the machine-local wrapper supplies the same hardware, host identity and physical boot policy to each, while each selects exactly one system profile and Workstation does not import Bootstrap. Workstation has not yet completed a successful activation. GRUB uses UEFI dual boot: the existing Windows ESP stays at `/efi`, a separate 1 GiB NixOS ESP is mounted at `/boot`, and GRUB uses a hidden three-second timeout with Esc/Shift menu access and saved OS selection. The Windows entry is an explicit manual EFI menuentry. Dedicated GRUB validation [52560792728](https://github.com/eiwosq/nixos/actions/runs/52560792728) passed its focused tests, evaluations, dry-runs and the machine-local Bootstrap closure build. The latest Bootstrap validation [52621337109](https://github.com/eiwosq/nixos/actions/runs/52621337109) also passed after the Flake/lock changes. Neither run validates the full Workstation target. The read-only utility is [scripts/bootstrap/preflight.py](scripts/bootstrap/preflight.py). `nixosConfigurations.audit` and `nixosConfigurations.bootstrap-check` remain evaluation-only; never boot or activate them.

The active Home Manager profile imports the Wayland desktop, Yazi, Google Drive, Waybar, Zsh, VS Code, development tools, Chrome and Firefox browser configuration plus internet/communication apps, KDE Connect, selected multimedia packages, documents and selective storage services. Git Key is included through the active Zsh/Git configuration. Google Drive's rclone/FUSE service is declared, but its personal OAuth remote still requires local setup. Git profiles require local SSH keys and profile registration.

The legacy home/media.nix remains inactive. The active home/storage.nix is a selective module for Syncthing, VeraCrypt and qBittorrent; it excludes Xarchiver and archive MIME ownership. Document packages and the conversion wrapper are active. The Obsidian destination `~/Data/Notes` is confirmed; the actual vault contents are not present in the supplied backup and must be placed there before registering the folder in Obsidian. Remaining document and storage runtime setup is described in [the migration plan](docs/application-migration-plan.md) and [storage notes](docs/storage.md).

The earlier Bootstrap baseline validation [52556824137](https://github.com/eiwosq/nixos/actions/runs/52556824137) on commit `bfbab8e` validated the previous systemd-boot configuration. The GRUB replacement is validated separately by [run 52560792728](https://github.com/eiwosq/nixos/actions/runs/52560792728) on commit `455823e`: all 31 focused tests, Nix parsing, both synthetic and machine-local evaluations/build plans, and the full machine-local system closure build passed. The larger Workstation checks remain independent and are not a Bootstrap installation prerequisite. Bootstrap is installed on the physical laptop; Windows dual-boot acceptance, BitLocker protection restoration and full Workstation runtime acceptance are still pending.

## Bootstrap

The Bootstrap profile is exported as reusable Flake modules. Bootstrap v2 source is being developed on `architecture/modular-profiles`; it has not yet been evaluated, built or activated:

- `nixosModules.host` — shared host identity and `system.stateVersion`.
- `nixosModules.bootstrap` — Base modules and the minimal Wayland Desktop; it does not contain physical bootloader settings.
- `nixosModules.boot` — this machine's GRUB/UEFI policy, imported by the machine-local host wrapper for both physical profiles.
- `homeManagerModules.bootstrap` — the Bootstrap v2 recovery desktop: independent Sway, single-output lightweight Waybar, NetworkManager applet, input-controls panel, Kitty, Zsh, Vicinae and Thunar.

Workstation is independently exported as `nixosModules.workstation` and `homeManagerModules.workstation`. Both system profiles compose the same `modules/base/` and `modules/desktop/` foundations and the shared Chrome managed-policy module. Workstation adds development, theme and configuration-management modules without importing Bootstrap; its Home Manager profile alone adds Firefox.

The machine-local wrapper template is [hosts/bootstrap/flake.nix](hosts/bootstrap/flake.nix). It consumes the installer-generated hardware configuration and the private repo checkout under `/etc/nixos/workstation`; `~/Data/Projects/nixos` is a symlink to this same checkout. The wrapper produces `nixosConfigurations.bootstrap`. The local input stays within the machine Flake tree and avoids a persistent GitHub token in Nix configuration. The read-only `bootstrap-preflight` checker is in [scripts/bootstrap/preflight.py](scripts/bootstrap/preflight.py); its installation gate is documented in [docs/bootstrap.md](docs/bootstrap.md). Do not put a guessed disk UUID or EFI configuration in the shared repository.

See [docs/bootstrap.md](docs/bootstrap.md) for the package list, workspaces, keybindings, installation workflow and validation boundaries.

Bootstrap v2 deliberately does not import the full Workstation Home Manager profile or its complex Waybar Popup Manager. It has its own lightweight Waybar and NetworkManager tray menu; Chrome is its only browser. Thunar is scoped to Bootstrap, while Workstation retains Yazi as its only file manager. Firefox, Docker and development applications remain Workstation-only. Amnezia VPN is part of the shared Base system. After Bootstrap v2 is built and activated, its changes can be applied with `bootstrap-apply build|test|switch|rollback`.

## Pre-install audit

The `audit` configuration is evaluation-only and has a deliberately invalid root device. The `bootstrap-check` configuration is also evaluation-only and uses synthetic tmpfs/ESP mounts for validation. Never boot or activate either output. Neither includes actual host storage identifiers.

```sh
nix --extra-experimental-features 'nix-command flakes' flake lock
nix --extra-experimental-features 'nix-command flakes' eval .#nixosConfigurations.audit.config.system.build.toplevel.drvPath
nix --extra-experimental-features 'nix-command flakes' eval .#nixosConfigurations.bootstrap-check.config.system.build.toplevel.drvPath
nix --extra-experimental-features 'nix-command flakes' build --dry-run .#nixosConfigurations.bootstrap-check.config.system.build.toplevel
python3 -m compileall -q scripts
```

The physical `nixosConfigurations.workstation` output is provided by the machine-local wrapper and uses the same installer-generated hardware configuration as Bootstrap. The root `audit` output remains evaluation-only and uses placeholder hardware. See [audit checklist](docs/audit.md) and [profile architecture](docs/profile-architecture.md).
