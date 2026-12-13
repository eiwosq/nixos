{ pkgs, ... }:
let
  theme = import ./theme.nix;
in
{
  home.pointerCursor = {
    package = pkgs.bibata-cursors;
    name = "Bibata-Modern-Classic";
    size = 24;
    x11.enable = true;
    gtk.enable = true;
  };

  gtk = {
    enable = true;
    font = { name = "Noto Sans"; size = 10; };
    iconTheme = { name = "Papirus-Dark"; package = pkgs.papirus-icon-theme; };
    # A compatible dark fallback; exact One Dark GTK/Qt theme is deferred.
    theme = { name = "Adwaita-dark"; package = pkgs.gnome-themes-extra; };
    gtk3.extraConfig.gtk-application-prefer-dark-theme = true;
  };

  services.dunst = {
    enable = true;
    settings = {
      global = {
        font = "Noto Sans 10";
        frame_width = 1;
        separator_color = "frame";
        corner_radius = 0;
      };
      urgency_low = {
        background = theme.panel;
        foreground = theme.foreground;
        frame_color = theme.muted;
      };
      urgency_normal = {
        background = theme.background;
        foreground = theme.foreground;
        frame_color = theme.activeBorder;
      };
      urgency_critical = {
        background = theme.background;
        foreground = theme.foreground;
        frame_color = theme.red;
      };
    };
  };
}
