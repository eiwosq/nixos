# NixOS profile architecture

## Goals

The repository defines reusable system and Home Manager modules. The physical host wrapper composes those modules with the installer-generated hardware configuration. Bootstrap and Workstation are separate deployable profiles for the same machine.

## Shared system layers

- `modules/base/`: common system settings, networking and services.
- `modules/desktop/`: system-level desktop integration (currently Wayland/Sway).
- `modules/boot.nix`: shared GRUB/UEFI boot policy for this physical machine.
- `modules/host.nix`: host identity and `system.stateVersion`.

The boot and host modules are composed by the machine wrapper, not hidden inside either profile. This keeps profile modules reusable and makes the shared hardware/boot assumptions explicit.

## Profiles

### Bootstrap

`modules/bootstrap.nix` composes:

- shared boot policy;
- Base;
- minimal Wayland Desktop.

Its Home Manager profile is `home/bootstrap.nix`, which provides the minimal graphical tools needed for recovery and development: Chrome, Kitty, Fuzzel and Yazi.

### Workstation

`modules/workstation.nix` independently composes:

- shared boot policy;
- Base;
- Wayland Desktop;
- configuration management;
- theme resources;
- managed browser policy;
- development system services.

Its Home Manager profile is `home/workstation.nix`, which imports the full user application and desktop configuration.

**Workstation must not import Bootstrap.** The two profiles share foundational modules, not each other's profile aggregators. Each target has exactly one Home Manager profile.

## Host composition

The machine-local Flake at `/etc/nixos/flake.nix` exposes both physical targets:

- `nixosConfigurations.bootstrap`: host + generated hardware + Bootstrap + Bootstrap Home Manager.
- `nixosConfigurations.workstation`: host + generated hardware + Workstation + Workstation Home Manager.

The Workstation target does not include `nixosModules.bootstrap`. This allows it to be built and tested while Bootstrap remains the currently installed generation.

The repository-root Flake exposes `nixosConfigurations.bootstrap-check` and `nixosConfigurations.audit` only for evaluation/build validation. They use synthetic or placeholder hardware and must never be booted or activated.

## Development and activation workflow

1. Keep Bootstrap installed as the working and recovery environment.
2. Change one small module or coherent feature group.
3. Evaluate and build the target profile.
4. Apply it temporarily with `nixos-rebuild test`.
5. Verify runtime behavior.
6. Commit the working change.
7. Use `nixos-rebuild switch` only after the target is accepted.

Use the machine-local wrapper when targeting the physical machine:

```sh
sudo nixos-rebuild build --flake /etc/nixos#workstation
sudo nixos-rebuild test --flake /etc/nixos#workstation
sudo nixos-rebuild switch --flake /etc/nixos#workstation
```

The evaluation-only root outputs are not activation targets.

## Boundaries

- Hardware configuration, disk UUIDs, LUKS identifiers and filesystem mounts remain machine-local.
- The shared boot policy is specific to the current dual-boot machine and must not be copied to another host without review.
- Home Manager remains integrated as a NixOS module. Do not create a second standalone Home Manager activation path.
- Keep mutable user data, credentials, browser profiles and VPN secrets outside the Nix store and Git.
- Stylix remains intentionally absent from the active graph until the Workstation installation is stabilized.
