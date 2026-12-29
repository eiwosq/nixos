{ ... }:
let
  # Reuse the central Atom One Dark palette; do not define browser colors twice.
  theme = import ../home/theme.nix;
in
{
  # These preferences are enforced so existing profile settings or account
  # sync cannot silently override the declarative Workstation configuration.
  # Chrome will indicate that its settings are managed by the system.
  #
  # ClearBrowsingDataOnExitList is intentionally not configured: Chromium
  # disables exit-time data clearing when RestoreOnStartup=1 is selected.
  # The previous session is the higher-priority requirement here.
  environment.etc."opt/chrome/policies/managed/10-workstation.json".text =
    builtins.toJSON {
      BrowserThemeColor = theme.panel;
      PromptForDownloadLocation = true;
      PasswordManagerEnabled = false;
      RestoreOnStartup = 1;
    };
}
