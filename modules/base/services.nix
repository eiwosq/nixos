{ ... }:
{
  # rclone uses unprivileged FUSE mounts through the NixOS fusermount3 wrapper.
  programs.fuse.enable = true;

  hardware.bluetooth.enable = true;
  services.blueman.enable = true;
  security.rtkit.enable = true;
  services.power-profiles-daemon.enable = true;

  services.pipewire = {
    enable = true;
    alsa.enable = true;
    pulse.enable = true;
    wireplumber.enable = true;
  };

  # Shared networking/device support required by the VPN integration.
  boot.kernelModules = [ "tun" ];
  hardware.enableRedistributableFirmware = true;
  programs.amnezia-vpn.enable = true;
}
