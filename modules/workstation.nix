{ ... }:
{
  imports = [
    ./common.nix
    ./hardware-support.nix
    ./configuration-management.nix
    ./theme.nix
    ./desktop-wayland.nix
    ./browsers.nix
  ];

  networking.hostName = "nixos";
  system.stateVersion = "26.11";
}
