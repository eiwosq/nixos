{ pkgs, ... }:
{
  imports = [
    ./system.nix
    ./networking.nix
    ./services.nix
    ./desktop-wayland.nix
  ];

  networking.hostName = "nixos";

  # GRUB is installed to the new NixOS ESP mounted at /boot. The existing
  # Windows ESP remains mounted separately at /efi and is never a GRUB target.
  boot.loader.grub = {
    enable = true;
    device = "nodev";
    efiSupport = true;
    useOSProber = true;
    default = "saved";
    timeoutStyle = "hidden";
    configurationLimit = 5;

    # NixOS 26.11 makes "saved" add savedefault to NixOS and OS Prober entries.
    # Seed the first saved entry from Windows once; later selections are retained.
    extraInstallCommands = ''
      set -eu
      grub_config=/boot/grub/grub.cfg
      grub_env=/boot/grub/grubenv

      windows_entry_id="$(
        ${pkgs.gnugrep}/bin/grep -m1 '^menuentry .*--class windows ' "$grub_config" |
          ${pkgs.gnused}/bin/sed -n "s/.*['\\"]\\(osprober-efi-[^'\\"]*\\)['\\"] .*/\\1/p"
      )"

      if [ -z "$windows_entry_id" ]; then
        echo "GRUB OS Prober did not create a Windows EFI menu entry; refusing to seed a non-Windows default." >&2
        exit 1
      fi

      if [ -s "$grub_env" ] &&
        ${pkgs.grub2}/bin/grub-editenv "$grub_env" list |
          ${pkgs.gnugrep}/bin/grep -q '^saved_entry='; then
        exit 0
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
  boot.kernelModules = [ "tun" ];

  hardware.graphics.enable = true;
  hardware.enableRedistributableFirmware = true;
  security.polkit.enable = true;
  programs.dconf.enable = true;

  # Install the VPN client together with its system D-Bus and service integration.
  programs.amnezia-vpn.enable = true;

  fonts.packages = with pkgs; [
    noto-fonts
    noto-fonts-color-emoji
  ];

  # Keep this aligned with the selected NixOS release. Do not change it when
  # updating the flake inputs.
  system.stateVersion = "26.11";
}
