{ pkgs, ... }:
{
  i18n.defaultLocale = "en_US.UTF-8";
  time.timeZone = "Europe/Moscow";

  nixpkgs.config.allowUnfree = true;
  nix.settings = {
    experimental-features = [ "nix-command" "flakes" ];
    auto-optimise-store = true;
  };
  nix.gc = {
    automatic = true;
    dates = "weekly";
    options = "--delete-older-than 30d";
  };
  system.autoUpgrade.enable = false;

  programs.zsh.enable = true;
  # Install brightnessctl udev permissions for unprivileged backlight control.
  services.udev.packages = [ pkgs.brightnessctl ];
  users.users.ilumjin = {
    isNormalUser = true;
    extraGroups = [ "wheel" "networkmanager" "uinput" "video" ];
    shell = pkgs.zsh;
  };

  # Needed for the configuration repository; no SSH server is enabled.
  environment.systemPackages = with pkgs; [ git openssh ];
}
