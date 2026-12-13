{ ... }:
{
  imports = [
    ./hardware-configuration.nix
    ./boot.nix
    ../../modules/system.nix
    ../../modules/networking.nix
    ../../modules/services.nix
    ../../modules/desktop.nix
    ../../modules/files.nix
    ../../modules/development.nix
  ];

  networking.hostName = "nixos";
  # Initial installation release. Do not bump on ordinary upgrades.
  system.stateVersion = "26.11";
}
