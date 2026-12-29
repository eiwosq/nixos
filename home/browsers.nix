{ pkgs, ... }:
{
  # Chrome remains the default browser. Firefox is installed as a secondary
  # browser and owns a clean Home Manager profile; mutable profile data stays
  # outside the repository.
  home.packages = [ pkgs.google-chrome ];

  programs.firefox = {
    enable = true;

    profiles.default = {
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

        # Clear browsing/download history only. Keep cookies, cache, active
        # logins, form data, offline data and site preferences.
        #
        # Mozilla documents a conflict: automatic session restore may fail
        # when browsing/download history is cleared at shutdown. Both user
        # requirements are declared, but this combination needs runtime
        # verification on the target Firefox version.
        "privacy.sanitize.sanitizeOnShutdown" = true;
        "privacy.clearOnShutdown.history" = true;
        "privacy.clearOnShutdown.cache" = false;
        "privacy.clearOnShutdown.cookies" = false;
        "privacy.clearOnShutdown.formdata" = false;
        "privacy.clearOnShutdown.offlineApps" = false;
        "privacy.clearOnShutdown.sessions" = false;
        "privacy.clearOnShutdown.siteSettings" = false;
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
