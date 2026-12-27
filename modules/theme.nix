{ pkgs, ... }:
let
  theme = import ../home/theme.nix;
in
{
  # Stylix's GTK target expects the system Dconf service to be enabled.
  programs.dconf.enable = true;

  stylix = {
    enable = true;
    polarity = "dark";
    # Always provide a Base16 scheme explicitly. Wallpaper selection must not
    # generate or silently replace the workstation's color palette.
    base16Scheme = theme.base16Scheme;

    # Preserve the already selected workstation font families when Stylix
    # configures GTK, Qt and applications such as VS Code.
    fonts = {
      monospace = {
        package = pkgs.nerd-fonts.fira-code;
        name = "FiraCode Nerd Font Mono";
      };
      sansSerif = {
        package = pkgs.noto-fonts;
        name = "Noto Sans";
      };
    };
  };

  fonts.packages = [ pkgs.noto-fonts-color-emoji ];

  # Expose the active profile ID to future theme-management tools.
  environment.etc."workstation/theme".text = "${theme.id}\n";
}
