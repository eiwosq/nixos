# Legacy Home Manager profile for the archived X11/i3 prototype.
# The audit and future workstation use ./workstation.nix instead.
{ ... }:
{
  imports = [
    ./appearance.nix
    ./i3.nix
    ./polybar.nix
    ./wezterm.nix
    ./zsh.nix
    ./yazi.nix
    ./editor.nix
    ./development.nix
    ./internet.nix
    ./media.nix
    ./connect.nix
    ./recording.nix
    ./documents.nix
    ./storage.nix
  ];
  home.username = "ilumjin";
  home.homeDirectory = "/home/ilumjin";
  home.stateVersion = "26.11";
}
