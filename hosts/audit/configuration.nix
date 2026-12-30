{ ... }:
{
  # The evaluation-only host uses the same host identity and Workstation
  # profile as the physical target, with placeholder hardware supplied by
  # the surrounding Flake output.
  imports = [
    ../../modules/host.nix
    ../../modules/workstation.nix
  ];
}
