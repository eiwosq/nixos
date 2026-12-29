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

  # Stylix is imported by the NixOS integration. Keep both widget toolkits
  # explicitly enabled for the central One Dark palette.
  stylix.targets = {
    # Sway and Dunst are styled explicitly from home/theme.nix. Disable
    # Stylix's parallel generators to prevent conflicting option definitions.
    sway.enable = false;
    dunst.enable = false;
    vscode.enable = true;
    # home/kitty.nix owns FiraCode and the 10 pt size; keep Stylix colors,
    # but avoid its separate Kitty font-size definition.
    kitty.fonts.enable = false;
    gtk.enable = true;
    qt = {
      enable = true;
      platform = "qtct";
    };
  };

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
