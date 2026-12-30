{ pkgs, ... }:
{
  hardware.graphics.enable = true;
  security.polkit.enable = true;
  programs.dconf.enable = true;

  programs.sway = {
    enable = true;
    wrapperFeatures.gtk = true;
    xwayland.enable = true;
    extraPackages = with pkgs; [
      swayidle
      swaylock
      wl-clipboard
    ];
  };

  # The NixOS Sway module includes the shared Wayland session module, which
  # configures Polkit, swaylock PAM, XWayland and GTK/WLR portal integration.
  # The held-scroll backend creates a narrowly scoped virtual wheel with uinput.
  hardware.uinput.enable = true;

  # Hardware-agnostic keyboard remapping. Device IDs remain wildcard until
  # the actual keyboard inventory is available; no physical identifiers guessed.
  services.keyd = {
    enable = true;
    keyboards.default = {
      ids = [ "*" ];
      settings = {
        main = {
          rightalt = "leftcontrol";
          menu = "layer(nav)";
          help = "layer(nav)";
        };
        nav = {
          left = "home";
          right = "end";
          up = "pageup";
          down = "pagedown";
          backspace = "delete";
        };
      };
    };
  };

  services.displayManager = {
    defaultSession = "sway";
    ly = {
      enable = true;
      x11Support = false;
    };
  };

  fonts.packages = with pkgs; [
    noto-fonts
    noto-fonts-color-emoji
  ];
}
