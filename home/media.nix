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
      audio_output {
        type "pipewire"
        name "PipeWire"
      }
    '';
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
