{ ... }:
{
  # Workstation is a complete profile in its own right. It deliberately does
  # not import Bootstrap; both profiles compose the same shared foundations.
  imports = [
    ./boot.nix
    ./base/default.nix
    ./desktop/wayland.nix
    ./configuration-management.nix
    ./theme.nix
    ./browsers.nix
    ./development.nix
  ];
}
