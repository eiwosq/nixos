# NixOS workstation

Personal terminal-first, keyboard-first NixOS environment for `ilumjin`, initially targeting a single-monitor virtual machine.

Target: NixOS 26.11 stable, x86-64, i3/X11, Home Manager as a NixOS module, Atom One Dark.

- [Approved requirements](docs/requirements.md)
- [Implementation status](docs/implementation.md)
- [Project instructions](AGENTS.md)

## Status

Base system, flake skeleton and initial i3/Ly desktop, WezTerm, Polybar, Zsh, file manager, editor, development, internet and media configuration implemented, not evaluated or tested. All twelve initial application stages are authored, including documents and storage. Additional Polybar integration and compatibility audit remain pending. Do not switch an installed system before evaluation and testing.

## Bootstrap (after NixOS installation)

Install NixOS 26.11 with the user `ilumjin`. Keep the installer-generated configuration and a working login. Clone this repository with your own SSH credentials (never commit them). If Git is absent, use `nix-shell -p git openssh` temporarily.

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
