# NixOS workstation

Personal terminal-first, keyboard-first NixOS environment for `ilumjin`, targeting a physical workstation with one or two monitors.

Approved target: NixOS 26.11 stable, x86-64, Wayland/Sway, Waybar, Kitty, Yazi as the sole file manager, Home Manager as a NixOS module, Stylix and a centralized Atom One Dark palette. Hyprland remains a possible future alternative, not the initial target.

- [Current project status](PROJECT_STATUS.md)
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
- [Workstation CLI operating guide](docs/workstation-cli.md) — commands, safe workflows, bootstrap and recovery
- [Configuration-management implementation record](docs/deferred-configuration-management.md) — source changes, tests and validation status

## Current project state

**Start with [PROJECT_STATUS.md](PROJECT_STATUS.md).** It is the single current-state summary for new chats and contributors. Follow [AGENTS.md](AGENTS.md) before making changes. The implementation and audit documents contain detailed and sometimes historical notes; they are not substitutes for the current status file.

The active target is NixOS 26.11 x86-64 with Sway, Waybar, Kitty, Yazi, Home Manager and Stylix/Atom One Dark. nixosConfigurations.audit is evaluation-only; there is no deployable physical workstation output yet.

The active Home Manager profile imports the Wayland desktop, Yazi, Google Drive, Waybar, Zsh, VS Code, development tools, internet/communication apps, KDE Connect, selected multimedia packages, documents and selective storage services. Git Key is included through the active Zsh/Git configuration. Google Drive's rclone/FUSE service is declared, but its personal OAuth remote still requires local setup. Git profiles require local SSH keys and profile registration.

The legacy home/media.nix remains inactive. The active home/storage.nix is a selective module for Syncthing, VeraCrypt and qBittorrent; it excludes Xarchiver and archive MIME ownership. Document packages and the conversion wrapper are active. The Obsidian destination `~/Data/Notes` is confirmed; the actual vault contents are not present in the supplied backup and must be placed there before registering the folder in Obsidian. Remaining document and storage runtime setup is described in [the migration plan](docs/application-migration-plan.md) and [storage notes](docs/storage.md).

Nix evaluation, full audit build, the expanded Python test suite and live Wayland/hardware acceptance remain unverified. The manual workflow is [.github/workflows/check.yml](.github/workflows/check.yml); its full-build option is opt-in. Never boot or activate the audit configuration.

## Bootstrap (after NixOS installation)

The target is the actual physical workstation, not the old Hyper-V VM. Install NixOS 26.11 with the user `ilumjin`, keep the installer-generated configuration and a working login, and clone this repository with your own SSH credentials (never commit them). If Git is absent, use `nix-shell -p git openssh` temporarily.

The current repository does **not** yet provide a deployable `workstation` flake output. `hosts/vm` is an isolated legacy X11 reference profile and is not exposed as a Flake output. `nixosConfigurations.audit` evaluates the hardware-independent target workstation modules with a deliberately invalid root-device placeholder. Do not copy the physical machine's hardware configuration into `hosts/vm` or use the audit output for deployment.

Keep the installer-generated `/etc/nixos/hardware-configuration.nix` and boot settings on the target machine. During the host-migration stage, create a dedicated `hosts/workstation` profile and a matching `nixosConfigurations.workstation` output. Only then should the generated hardware and boot configuration be reviewed, added to the repository and used for a build. Do not invent device identifiers or replace the installed system's boot configuration blindly.

After the Wayland target has been implemented and its evaluation/build checks pass, build the explicit workstation output, test it with `nixos-rebuild test`, and only then activate it with `nixos-rebuild switch`. Retain a working previous generation and the installer configuration. Roll back with `nixos-rebuild switch --rollback` if necessary.

Do not change stateVersion when updating Nixpkgs or Home Manager. Keep the lock file in Git. No credentials, private keys, authentication tokens, or personal files belong here.

## Pre-install audit

The `audit` configuration is evaluation-only and has a deliberately invalid root device. Never boot or activate it. It shares the application configuration but does not import real hardware or boot settings.

```sh
nix --extra-experimental-features 'nix-command flakes' flake lock
nix --extra-experimental-features 'nix-command flakes' eval .#nixosConfigurations.audit.config.system.build.toplevel.drvPath
python3 -m compileall -q scripts
```

Create a dedicated `hosts/workstation` profile and `nixosConfigurations.workstation` output only after reviewing the installer-generated hardware and boot settings. See [audit checklist](docs/audit.md).
