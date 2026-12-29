{ ... }:
let
  # Reuse the central Atom One Dark palette; do not define browser colors twice.
  theme = import ../home/theme.nix;
in
{
  # BrowserThemeColor and PromptForDownloadLocation are mandatory policies.
  # Chrome will indicate that some settings are managed by the system.
  environment.etc."opt/chrome/policies/managed/10-workstation.json".text =
    builtins.toJSON {
      BrowserThemeColor = theme.panel;
      PromptForDownloadLocation = true;
    };

  # Recommended policies establish defaults but leave them user-adjustable.
  environment.etc."opt/chrome/policies/recommended/20-workstation.json".text =
    builtins.toJSON {
      PasswordManagerEnabled = false;
      RestoreOnStartup = 1;
    };
}
