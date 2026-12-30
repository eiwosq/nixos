{ pkgs, ... }:
{
  # System-wide facilities required by the full workstation and the temporary
  # installer profile. Host-specific bootloader and filesystem settings do not
  # belong here.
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
}
