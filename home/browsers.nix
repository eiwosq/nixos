{ pkgs, ... }:
{
  # Chrome remains the default browser. Firefox is installed as a secondary
  # browser and owns a clean Home Manager profile; mutable profile data stays
  # outside the repository.
  home.packages = [ pkgs.google-chrome ];

  programs.firefox = {
    enable = true;

    profiles.default = {
      extensions.settings."FirefoxColor@mozilla.com".force = true;
      id = 0;
      isDefault = true;

      settings = {
        # Imported portable Windows preferences.
        "browser.contentblocking.category" = "standard";
        "browser.download.autohideButton" = false;
        "browser.newtabpage.activity-stream.feeds.topsites" = false;
        "browser.newtabpage.activity-stream.widgets.enabled" = false;
        "browser.uidensity" = 1;
        "browser.uiCustomization.state" = builtins.readFile ./firefox/ui-customization.json;

        # Requested browser behavior.
        "browser.startup.page" = 3;
        "browser.download.useDownloadDir" = false;
        "signon.rememberSignons" = false;

        # Keep the browsing history database available for automatic
        # session restore. Mozilla documents that clearing browsing history
        # on shutdown prevents restoring the previous session.
        #
        # Set both legacy and current preferences: Firefox 128+ migrated the
        # shutdown-cleanup preferences to the v2 namespace.
        "privacy.sanitize.sanitizeOnShutdown" = false;
        "privacy.clearOnShutdown.history" = false;
        "privacy.clearOnShutdown_v2.browsingHistoryAndDownloads" = false;
      };
    };
  };

  # Stylix generates a Firefox Color theme from the central Base16 scheme.
  stylix.targets.firefox = {
    enable = true;
    colorTheme.enable = true;
    profileNames = [ "default" ];
  };
}
