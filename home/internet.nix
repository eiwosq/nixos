{ pkgs, ... }:
{
  home.packages = with pkgs; [
    google-chrome
    firefox
    telegram-desktop
    amnezia-vpn
    bitwarden-desktop
    crow-translate
  ];

  home.sessionVariables.BROWSER = "google-chrome-stable";

  xdg.mimeApps.defaultApplications = {
    "text/html" = [ "google-chrome.desktop" ];
    "application/xhtml+xml" = [ "google-chrome.desktop" ];
    "x-scheme-handler/http" = [ "google-chrome.desktop" ];
    "x-scheme-handler/https" = [ "google-chrome.desktop" ];
    "x-scheme-handler/tg" = [ "org.telegram.desktop.desktop" ];
  };

  # Keep browser profiles, VPN credentials, vaults and translation settings
  # mutable and outside the repository. Do not start VPN automatically.
  # Browser extensions and Crow Translate shortcuts are configured after testing.
}
