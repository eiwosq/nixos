# Bootstrap NixOS

Bootstrap is the small, persistent NixOS environment used to install, operate and recover the workstation while the full desktop is being developed.

It deliberately does not import `modules/workstation.nix` or `home/workstation.nix`. It must remain usable when the experimental Waybar, Popup Manager or other workstation components fail.

## What is included

### System layer

- NixOS 26.11, x86-64.
- systemd-boot for the UEFI target; the installer-generated hardware module supplies the actual EFI and root filesystem mounts.
- NetworkManager and firewall.
- PipeWire, WirePlumber and PulseAudio compatibility.
- BlueZ and Blueman.
- Amnezia VPN through the NixOS module, including its D-Bus package, systemd service and system DNS integration.
- Sway, Ly, keyd, Polkit and the NixOS Sway session integration.
- Nix flakes, weekly garbage collection and store optimisation.
- Noto Sans and Noto Color Emoji.
- The existing `ilumjin` account.

The Bootstrap module reuses `modules/system.nix`, `modules/networking.nix`, `modules/services.nix` and `modules/desktop-wayland.nix`. It does not import `modules/development.nix`, so rootless Docker is not enabled.

### Applications

- Google Chrome — the only browser.
- Amnezia VPN — installed and integrated system-wide; launch it from Fuzzel. VPN profiles and credentials remain local.
- Kitty — terminal.
- Yazi — file manager.
- Fuzzel — application launcher.
- Dunst — notifications.
- LXQt PolicyKit agent.
- Git and OpenSSH client from the system module; Python, nixfmt, jq, ripgrep, curl, wget, rsync and Vim from the Bootstrap Home Manager profile.

Firefox, Waybar, Vicinae, Popup Manager, Telegram, VS Code, Docker and the full Workstation application profile are not included in Bootstrap.

## Bootstrap workspaces

At login, Bootstrap starts Chrome, Kitty and Kitty running Yazi. Chrome is matched by its native Wayland app ID (`google-chrome`); Kitty receives separate Wayland app IDs for the terminal and Yazi windows. The lightweight Swaybar shows workspace buttons only. No status command is configured, and the bar has no tray, application buttons, window titles or Alt+Tab switcher.

| Workspace | Contents | Shortcut |
|---|---|---|
| `1: CHATGPT` | Chrome | Super+1 |
| `2: TERMINAL` | Kitty | Super+2 |
| `3: FILES` | Kitty running Yazi | Super+3 |
| `4: EXPERIMENT` | Reserved for the future nested Sway window | Super+4 |

Additional shortcuts:

- `Ctrl+Alt+T` — open Kitty on the terminal workspace.
- `Super+B` — open Chrome on the ChatGPT workspace.
- `Super+E` — open Yazi in Kitty on the files workspace.
- `Super+Space` and the default `Super+D` — open Fuzzel; search for Amnezia VPN to launch it.
- `Super+Shift+Q` — close the focused window.
- `Super+Shift+C` — reload the Bootstrap Sway configuration.
- `Super+arrows` — move focus.
- `Super+Shift+arrows` — move the focused window.
- The physical grave key (XKB keycode 49) switches between US and RU layouts.

There is intentionally no application taskbar and no Alt+Tab implementation. The workspace indicator is the way to see the current Bootstrap workspace. Workspace 4 is reserved and does not start the experimental session yet.

## Why the machine-local wrapper is required

The repository exports two reusable outputs:

- `nixosModules.bootstrap` — the hardware-independent NixOS system module.
- `homeManagerModules.bootstrap` — the minimal Home Manager profile.

The repository does **not** put a guessed physical disk UUID, EFI partition or initrd module list into a public `nixosConfigurations.bootstrap`. The NixOS installer generates `/etc/nixos/hardware-configuration.nix` for the actual machine. The file `hosts/bootstrap/flake.nix` is a wrapper template: copied next to that generated file, it composes the two exported modules and creates the machine-local output `nixosConfigurations.bootstrap`.

This keeps machine-specific hardware data out of Git and prevents an accidental install against invented disk identifiers.

## Windows 11 dual-boot layout

Bootstrap is configured to coexist with the existing Windows 11 installation and show a boot menu on every normal startup. It uses `systemd-boot` with a five-second menu timeout. Because the existing Windows EFI System Partition is only about 300 MB, the layout deliberately separates the Windows ESP from NixOS boot payloads:

| Partition | Mount point in NixOS | Purpose |
|---|---|---|
| Existing Windows EFI System Partition (FAT32, about 300 MB) | `/efi` | Preserve Windows Boot Manager; install the systemd-boot EFI program here. **Never format this partition.** |
| New XBOOTLDR partition (1 GiB, FAT32, GPT type `bc13c2ff-59e6-4262-a352-b275fd6f7172`) | `/boot` | Store NixOS boot entries, kernels and initrds. |
| New NixOS root partition (ext4) | `/` | NixOS system and home data. |
| Existing Windows C:, D: and Recovery partitions | Not mounted | Preserve Windows and its data. Do not format, delete or repurpose them. |

The XBOOTLDR partition must be on the same physical GPT disk and have the Linux Extended Boot Loader GPT type. Its short `sgdisk` type code is `EA00`. The installer-generated `hardware-configuration.nix` must contain the actual `/`, `/boot` and `/efi` mount definitions. Bootstrap sets `boot.loader.efi.efiSysMountPoint = "/efi"` and `boot.loader.systemd-boot.xbootldrMountPoint = "/boot"` accordingly.

Windows Boot Manager remains on the same ESP used by systemd-boot, so systemd-boot should detect it automatically; no guessed Windows EFI device handle is added. Verify this after installation with `sudo bootctl list` and test both Windows and NixOS entries before re-enabling BitLocker protection. The timeout is five seconds; select an entry with the arrow keys and Enter.

Do not use the installation SD card as the NixOS target. It is only live installation media. The Linux root and XBOOTLDR partitions are created in unallocated space on the internal SSD, after shrinking a Windows data volume from Windows itself. Never select the whole internal disk for formatting.

For repository-level validation, the root Flake also exposes
`nixosConfigurations.bootstrap-check`. It uses
`hosts/bootstrap/check-hardware.nix`, a synthetic tmpfs root and a placeholder
`/boot` mount marked `noauto`. This target exists only for parsing,
evaluation and build-plan checks. **Never boot or activate
`nixosConfigurations.bootstrap-check`**; it is not a substitute for the
machine-local wrapper or the installer-generated hardware configuration.

## Applying Bootstrap after the initial NixOS installation

After the installer has generated `/etc/nixos/hardware-configuration.nix` and a working initial NixOS installation exists, make sure the local account `ilumjin` has a password set before using the Ly login screen. The repository deliberately stores no account password; set it locally from an administrative TTY with `passwd ilumjin` when needed.

1. Clone this repository for the development workflow, for example into `~/Data/Projects/nixos`.
2. Preserve the generated `/etc/nixos/hardware-configuration.nix`; do not replace it with a repository file.
3. Copy `hosts/bootstrap/flake.nix` to `/etc/nixos/flake.nix`.
4. In `/etc/nixos`, create the local lock file and evaluate the machine-local Bootstrap output:

   ```sh
   cd /etc/nixos
   sudo nix flake lock
   sudo nixos-rebuild build --flake .#bootstrap
   ```

5. If the build succeeds, test activation with `sudo nixos-rebuild test --flake .#bootstrap`. Keep the previous generation available.
6. After confirming login, Chrome, Kitty, Yazi, audio and VPN operation, activate persistently with `sudo nixos-rebuild switch --flake .#bootstrap`.

The exact installation and dual-boot partitioning procedure is documented separately and must be performed only after BitLocker recovery material and data backups are verified. Do not use `nixosConfigurations.audit` or `nixosConfigurations.bootstrap-check` for installation or activation.

The wrapper's `flake.lock` is local to `/etc/nixos`. Do not commit the generated hardware file, local lock file, machine identifiers, VPN profiles, credentials or browser state to the public repository.

## Validation state

The pinned Home Manager source was inspected to confirm the Sway bar option schema (`workspaceNumbers`, `trayOutput` and `statusCommand`) and that the 26.11 Home Manager state version defaults the status command to null. The pinned Nixpkgs source was inspected to confirm that `programs.amnezia-vpn` is a registered NixOS module and installs the client with D-Bus, systemd and resolved integration. A non-deployable `nixosConfigurations.bootstrap-check` output and synthetic hardware fixture are included so the manual workflow can evaluate Bootstrap without real disk identifiers.

The latest manual CI run [52533618744](https://github.com/eiwosq/nixos/actions/runs/52533618744) on `ca0d6b9` passed Nix parsing, all 8 Bootstrap static tests, Bootstrap evaluation and its build-plan inspection. The only Nix failure was later in the independent Workstation audit, due to a duplicate Kitty opacity setting; commit `2299340` removes that duplicate. The manual workflow now executes the opt-in Bootstrap derivation build immediately after the Bootstrap build-plan check, before evaluating Workstation. Select `full_build=true` to run it. The full Python suite has 21 failures and 2 errors across Workstation components; it is not a prerequisite for Bootstrap evaluation or deployment.

Still pending for Bootstrap: execute and inspect the derivation build, complete safe physical-disk preparation, and generate/verify the machine-specific hardware configuration. Full Workstation audit, full-suite repair, GUI/Swaybar runtime behavior and full Workstation activation can proceed separately. The first physical acceptance pass must confirm that the three startup applications land on their intended workspaces, that Swaybar displays only workspace buttons, and that the system VPN service connects successfully.
