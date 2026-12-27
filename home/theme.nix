# Central Atom One Dark theme profile.
#
# Existing semantic roles remain stable for hand-written application adapters.
# The Base16 slots use the published OneDark scheme and reuse the matching
# semantic values below instead of maintaining a second copy of those colors.
let
  background = "#282C34";
  panel = "#21252B";
  foreground = "#ABB2BF";
  muted = "#5C6370";
  blue = "#61AFEF";
  green = "#98C379";
  red = "#E06C75";
  yellow = "#E5C07B";
  purple = "#C678DD";
  cyan = "#56B6C2";
  activeBorder = "#888888";
  inactiveBorder = "#353535";

  withoutHash = color: builtins.substring 1 6 color;

  base16Scheme = {
    slug = "atom-one-dark";
    scheme = "Atom One Dark";
    author = "Lalit Magant";
    description = "OneDark palette with the workstation semantic roles preserved";
    variant = "dark";
    system = "base16";
    base00 = withoutHash background;
    base01 = "353B45";
    base02 = "3E4451";
    base03 = "545862";
    base04 = "565C64";
    base05 = withoutHash foreground;
    base06 = "B6BDCA";
    base07 = "C8CCD4";
    base08 = withoutHash red;
    base09 = "D19A66";
    base0A = withoutHash yellow;
    base0B = withoutHash green;
    base0C = withoutHash cyan;
    base0D = withoutHash blue;
    base0E = withoutHash purple;
    base0F = "BE5046";
  };
in
{
  id = "one-dark";
  name = "Atom One Dark";
  inherit
    background
    panel
    foreground
    muted
    blue
    green
    red
    yellow
    purple
    cyan
    activeBorder
    inactiveBorder
    base16Scheme
    ;
}
