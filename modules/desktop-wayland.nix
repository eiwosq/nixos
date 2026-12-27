{ pkgs, ... }:
{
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
  services.displayManager = {
    defaultSession = "sway";
    ly = {
      enable = true;
      x11Support = false;
    };
  };
}
