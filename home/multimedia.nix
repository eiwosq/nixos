{ pkgs, ... }:

{
  # Package dependencies only. Service setup, application profiles and
  # mutable user preferences are handled separately from this migration step.
  home.packages = with pkgs; [
    # Local music playback and MPD client.
    mpd
    rmpc

    # Recording, image editing and media downloads.
    obs-studio
    gimp
    parabolic
    yt-dlp
  ];
}
