# Archived Xorg/i3 VM prototype. This is intentionally not used by the
# audit or future physical-workstation Flake output.
{ ... }:
{
  imports = [
    ../../modules/common.nix
    ../../modules/desktop-x11.nix
    ../../modules/files-legacy.nix
  ];

  networking.hostName = "nixos";
  # Initial installation release. Do not bump on ordinary upgrades.
  system.stateVersion = "26.11";
}
