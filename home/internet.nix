{ lib, pkgs, ... }:
let
  # Crow Translate uses Tesseract's traineddata through the TESSDATA_PREFIX
  # environment variable. Keep only the languages used by this profile.
  tesseractData = pkgs.tesseract5.override {
    enableLanguages = [ "eng" "rus" "osd" ];
  };
in
{
  home.packages = with pkgs; [
    google-chrome
    telegram-desktop
    amnezia-vpn
    crow-translate
    tesseractData
  ];

  # Use Home Manager to create a declarative Firefox profile. Only portable
  # preferences from the reviewed Windows backup are migrated.
  programs.firefox = {
    enable = true;
    profiles.default = {
      id = 0;
      settings = {
        "browser.contentblocking.category" = "standard";
        "browser.download.autohideButton" = false;
        "browser.newtabpage.activity-stream.feeds.topsites" = false;
        "browser.newtabpage.activity-stream.widgets.enabled" = false;
        "browser.toolbars.bookmarks.visibility" = "always";
        "browser.uidensity" = 1;
      };
    };
  };

  home.sessionVariables = {
    BROWSER = "google-chrome-stable";
    TESSDATA_PREFIX = "${tesseractData}/share/tessdata";
  };

  xdg.mimeApps.defaultApplications = {
    "text/html" = [ "google-chrome.desktop" ];
    "application/xhtml+xml" = [ "google-chrome.desktop" ];
    "x-scheme-handler/http" = [ "google-chrome.desktop" ];
    "x-scheme-handler/https" = [ "google-chrome.desktop" ];
    "x-scheme-handler/tg" = [ "org.telegram.desktop.desktop" ];
  };

  # QSettings must remain writable because Crow Translate updates its own
  # preferences. Seed the migrated config only on first activation; preserve
  # any existing user-edited config on later Home Manager switches.
  home.activation.crowTranslateConfig = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    target="$HOME/.config/crow-translate/crow-translate.conf"
    if [ ! -e "$target" ]; then
      $DRY_RUN_CMD mkdir -p "$(dirname "$target")"
      $DRY_RUN_CMD install -m 600 ${./crow-translate/crow-translate.conf} "$target"
    fi
  '';

  # Keep browser profiles, VPN credentials, vaults and translation settings
  # mutable and outside the repository. Do not start VPN automatically.
  # Bitwarden is installed manually as an extension in Chrome and Firefox.
  # Crow Translate's own global shortcuts are disabled; Sway will invoke its
  # D-Bus methods once the Wayland/Sway module is added.
}
