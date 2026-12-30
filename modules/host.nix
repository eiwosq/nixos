{ ... }:
{
  # Both profiles describe the same physical installation. Keep host identity
  # and stateVersion outside reusable system/profile modules.
  networking.hostName = "nixos";
  system.stateVersion = "26.11";
}
