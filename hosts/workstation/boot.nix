{ pkgs, ... }:
{
  # Physical-host boot policy. The Windows ESP stays mounted at /efi by the
  # generated hardware configuration; GRUB itself is installed to NixOS /boot.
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

  # Hidden menu, recoverable with Esc or held Shift.
  boot.loader.timeout = 3;
}
