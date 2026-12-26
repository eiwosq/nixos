# Legacy Xorg/i3 desktop used only by the archived VM prototype.
# The approved workstation uses desktop-wayland.nix instead.
{ pkgs, ... }:
{
  services.xserver = {
    enable = true;
    windowManager.i3.enable = true;
    xkb.layout = "us,ru";
  };

  services.displayManager.ly.enable = true;
  services.displayManager.defaultSession = "none+i3";
  services.libinput = {
    enable = true;
    mouse.accelProfile = "flat";
  };

  # Remap only the right Alt key. Layout switching is handled inside i3.
  services.keyd = {
    enable = true;
    keyboards.default = {
      ids = [ "*" ];
      settings.main.rightalt = "leftcontrol";
    };
  };

  security.polkit.enable = true;
  security.pam.services.i3lock = {};
  fonts.packages = with pkgs; [
    nerd-fonts.fira-code
    noto-fonts
    noto-fonts-color-emoji
  ];
}
