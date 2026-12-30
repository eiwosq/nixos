{ pkgs, ... }:
{
  imports = [
    ./system.nix
    ./networking.nix
    ./services.nix
    ./desktop-wayland.nix
    ./hardware-support.nix
  ];

  networking.hostName = "nixos";

  # GRUB is installed to the new NixOS ESP mounted at /boot. The existing
  # Windows ESP remains mounted separately at /efi and is never a GRUB target.
  boot.loader.grub = {
    enable = true;
    device = "nodev";
    efiSupport = true;
    useOSProber = false;
    extraEntries = ''
      menuentry "Windows 11" --class windows --id windows {
        savedefault
        search --no-floppy --fs-uuid --set=root BDF5-6166
        chainloader /EFI/Microsoft/Boot/bootmgfw.efi
      }
    '';
    default = "saved";
    timeoutStyle = "hidden";
    configurationLimit = 5;

    # Seed the explicit Windows menu entry once; GRUB retains later user selections.
    extraInstallCommands = ''
      set -eu
      grub_env=/boot/grub/grubenv

      if [ -s "$grub_env" ] &&
        ${pkgs.grub2}/bin/grub-editenv "$grub_env" list |
          ${pkgs.gnugrep}/bin/grep -q '^saved_entry='; then
        exit 0
      fi

      windows_entry_id="windows"
      if [ -z "$windows_entry_id" ]; then
        echo "The explicit Windows EFI menu entry is missing; refusing to seed a non-Windows default." >&2
        exit 1
      fi

      if [ ! -s "$grub_env" ]; then
        ${pkgs.grub2}/bin/grub-editenv "$grub_env" create
      fi
      ${pkgs.grub2}/bin/grub-editenv "$grub_env" set "saved_entry=$windows_entry_id"
    '';
  };
  boot.loader.efi = {
    canTouchEfiVariables = true;
    efiSysMountPoint = "/boot";
  };
  # A hidden three-second timeout can be interrupted with Esc or held Shift.
  boot.loader.timeout = 3;

  # Keep this aligned with the selected NixOS release.
  system.stateVersion = "26.11";
}
