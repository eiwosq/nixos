# NixOS profile architecture

## Goals

The repository defines reusable system and Home Manager modules. The machine-local host wrapper composes those modules with the installer-generated hardware configuration. Bootstrap and Workstation are separate deployable profiles for the same physical machine.

## Shared system layers and host policy

- `modules/base/`: common system settings, networking and services.
- `modules/desktop/`: system-level desktop integration (currently Wayland/Sway).
- `modules/host.nix`: machine identity and `system.stateVersion`.
- `modules/boot.nix`: this machine's GRUB/UEFI policy, exported separately as `nixosModules.boot`.
- `modules/browsers.nix`: common managed Google Chrome policy (Atom One Dark frame, session restore, download prompt and disabled Chrome password saving).

The host identity and boot policy are composed by the machine-local Flake alongside the generated hardware configuration. **Neither reusable profile imports `boot.nix`.** This keeps the GRUB device/EFI assumptions out of generic profile modules and makes the physical-host boundary explicit.

The repository-root evaluation targets deliberately do not import the physical boot policy: they are validation fixtures, not deployable systems.

## Profiles

### Bootstrap

`modules/bootstrap.nix` composes only:

- Base;
- minimal Wayland Desktop;
- shared Chrome policy.

Its Home Manager profile is `home/bootstrap.nix`. The current package and session contents are a baseline that will be replaced by the planned Bootstrap v2; the physical bootloader remains owned by the machine wrapper.

### Workstation

`modules/workstation.nix` independently composes:

- Base;
- Wayland Desktop;
- configuration management;
- theme resources;
- common Chrome policy;
- development system services.

Its Home Manager profile is `home/workstation.nix`, which imports the full user application and desktop configuration.

**Workstation must not import Bootstrap.** The two profiles share foundational Base and Desktop modules, not each other's profile aggregators. Each target has exactly one Home Manager profile.

## Host composition

The machine-local Flake at `/etc/nixos/flake.nix` exposes both physical targets. Each target composes the same four layers in this order:

1. Installer-generated `hardware-configuration.nix`.
2. `nixosModules.host` for host identity and `system.stateVersion`.
3. `nixosModules.boot` for the physical machine's GRUB/UEFI policy.
4. Exactly one system profile and its matching Home Manager profile.

The two targets are therefore:

- `nixosConfigurations.bootstrap`: hardware + host + boot + Bootstrap + Bootstrap Home Manager.
- `nixosConfigurations.workstation`: hardware + host + boot + Workstation + Workstation Home Manager.

The Workstation target does not include `nixosModules.bootstrap`. It can be built and tested while Bootstrap remains the currently installed generation.

The repository-root Flake exposes `nixosConfigurations.bootstrap-check` and `nixosConfigurations.audit` only for evaluation/build validation. They use synthetic or placeholder hardware and intentionally omit the physical GRUB/UEFI policy. They must never be booted or activated.

## Development and activation workflow

1. Keep Bootstrap installed as the working and recovery environment.
2. Update the private source checkout under `/etc/nixos/workstation` to the reviewed revision.
3. Make a small, coherent change.
4. Build the physical Bootstrap output, then temporarily activate it with `test`.
5. Verify the affected behavior. Use `switch` only after it is accepted.
6. Keep the previous NixOS generation available as the rollback path.

For rapid Bootstrap v2 iteration on the physical machine:

```sh
sudo nixos-rebuild build --flake /etc/nixos#bootstrap
sudo nixos-rebuild test --flake /etc/nixos#bootstrap
# After successful runtime checks:
sudo nixos-rebuild switch --flake /etc/nixos#bootstrap
```

If a switched revision introduces a regression, restore the previous generation with:

```sh
sudo nixos-rebuild switch --rollback
```

Use the same sequence with `#workstation` only when testing the separate Workstation profile:

```sh
sudo nixos-rebuild build --flake /etc/nixos#workstation
sudo nixos-rebuild test --flake /etc/nixos#workstation
sudo nixos-rebuild switch --flake /etc/nixos#workstation
```

The evaluation-only root outputs are not activation targets. The machine-local `#bootstrap` output is the fast iteration and recovery target while Bootstrap remains installed.

## Boundaries

- Hardware configuration, disk UUIDs, LUKS identifiers, filesystem mounts and physical bootloader policy remain machine-local.
- The shared boot policy is specific to the current dual-boot machine and must not be copied to another host without review.
- Home Manager remains integrated as a NixOS module. Do not create a second standalone Home Manager activation path.
- Keep mutable user data, credentials, browser profiles and VPN secrets outside the Nix store and Git.
- Stylix remains intentionally absent from the active graph until the Workstation installation is stabilized.
