{ pkgs, ... }:
let
  simp1eOneDark = pkgs.runCommand "simp1e-one-dark-cursor" {
    nativeBuildInputs = [ pkgs.python3 ];
  } ''
    mkdir -p "$out/share/icons"
    cp -aL "${pkgs.simp1e-cursors}/share/icons/Simp1e-Breeze-Dark" "$out/share/icons/Simp1e-One-Dark"
    chmod -R u+w "$out/share/icons/Simp1e-One-Dark"
    python3 ${../scripts/theme/recolor_xcursor.py} "$out/share/icons/Simp1e-One-Dark/cursors"
    if [ -f "$out/share/icons/Simp1e-One-Dark/index.theme" ]; then
      sed -i 's/Simp1e-Breeze-Dark/Simp1e-One-Dark/g' "$out/share/icons/Simp1e-One-Dark/index.theme"
    fi
  '';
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
