{ ... }:
let
  theme = import ../home/theme.nix;
in
{
  stylix = {
    enable = true;
    polarity = "dark";
    # Always provide a Base16 scheme explicitly. Wallpaper selection must not
    # generate or silently replace the workstation's color palette.
    base16Scheme = theme.base16Scheme;
  };

  # Expose the active profile ID to future theme-management tools.
  environment.etc."workstation/theme".text = "${theme.id}\n";
}
