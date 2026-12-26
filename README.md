# NixOS workstation

Personal terminal-first, keyboard-first NixOS environment for `ilumjin`, targeting a physical workstation with one or two monitors.

Approved target: NixOS 26.11 stable, x86-64, Wayland/Sway, Waybar, Kitty, Yazi as the sole file manager, Home Manager as a NixOS module, Stylix and a centralized Atom One Dark palette. Hyprland remains a possible future alternative, not the initial target.

- [Approved requirements](docs/requirements.md)
- [Implementation status](docs/implementation.md)
- [Project instructions](AGENTS.md)
- [Windows migration backlog](docs/windows-migration.md)
- [Application settings migration audit](docs/application-migration.md)
- [Technical audit](docs/audit.md)

## Status

The repository currently contains an earlier Xorg/i3/Polybar/WezTerm prototype. The approved Wayland/Sway/Waybar/Kitty + Stylix design is documented but not implemented. The last recorded CI run (50459936055) passed Python tests, pinned-input resolution, Nix parsing, evaluation of the audit derivation and a build-plan dry run; it did not perform a full build or GUI test. Important: the current `audit` output still imports the legacy i3/X11 modules, so its successful evaluation does not validate the approved Wayland target. The physical-workstation profile, Sway/Waybar migration, custom Simp1e One Dark cursor and persistent Vicinae window rules remain pending. Do not activate the prototype.

## Bootstrap (after NixOS installation)

The target is the actual physical workstation, not the old Hyper-V VM. Install NixOS 26.11 with the user `ilumjin`, keep the installer-generated configuration and a working login, and clone this repository with your own SSH credentials (never commit them). If Git is absent, use `nix-shell -p git openssh` temporarily.

The current repository does **not** yet provide a deployable `workstation` flake output. `hosts/vm` is a legacy reference profile and `nixosConfigurations.audit` is an evaluation-only configuration based on the same legacy system modules. Do not copy the physical machine's hardware configuration into `hosts/vm`, and do not run `nixos-rebuild` against `.#vm` for the physical machine.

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

Only use `.#vm` for installation after adding real hardware and boot modules. See [audit checklist](docs/audit.md).
