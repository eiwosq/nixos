{ ... }:
{
  imports = [
    ./common.nix
    ./desktop-wayland.nix
  ];

  networking.hostName = "nixos";
  system.stateVersion = "26.11";
}
