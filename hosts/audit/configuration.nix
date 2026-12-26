{ ... }:
{
  # This host imports the same hardware-independent target profile that the
  # future physical workstation will use.
  imports = [ ../../modules/workstation.nix ];
}
