{ ... }:
{
  imports = [
    ./desktop-wayland.nix
    ./zsh.nix
    ./editor.nix
    ./development.nix
    ./internet.nix
    ./connect.nix
    ./documents.nix
  ];

  home.username = "ilumjin";
  home.homeDirectory = "/home/ilumjin";
  home.stateVersion = "26.11";
}
