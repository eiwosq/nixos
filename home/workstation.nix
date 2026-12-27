{ pkgs, ... }:
{
  imports = [
    ./desktop-wayland.nix
    ./yazi.nix
    ./waybar.nix
    ./zsh.nix
    ./editor.nix
    ./development.nix
    ./internet.nix
    ./connect.nix
    ./documents.nix
  ];

  home.username = "ilumjin";
  home.homeDirectory = "/home/ilumjin";

  # Stylix is imported by the NixOS integration. Keep both widget toolkits
  # explicitly enabled for the central One Dark palette.
  stylix.targets = {
    vscode.enable = true;
    gtk.enable = true;
    qt = {
      enable = true;
      platform = "qtct";
    };
  };

  # Stock Simp1e dark cursor. Its palette is the packaged Breeze-dark variant;
  # custom Atom One Dark cursor recolouring remains a separate asset task.
  home.pointerCursor = {
    package = pkgs.simp1e-cursors;
    name = "Simp1e-Breeze-Dark";
    size = 24;
    gtk.enable = true;
    x11.enable = true;
  };

  gtk.iconTheme = {
    package = pkgs.papirus-icon-theme;
    name = "Papirus-Dark";
  };

  home.stateVersion = "26.11";
}
