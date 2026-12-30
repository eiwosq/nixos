# Bootstrap NixOS

Bootstrap is the small, persistent NixOS environment used to install, operate and recover the workstation while the full desktop is being developed. It is deliberately independent of the unfinished Workstation profile.

Target: NixOS 26.11, x86-64, UEFI, hostname `nixos`, user `ilumjin`, Sway and Ly. Windows 11 remains installed on the internal SSD. GRUB is installed to a new NixOS EFI System Partition at `/boot`; the existing Windows ESP stays at `/efi`. Its menu is hidden during normal startup, appears for three seconds, and can be opened with Esc or Shift.

## 1. Included system

### System layer

- NetworkManager and firewall.
- PipeWire, WirePlumber and PulseAudio compatibility.
- BlueZ and Blueman.
- Amnezia VPN through the NixOS module, including D-Bus, systemd and system DNS integration. VPN credentials and profiles remain local.
- Sway, Ly, keyd, Polkit and the NixOS Sway session integration.
- Nix flakes, weekly garbage collection and store optimisation.
- Redistributable firmware for Wi-Fi, Bluetooth and other devices.
- Noto Sans and Noto Color Emoji.
- The `ilumjin` account. Its password is set locally during installation and is never stored in Git.

Bootstrap reuses `modules/base/default.nix` and `modules/desktop/wayland.nix`. The machine-local Flake separately composes `modules/host.nix`, the physical `modules/boot.nix` policy and the installer-generated hardware configuration. Bootstrap does not import `modules/development.nix`, so Docker and the full development profile are not enabled.

### Applications

- Google Chrome — the only browser; launched automatically on workspace 1. Managed policies restore the previous session, ask for every download destination, disable Chrome password saving and apply the One Dark browser-frame color.
- Kitty — terminal, using the final Workstation Kitty configuration.
- Thunar — lightweight graphical file manager for Bootstrap only. Workstation continues to use Yazi.
- Vicinae — application launcher and clipboard history.
- Waybar — lightweight top panel; it does not use the Workstation Popup Manager.
- NetworkManager applet — standard tray menu for nearby Wi-Fi networks, signal strength, password entry and connection.
- Dunst — notifications. GTK3 (Thunar and the NetworkManager applet) and GTK4 (the input-controls panel) use the shared Atom One Dark palette through profile-owned CSS; Stylix is not enabled.
- LXQt PolicyKit agent.
- Git, OpenSSH client and the final Zsh/Oh My Posh configuration.
- Python, nixfmt, jq, ripgrep, curl, wget, rsync and the FiraCode Nerd Font.

Firefox, Yazi, Fuzzel, Vim, GCC, Docker, VS Code, Telegram, Popup Manager and the full Workstation application profile are excluded from Bootstrap. The Thunar exception is scoped to Bootstrap; it does not change Workstation's Yazi-only file-manager design.

## 2. Bootstrap workspaces

Bootstrap provides four neutral workspaces named exactly `1`, `2`, `3` and `4`. Waybar displays all four. There are no application-to-workspace rules: an application opened by the user appears on the currently active workspace. Chrome is launched automatically at login on the initial workspace 1.

| Workspace | Shortcut |
|---|---|
| `1` | Super+1 |
| `2` | Super+2 |
| `3` | Super+3 |
| `4` | Super+4 |

Additional shortcuts:

- `Ctrl+Alt+T` — open Kitty in the current workspace.
- `Super+B` — open Chrome in the current workspace.
- `Super+E` — open Thunar in the current workspace.
- `Super+Space` — open Vicinae.
- `Super+V` — open Vicinae clipboard history.
- `Alt+F4` — close the focused window.
- `Super+Shift+C` — reload the Bootstrap Sway configuration.
- `Super+arrows` — move focus; `Super+Shift+arrows` moves the focused window.
- `Super+T` — toggle floating; `Super+H` — split horizontally; `Super+Shift+V` — split vertically; `Super+W` — tabbed layout; `Super+Shift+W` — toggle split direction.
- `Super+U/P` — shrink/grow the focused window width.
- `Super+L` — lock the session.
- `Ctrl+Alt+M` — toggle mute on the current default microphone.
- Hardware audio and brightness keys control volume, mute and screen brightness.
- `Super+A` and `Super+Z` — hold to scroll up/down; `Super+Alt+A` toggles scroll speed. Mouse XButton2/XButton1 provide the corresponding held-scroll directions.
- `Ctrl+Esc` types a literal backtick; `Ctrl+Alt+Shift+T` types a tilde.
- The unmodified physical grave key (XKB keycode 49) switches between US and RU layouts; `Super+grave` toggles fullscreen.

### Top panel and Wi-Fi

The small Waybar panel sits at the top of the selected main output; a single runner instance follows output hotplug and does not create duplicate bars on secondary monitors. The saved main-output identity in `~/.config/workstation/displays.json` takes priority. Before an identity is saved, the runner prefers the built-in `eDP`/`LVDS`/`DSI` panel, then falls back to a deterministic active output. The panel displays the active workspace, NetworkManager tray icon, volume, a keyboard-glyph shortcut for system input controls, battery, keyboard layout and date/time. Click the keyboard glyph or press `Super+I` to open the GTK4 input-control panel. It has eight independent switches: Right Alt→Left Ctrl, Menu/Help navigation layers, held-scroll with Super+A/Z, speed toggle with Super+Alt+A, and held-scroll with mouse XButton2/XButton1. The choices are persisted outside the Nix store and reapplied at session start. Click the NetworkManager tray icon to open its standard menu, choose a Wi-Fi network and enter its password. No custom Workstation GTK4 Popup Manager or Workstation-specific tray-state filtering is loaded in Bootstrap.

## 3. Windows 11 dual-boot disk layout

The machine-local configuration uses GRUB in UEFI mode and keeps its files on a dedicated NixOS EFI System Partition. This leaves the existing Windows ESP untouched while giving GRUB a full 1 GiB partition for its configuration and kernel/initrd files.

| Partition | NixOS mount point | Required format / role |
|---|---|---|
| New NixOS EFI System Partition | `/boot` | FAT32, 1 GiB, GPT type GUID `c12a7328-f81f-11d2-ba4b-00a0c93ec93b` (gdisk type `EF00`). GRUB is installed here. |
| Existing Windows EFI System Partition | `/efi` | FAT32; preserve Windows Boot Manager. Never format it or install GRUB there. |
| New NixOS root partition | `/` | GPT Linux filesystem partition containing a LUKS2 container; ext4 inside `/dev/mapper/cryptroot` is mounted at `/`. Contains the system and `/home/ilumjin/Data`. |

All three partitions must be distinct and reside on the same physical GPT disk. The two ESPs must have different filesystem UUIDs. The installed configuration sets:

- `boot.loader.grub.device = "nodev"`
- `boot.loader.grub.efiSupport = true`
- `boot.loader.efi.efiSysMountPoint = "/boot"`
- `boot.loader.grub.useOSProber = false`
- `boot.loader.grub.default = "saved"`
- `boot.loader.grub.timeoutStyle = "hidden"`
- `boot.loader.timeout = 3`

NixOS 26.11's GRUB module adds `savedefault` to NixOS entries when `default = "saved"`. The configuration provides an explicit Windows EFI menu entry that searches the verified Windows ESP UUID `BDF5-6166`; OS Prober is disabled. The post-install hook seeds the initial saved entry as `windows` only when no saved entry exists; later selections are therefore retained rather than reset by system rebuilds.

During ordinary startup, GRUB stays hidden and boots the saved operating system. Press Esc or hold Shift during the three-second window to display the graphical GRUB menu. After selecting an entry, GRUB stores it as the next default. The initial saved entry is Windows 11; after the first selection, the most recently selected system becomes the default. The Windows EFI UUID was checked against the mounted `/efi` partition on the target PC.

**Encryption:** the NixOS root partition is a LUKS2 container. The ext4 filesystem lives inside the unlocked mapper device `/dev/mapper/cryptroot`; the initrd prompts for its passphrase at every NixOS boot. The separate NixOS ESP at `/boot` remains unencrypted so UEFI/GRUB can read it. Do not enable discard/TRIM passthrough by default. The existing Windows volumes keep their independent BitLocker protection.

**Do not use the SD card as the installation target.** It is only Live ISO media. Do not format, delete, resize or repurpose the Windows EFI, C: or Recovery partitions as part of installing Bootstrap. Use only space that has been deliberately made unallocated and whose previous contents are backed up or no longer needed.

## 4. Prepare Windows before booting the installer

1. Back up important data from Windows volumes.
2. Save the BitLocker recovery keys somewhere independent of the laptop. Never put them in Git or send them in chat.
3. Verify the exact GPT layout in Disk Management and identify the unallocated space intended for NixOS.
4. Suspend BitLocker protection immediately before partition and bootloader changes; do not decrypt the volumes.
5. Disable Windows Fast Startup / hibernation if dual-booting:

   ```powershell
   powercfg /h off
   ```

6. Temporarily disable Secure Boot if the chosen NixOS installer cannot boot with it enabled. Do not disable TPM or change the SSD controller mode.

For BitLocker, run in an elevated PowerShell immediately before bootloader changes:

```powershell
Suspend-BitLocker -MountPoint "C:" -RebootCount 0
```

Only suspend D: if it exists and is BitLocker-protected. Re-enable protection after testing both Windows and NixOS boots:

```powershell
Resume-BitLocker -MountPoint "C:"
```

Check the result with `Get-BitLockerVolume`.

## 5. Write the NixOS ISO to the SD card

Use Rufus in Windows:

1. Select the SD card through the USB adapter as the target device.
2. Select the official NixOS 26.11 x86-64 graphical ISO.
3. Verify the ISO SHA-256 against the value published on the NixOS download page.
4. Write the image in DD mode if Rufus asks.
5. Confirm that the selected device is the SD card; writing erases it.

Do not format any partition Windows offers to format after the write. Boot the adapter through the firmware's UEFI boot menu. If the adapter does not appear, the laptop firmware may not support booting from that reader; use a conventional USB flash drive instead.

## 6. Boot Live ISO and identify the internal SSD

Connect to the Internet in the Live environment. Open a terminal and verify UEFI mode:

```bash
test -d /sys/firmware/efi && echo "UEFI OK" || echo "STOP: Legacy mode"
lsblk -e7 -o NAME,SIZE,MODEL,TYPE,FSTYPE,LABEL,PARTLABEL,PARTTYPE,UUID,MOUNTPOINTS
sudo fdisk -l
```

Identify the internal SSD by model and capacity, not by assuming it is `/dev/nvme0n1` or `/dev/sda`. Identify the SD card separately. Do not run formatting commands until all device paths are unambiguous.

Create two new GPT partitions only inside the approved unallocated space on the internal SSD:

1. A 1 GiB EFI System Partition for NixOS, GPT type `EF00`.
2. A Linux filesystem partition for the LUKS2 root container, using the size chosen for Linux. The ext4 filesystem will be created inside the unlocked mapper device, not on this physical partition.

The partition editor must leave the existing Windows EFI, C: and Recovery partitions unchanged. If the unallocated space is split by the Recovery partition, place both new NixOS partitions in one contiguous free extent on the same disk as the Windows ESP.

To create them with the text-based partition editor, first substitute the verified internal-disk device path:

```bash
sudo cfdisk /dev/REPLACE_WITH_INTERNAL_GPT_DISK
```

Inside `cfdisk`, select only the free extent intended for Linux, create the 1 GiB partition and set its type to **EFI System**, then create the Linux root partition with type **Linux filesystem**. Review the full partition table before selecting **Write**. Quit and re-run `lsblk` to identify the new partition paths. If the displayed disk or free-space layout differs from the plan, quit without writing.

After partitioning, re-run `lsblk` and verify the new partition numbers and GPT types. Then format only the two new partitions. Substitute the exact verified paths; never guess them:

```bash
sudo mkfs.fat -F 32 -n NIXOSBOOT /dev/REPLACE_WITH_NIXOS_ESP_PARTITION
sudo cryptsetup luksFormat --type luks2 /dev/REPLACE_WITH_ROOT_PARTITION
sudo cryptsetup open /dev/REPLACE_WITH_ROOT_PARTITION cryptroot
sudo mkfs.ext4 -L nixos-root /dev/mapper/cryptroot
```

`cryptsetup luksFormat` will ask for confirmation and a passphrase interactively. Do not put the passphrase in a command, script, shell history, Git or chat. Choose a strong passphrase that you can type in the initrd keyboard layout; a passphrase made from ordinary US-layout characters avoids US/RU layout ambiguity. Keep the LUKS header intact. After opening the container, create a header backup on a separate external storage device (replace the destination with a real path on that device):

```bash
sudo cryptsetup luksHeaderBackup /dev/REPLACE_WITH_ROOT_PARTITION \
  --header-backup-file /path/on/external-storage/nixos-root-header.img
```

Store that backup separately from the laptop and do not commit or upload it publicly. Never run `mkfs` on the existing Windows EFI partition or on the physical LUKS partition.

## 7. Mount partitions and generate hardware configuration

Open the LUKS2 container, then mount the decrypted mapper filesystem. Use UUIDs from `lsblk -f` rather than relying on partition numbering:

```bash
sudo cryptsetup open /dev/disk/by-uuid/LUKS-UUID cryptroot
sudo mount /dev/mapper/cryptroot /mnt
sudo mkdir -p /mnt/boot /mnt/efi
sudo mount /dev/disk/by-uuid/NIXOS-ESP-UUID /mnt/boot
sudo mount /dev/disk/by-uuid/WINDOWS-ESP-UUID /mnt/efi
```

Verify the mounts and Windows Boot Manager before continuing:

```bash
findmnt /mnt /mnt/boot /mnt/efi
ls /mnt/efi/EFI/Microsoft/Boot/bootmgfw.efi
```

The final command must find the Windows EFI executable. If it does not, stop and identify the correct ESP; do not continue with the wrong partition.

Generate the hardware configuration from the actual mounted filesystems:

```bash
sudo nixos-generate-config --root /mnt
grep -n 'fileSystems' /mnt/etc/nixos/hardware-configuration.nix
```

The generated file must include `/`, `/boot` and `/efi`. Keep `/` as ext4 on `/dev/mapper/cryptroot`; do not point `/` at the encrypted physical partition or only at the inner filesystem UUID. Add the LUKS device declaration to the same machine-local `hardware-configuration.nix`, using the UUID of the physical LUKS2 partition:

```nix
boot.initrd.luks.devices."cryptroot" = {
  device = "/dev/disk/by-uuid/LUKS-UUID";
};

fileSystems."/" = {
  device = "/dev/mapper/cryptroot";
  fsType = "ext4";
};
```

Replace `LUKS-UUID` with the value printed by `sudo cryptsetup luksUUID /dev/REPLACE_WITH_ROOT_PARTITION`. Merge these attributes into the generated file rather than defining `fileSystems."/"` twice; keep its other generated filesystem options. NixOS 26.11 uses the systemd-based initrd by default, so the root device must be `/dev/mapper/cryptroot` matching the `cryptroot` LUKS mapping name. Preserve this machine-generated file; never replace it with a repository fixture. See the [NixOS release notes](https://nixos.org/manual/nixos/unstable/release-notes.html) and [LUKS device option](https://nixos.org/manual/nixos/stable/options.html#opt-boot.initrd.luks.devices).

## 8. Obtain the private repository and prepare its local Flake input

The repository `eiwosq/nixos` is private. The machine-local wrapper uses a local Flake input at `/etc/nixos/workstation`, keeping the source inside the outer Flake directory. This is required by Nix pure evaluation: a local `path:` input cannot escape the source tree. The familiar user path `~/Data/Projects/nixos` is a symlink to this one Git checkout.

Clone the repository inside the target's `/etc/nixos` directory. Use either an SSH key already available in the Live environment or HTTPS with a short-lived fine-grained GitHub Personal Access Token:

```bash
sudo install -d -o "$(id -u)" -g "$(id -g)" /mnt/etc/nixos/workstation
git clone https://github.com/eiwosq/nixos.git /mnt/etc/nixos/workstation
```

When Git prompts, enter the GitHub username and use the token as the password; GitHub account passwords are not accepted for Git HTTPS authentication. Grant the token only read access to the `nixos` repository and choose a short expiry. Enter it at the password prompt, not in the command line. Verify that `git remote -v` contains no token.

The NixOS user is created as the first normal user (UID 1000, group `users`, GID 100). Give it ownership of the project checkout and create the usual user-facing path as a relative symlink:

```bash
sudo chown -R 1000:100 /mnt/etc/nixos/workstation
sudo install -d -o 1000 -g 100 /mnt/home/ilumjin/Data/Projects
ln -s ../../../../etc/nixos/workstation /mnt/home/ilumjin/Data/Projects/nixos
```

The relative symlink resolves to `/mnt/etc/nixos/workstation` in the Live environment and to `/etc/nixos/workstation` after reboot. There is one physical Git checkout; the familiar `~/Data/Projects/nixos` path is its user-facing alias.

Copy the machine-local wrapper template next to the generated hardware file:

```bash
sudo install -Dm644 \
  /mnt/etc/nixos/workstation/hosts/bootstrap/flake.nix \
  /mnt/etc/nixos/flake.nix
```

The wrapper input is `path:./workstation`, which is a child directory of `/etc/nixos` and therefore remains valid in Nix pure evaluation mode. The user's `~/Data/Projects/nixos` alias points to the same checkout through the relative symlink created above. This lets Nix read the private source without a persistent GitHub access token.

Create the local lock file and evaluate the actual machine configuration:

```bash
sudo nix --extra-experimental-features 'nix-command flakes' flake lock /mnt/etc/nixos
sudo nix --extra-experimental-features 'nix-command flakes' eval --show-trace \
  /mnt/etc/nixos#nixosConfigurations.bootstrap.config.system.build.toplevel.drvPath
sudo nix --extra-experimental-features 'nix-command flakes' build --dry-run \
  /mnt/etc/nixos#nixosConfigurations.bootstrap.config.system.build.toplevel
```

Do not proceed if evaluation fails. Keep `hardware-configuration.nix` and `flake.lock` local to `/etc/nixos`; do not copy them into the Git repository.

### Run bootstrap-preflight

The repository includes a read-only installation checker. Run it as the normal Live ISO user (not through `sudo`, so Git ownership checks see the repository's actual owner):

```bash
python3 /mnt/etc/nixos/workstation/scripts/bootstrap/preflight.py --root /mnt
```

It verifies UEFI mode; the internal non-removable disk; GPT partition types for the Linux root and both distinct EFI System Partitions; exact mountpoints and filesystem types; the Windows Boot Manager file on `/efi`; unique ESP filesystem UUIDs; UUID/device references in the generated hardware configuration; the private Git remote and user-facing symlink; the local Flake lock; Nix evaluation; and a Nix build dry-run.

- Exit code `0`: every required check passed. Review the report before installation.
- Exit code `1`: at least one prerequisite failed or was skipped. Do not install; correct the reported issue and run it again.
- Use `--json` for a machine-readable report.

Example:

```bash
python3 /mnt/etc/nixos/workstation/scripts/bootstrap/preflight.py --root /mnt --json
```

The tool does not run `mount`, `umount`, `mkfs`, `parted`, `sgdisk`, `fdisk` or `nixos-install`. It does not modify partitions, filesystems, boot entries or BitLocker. Nix evaluation is read-only with respect to the Flake lock, and the build check uses `--dry-run`. A PASS report is a pre-install gate, not permission to ignore the partition labels or physical-disk identity printed by the tool.

## 9. Install and set the account password

Only after mount verification, successful evaluation and the dry-run:

```bash
sudo nixos-install --flake /mnt/etc/nixos#bootstrap
```

Set the password requested for root. Then set the password for the normal user before the first Ly login:

```bash
sudo nixos-enter --root /mnt -c 'passwd ilumjin'
```

Unmount and reboot:

```bash
sudo umount -R /mnt
sudo reboot
```

Remove the SD card when the machine powers off or before the next boot.

## 10. First boot: Windows, network, VPN and ChatGPT

On the first startup, GRUB should boot Windows 11 by default. To display the menu, press Esc or hold Shift during the hidden three-second timeout. The menu should contain NixOS and Windows Boot Manager; use the arrow keys and Enter. The selected system is saved and becomes the default on the next startup. Test both systems before re-enabling BitLocker protection. If the firmware does not start GRUB, inspect UEFI boot entries and confirm that the NixOS ESP is mounted at `/boot` and NVRAM writes were allowed during installation.

After logging into Ly:

- Chrome starts automatically on workspace 1. The four workspaces are neutral; no application is pinned to a dedicated workspace.
- Open Kitty in the current workspace with `Ctrl+Alt+T`.
- Open Thunar in the current workspace with `Super+E`.
- Open Vicinae with `Super+Space`; search for Amnezia VPN to launch it, then restore the locally saved VPN profile or subscription. VPN credentials are not in the repository.
- Connect to Wi-Fi from the NetworkManager tray icon in the top Waybar panel: select the network and enter its password. If the graphical menu is unavailable, use the terminal fallback:

  ```bash
  nmcli device wifi list
  nmcli --ask device wifi connect "SSID"
  ```

- Open ChatGPT in Chrome at https://chatgpt.com/ and sign in normally.
- The repository is already present at `~/Data/Projects/nixos`. It is not necessary to clone it again.

For subsequent Git access, import an SSH private key locally, register its public key with GitHub and switch the origin to SSH:

```bash
git -C ~/Data/Projects/nixos remote set-url origin git@github.com:eiwosq/nixos.git
ssh -T git@github.com
```

Do not put SSH keys, tokens, VPN profiles, browser state, generated hardware files or the machine-local `flake.lock` in Git.

## 11. Validation boundary

The repository exposes `nixosConfigurations.bootstrap-check` only for automated validation. It uses synthetic tmpfs and noauto mount fixtures. **Never boot or activate this output.** The actual machine-local `nixosConfigurations.bootstrap` is defined by `/etc/nixos/flake.nix` together with the installer's real `hardware-configuration.nix`.

The separate Bootstrap CI workflow parses Nix files, runs 31 focused tests (12 Bootstrap configuration tests and 19 preflight unit tests), evaluates the synthetic target, inspects its build plan, then creates a machine-local installation fixture with an actual Git clone at `/etc/nixos/workstation`, the same relative symlink used for `~/Data/Projects/nixos`, and a generated-style `hardware-configuration.nix`. It locks, evaluates, dry-runs and builds the complete machine-local Bootstrap closure. The previous systemd-boot baseline passed in [run 52556824137](https://github.com/eiwosq/nixos/actions/runs/52556824137). The GRUB replacement passed every step in [run 52560792728](https://github.com/eiwosq/nixos/actions/runs/52560792728) on merge commit `455823e`, including all 31 tests and the complete machine-local closure build. These repository checks do not verify the physical SSD layout, actual UEFI firmware installation, Windows OS Prober detection, saved-entry persistence, Wi-Fi, VPN login or GUI runtime. Those must be checked on the laptop.

The current Bootstrap installation design uses LUKS2 for the Linux root partition, with ext4 inside `/dev/mapper/cryptroot`. The LUKS passphrase is entered during every NixOS boot. The dedicated NixOS EFI partition stays unencrypted. The LUKS2-specific guide and preflight changes were added after the original GRUB validation run; they have not yet been run through the dedicated CI workflow or tested on the physical laptop. Do not proceed to formatting until the LUKS layout and current repository revision have been reviewed.


## 12. Update and recover Bootstrap

Bootstrap v2 adds the `bootstrap-apply` command to its user profile. Once the v2 profile has been built and activated, it targets only the machine-local `/etc/nixos#bootstrap` output. After updating the source checkout under `/etc/nixos/workstation`, use:

```bash
# Build without activating the new generation
bootstrap-apply build

# Temporarily activate for this boot/session; this is the recommended default
bootstrap-apply test

# Make the tested configuration the default after accepting the runtime behavior
bootstrap-apply switch

# Return to the previous NixOS generation if the new one regresses
bootstrap-apply rollback
```

Running `bootstrap-apply` without an argument is equivalent to `test`. The helper does not fetch Git changes, edit the machine-local Flake lock or activate Workstation. Keep the previous generation until the updated Bootstrap has been tested. Use `switch` only after a successful build and runtime check. This helper is present in the Bootstrap v2 source; it is not available in an already-installed older Bootstrap generation until that v2 generation is activated.
