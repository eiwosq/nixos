{ pkgs, ... }:
{
  imports = [
    ./system.nix
    ./networking.nix
    ./services.nix
    ./desktop-wayland.nix
  ];

  networking.hostName = "nixos";

  # The target machine is UEFI. The installer-generated hardware module owns
  # the ESP mount, root filesystem, initrd modules and device-specific options.
  boot.loader.systemd-boot = {
    enable = true;
    # Keep the existing Windows ESP mounted at /efi. Store NixOS generations,
    # kernels and initrds on the separate XBOOTLDR partition mounted at /boot.
    xbootldrMountPoint = "/boot";
    configurationLimit = 5;
    editor = false;
  };
  boot.loader.efi = {
    canTouchEfiVariables = true;
    efiSysMountPoint = "/efi";
  };
  # Show the Windows / NixOS selection menu at every normal boot.
  boot.loader.timeout = 5;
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
