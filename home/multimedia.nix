{ config, lib, pkgs, ... }:

{
  home.packages = with pkgs; [
    # MPD daemon, CLI control and terminal client.
    mpd
    mpc
    rmpc

    # Recording, image editing and media downloads.
    obs-studio
    gimp
    parabolic
    yt-dlp
  ];

  # One user-owned library path shared by MPD, rmpc and the GTK4 music view.
  # Files are not copied into the Nix store.
  services.mpd = {
    enable = true;
    musicDirectory = "${config.home.homeDirectory}/Music";
    extraConfig = ''
      auto_update "yes"
      audio_output {
        type "pulse"
        name "PipeWire PulseAudio"
      }
    '';
  };

  services.mpd-mpris.enable = true;

  home.activation.ensureMusicDirectory = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    $DRY_RUN_CMD mkdir -p $VERBOSE_ARG "${config.home.homeDirectory}/Music"
  '';
}
