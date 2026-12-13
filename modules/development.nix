{ ... }:
{
  # Use a per-user daemon instead of granting root-equivalent docker group access.
  virtualisation.docker.rootless = {
    enable = true;
    setSocketVariable = true;
  };
}
