{ ... }:
{
  imports = [
    ./appearance.nix
    ./i3.nix
    ./wezterm.nix
  ];
  home.username = "ilumjin";
  home.homeDirectory = "/home/ilumjin";
  home.stateVersion = "26.11";
}
