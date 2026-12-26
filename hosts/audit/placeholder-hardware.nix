{ ... }:
{
  # Evaluation-only placeholder. Never boot or activate the audit output.
  boot.loader.grub.enable = false;
  fileSystems."/" = {
    device = "/dev/audit-placeholder";
    fsType = "ext4";
  };
}
