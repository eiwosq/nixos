{ ... }:
{
  # Bootstrap is a deployable profile assembled from shared system layers.
  # Host identity and physical boot policy are composed by the host Flake.
  imports = [
    ./boot.nix
    ./base/default.nix
    ./desktop/wayland.nix
  ];
}
