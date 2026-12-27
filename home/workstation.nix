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

  home.stateVersion = "26.11";
}
