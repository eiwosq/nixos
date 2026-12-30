{ pkgs, ... }:
let
  simp1eOneDark = import ./cursor-package.nix { inherit pkgs; };
in
{
  imports = [
    ./desktop-wayland.nix
    ./configuration-management.nix
    ./yazi.nix
    ./google-drive.nix
    ./bluetooth.nix
    ./waybar.nix
    ./zsh.nix
    ./editor.nix
    ./development.nix
    ./internet.nix
    ./browsers.nix
    ./connect.nix
    ./multimedia.nix
    ./documents.nix
    ./storage.nix
  ];

  home.username = "ilumjin";
  home.homeDirectory = "/home/ilumjin";

  # Use native Home Manager GTK integration; no external theme generator.
  gtk.enable = true;

  # Recolor the Nixpkgs-generated Simp1e Xcursor images reproducibly.
  home.pointerCursor = {
    package = simp1eOneDark;
    name = "Simp1e-One-Dark";
    size = 24;
    gtk.enable = true;
    sway.enable = true;
    x11.enable = true;
  };

  gtk.iconTheme = {
    package = pkgs.papirus-icon-theme;
    name = "Papirus-Dark";
  };

  home.stateVersion = "26.11";
}
