{ ... }:
{
  # Evaluation-only synthetic hardware fixture. Never boot or activate
  # nixosConfigurations.bootstrap-check.
  #
  # "none" is a placeholder mount source, not a real device identifier.
  # The tmpfs root and noauto ESP satisfy module evaluation without assuming
  # any physical disk, partition, filesystem UUID or EFI device.
  fileSystems."/" = {
    device = "none";
    fsType = "tmpfs";
  };

  fileSystems."/boot" = {
    device = "none";
    fsType = "vfat";
    options = [ "noauto" ];
  };

  fileSystems."/efi" = {
    device = "none";
    fsType = "vfat";
    options = [ "noauto" ];
  };
}
