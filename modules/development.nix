{ pkgs, ... }:
{
  environment.systemPackages = [ pkgs.gcc ];

  # Use a per-user daemon instead of granting root-equivalent docker group access.
  virtualisation.docker.rootless = {
    enable = true;
    setSocketVariable = true;
    daemon.settings = {
      builder.gc = {
        enabled = true;
        defaultKeepStorage = "20GB";
      };
      experimental = false;
    };
  };
}
