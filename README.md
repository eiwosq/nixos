# NixOS workstation

Personal terminal-first, keyboard-first NixOS environment for `ilumjin`, targeting a physical workstation with one or two monitors.

Approved target: NixOS 26.11 stable, x86-64, Wayland/Sway, Waybar, Kitty, Yazi as the sole file manager, Home Manager as a NixOS module, Stylix and a centralized Atom One Dark palette. Hyprland remains a possible future alternative, not the initial target.

- [Approved requirements](docs/requirements.md)
- [Theme profiles and switching](docs/themes.md)
- [Stage 2.1 implementation](docs/stage-2-1.md)
- [Stage 2.2 Sway implementation](docs/stage-2-2.md)
- [Implementation status](docs/implementation.md)
- [Project instructions](AGENTS.md)
- [Windows migration backlog](docs/windows-migration.md)
- [Application settings migration audit](docs/application-migration.md)
- [Remaining application migration plan](docs/application-migration-plan.md)
- [Technical audit](docs/audit.md)

## Status

The host split is in place.

- `nixosConfigurations.audit` is evaluation-only and imports the target system profile from `modules/workstation.nix` plus `home/workstation.nix`. Stage 2.1 is implemented: Stylix is pinned to the matching 26.11 release, Atom One Dark is defined centrally in `home/theme.nix`, and VS Code/GTK/Qt targets consume it. Stage 2.2 now also includes pointer-aware window-switching code, mutable display/EDID configuration, independent wallpaper management, a generated Simp1e One Dark cursor, the approved Waybar module order/interactions and a Kitty shortcut that opens Codex in a separate Sway-managed window. Sway, Waybar, Kitty, Yazi, screenshot/recording and tray components are represented declaratively. Final Nix evaluation/build and live Wayland/hardware validation are still pending. The audit output is evaluation-only and must never be booted or activated.
- The audit target no longer imports the old i3/X11 desktop, Polybar, WezTerm or Thunar stack. Legacy application groups that still contain X11-specific settings remain withheld until their migration stages.
- `hosts/vm/configuration.nix`, `home/home.nix`, `modules/desktop-x11.nix` and `modules/files-legacy.nix` preserve the previous X11 prototype as an isolated reference. It is not exposed as a Flake output: its former boot and hardware files are absent, and no device or boot parameters have been fabricated.
- There is still no deployable physical `workstation` output. Add it only after collecting the actual machine's generated hardware and boot settings. The audit output has a deliberately invalid root device and must never be booted or activated.

The host split, theme foundation and declarative Wayland workflows are committed. Stage-specific Python tests are present for desktop configuration, pointer switching, display identity/modes and cursor recoloring, but the expanded test suite has not yet been executed. Final automated checks, full system build and physical GUI/runtime validation remain pending until integration.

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
