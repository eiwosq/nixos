{ ... }:
{
  imports = [
    ./common.nix
    ./configuration-management.nix
    ./theme.nix
    ./desktop-wayland.nix
  ];

  networking.hostName = "nixos";
  system.stateVersion = "26.11";
}
