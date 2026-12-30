{ pkgs, ... }:
let
  theme = import ../home/theme.nix;
in
{
  # Desktop owns the shared session integration and base fonts. This module
  # adds only the Workstation-specific font and selected palette identifier.
  fonts.packages = with pkgs; [
    nerd-fonts.fira-code
  ];

  # Expose the selected local theme ID to workstation management tools.
  environment.etc."workstation/theme".text = "${theme.id}\n";
}
