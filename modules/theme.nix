{ pkgs, ... }:
let
  theme = import ../home/theme.nix;
in
{
  # Keep the system resources used by the Workstation profile independent
  # from any automatic theming framework.
  programs.dconf.enable = true;

  fonts.packages = with pkgs; [
    nerd-fonts.fira-code
    noto-fonts
    noto-fonts-color-emoji
  ];

  # Expose the selected local theme ID to workstation management tools.
  environment.etc."workstation/theme".text = "${theme.id}\n";
}
