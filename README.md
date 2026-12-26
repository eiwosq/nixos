# NixOS workstation

Personal terminal-first, keyboard-first NixOS environment for `ilumjin`, targeting a physical workstation with one or two monitors.

Approved target: NixOS 26.11 stable, x86-64, Wayland/Sway, Waybar, Kitty, Yazi as the sole file manager, Home Manager as a NixOS module, Stylix and a centralized Atom One Dark palette. Hyprland remains a possible future alternative, not the initial target.

- [Approved requirements](docs/requirements.md)
- [Implementation status](docs/implementation.md)
- [Project instructions](AGENTS.md)
- [Windows migration backlog](docs/windows-migration.md)
- [Technical audit](docs/audit.md)

## Status

The repository currently contains an earlier Xorg/i3/Polybar prototype. The approved Wayland/Sway/Waybar + Stylix design is recorded but not implemented yet. GitHub Actions run 50459936055 passed pinned-input resolution, Nix parsing, audit derivation evaluation, Python compilation and a dry-run build plan; this was not a full build or GUI test. Physical monitor profiles, the custom Simp1e One Dark cursor, persistent Vicinae window rules and the Wayland migration remain pending. Do not activate the prototype as the physical workstation configuration.

## Bootstrap (after NixOS installation)

Install NixOS 26.11 with the user `ilumjin`. Keep the installer-generated configuration and a working login. The existing `hosts/vm` profile describes the legacy VM prototype; it is not a ready-made physical-host profile. Create and review a host-specific profile for the actual workstation before building or activating it. Clone this repository with your own SSH credentials (never commit them). If Git is absent, use `nix-shell -p git openssh` temporarily.

Copy the installer-generated `/etc/nixos/hardware-configuration.nix` into `hosts/vm/hardware-configuration.nix`. Create `hosts/vm/boot.nix` as a NixOS module containing the boot loader settings from the generated `configuration.nix` (and any host-specific settings needed to boot). Review both files before tracking them. Do not invent device identifiers or replace the installed system's boot configuration blindly.

From the repository root:

```sh
git add hosts/vm/hardware-configuration.nix hosts/vm/boot.nix
nix --extra-experimental-features 'nix-command flakes' flake lock
git add flake.lock
sudo nixos-rebuild build --flake .#vm
```

Once the desktop is implemented and the build succeeds, test with `sudo nixos-rebuild test --flake .#vm`, then use `sudo nixos-rebuild switch --flake .#vm`. Retain a working previous generation and the installer configuration. Roll back with `sudo nixos-rebuild switch --rollback` if necessary.

Do not change stateVersion when updating Nixpkgs or Home Manager. Keep the lock file in Git. No credentials, private keys, authentication tokens, or personal files belong here.

## Pre-install audit

The `audit` configuration is evaluation-only and has a deliberately invalid root device. Never boot or activate it. It shares the application configuration but does not import real hardware or boot settings.

```sh
nix --extra-experimental-features 'nix-command flakes' flake lock
nix --extra-experimental-features 'nix-command flakes' eval .#nixosConfigurations.audit.config.system.build.toplevel.drvPath
python3 -m compileall -q scripts
```

Only use `.#vm` for installation after adding real hardware and boot modules. See [audit checklist](docs/audit.md).
