{ pkgs, config, ... }:
let
  capture = pkgs.writeShellApplication {
    name = "capture-file";
    runtimeInputs = with pkgs; [ maim xdotool libnotify coreutils ];
    text = ''
      dir="$HOME/Pictures/Screenshots"
      mkdir -p "$dir"
      file=$(mktemp --suffix=.png "$dir/screenshot-$(date +%Y%m%d-%H%M%S)-XXXXXX")
      trap 'rm -f -- "$file"' EXIT
      case "''${1:-}" in
        screen) maim "$file" ;;
        window) maim -i "$(xdotool getactivewindow)" "$file" ;;
        *) exit 2 ;;
      esac
      test -s "$file"
      trap - EXIT
      notify-send "Screenshot saved" "$file"
    '';
  };
  # Apply the MusicBee playback defaults once. MPD then persists these
  # mutable playback flags in its own state file.
  initializeMpdPlayback = pkgs.writeShellApplication {
    name = "initialize-mpd-playback";
    runtimeInputs = with pkgs; [ mpc coreutils gnugrep ];
    text = ''
      marker="${config.services.mpd.dataDir}/.musicbee-playback-defaults-applied"
      if [ ! -e "$marker" ]; then
        mpc random on
        mpc repeat on
        mpc single off
        mpc crossfade 0
        touch "$marker"
      fi

      # MusicBee is configured to do nothing on startup and not restore the
      # previous track position. MPD restores its queue, so keep it paused
      # and seek the restored current track to the beginning on each start.
      if mpc status | grep -q '^song:'; then
        mpc seek 0
      fi
    '';
  };
in
{
  home.packages = with pkgs; [
    rmpc mpd-mpris parabolic yt-dlp handbrake ffmpeg flameshot maim
    shotcut gimp nsxiv capture
  ];
  programs.obs-studio.enable = true;
  programs.mpv = {
    enable = true;
    config = {
      hwdec = "auto-safe";
      keep-open = "yes";
      osc = "yes";
    };
  };
  services.mpd = {
    enable = true;
    musicDirectory = "${config.home.homeDirectory}/Music";
    network = {
      listenAddress = "127.0.0.1";
      port = 6600;
    };
    extraConfig = ''
      replaygain "album"
      restore_paused "yes"

      audio_output {
        type "pipewire"
        name "PipeWire"
      }
    '';
  };
  systemd.user.services.workstation-mpd-initialize-playback = {
    Unit = {
      Description = "Initialize MusicBee-compatible MPD playback state";
      Requires = [ "mpd.service" ];
      After = [ "mpd.service" ];
      PartOf = [ "mpd.service" ];
    };
    Service = {
      Type = "oneshot";
      ExecStart = "${initializeMpdPlayback}/bin/initialize-mpd-playback";
    };
    Install.WantedBy = [ "mpd.service" ];
  };
  systemd.user.services.workstation-mpd-mpris = {
    Unit = {
      Description = "MPRIS bridge for MPD";
      After = [ "mpd.service" ];
      Requires = [ "mpd.service" ];
    };
    Service = {
      ExecStart = "${pkgs.mpd-mpris}/bin/mpd-mpris";
      Restart = "on-failure";
      RestartSec = 3;
    };
  };
  xdg.mimeApps.defaultApplications = {
    "video/mp4" = [ "mpv.desktop" ];
    "video/x-matroska" = [ "mpv.desktop" ];
    "video/webm" = [ "mpv.desktop" ];
    "audio/mpeg" = [ "mpv.desktop" ];
    "audio/flac" = [ "mpv.desktop" ];
    "audio/ogg" = [ "mpv.desktop" ];
    "image/png" = [ "nsxiv.desktop" ];
    "image/jpeg" = [ "nsxiv.desktop" ];
    "image/webp" = [ "nsxiv.desktop" ];
  };
}
