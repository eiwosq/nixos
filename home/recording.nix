{ pkgs, ... }:
let
  recorder = pkgs.writeShellApplication {
    name = "region-record";
    runtimeInputs = with pkgs; [ python3 ffmpeg slop libnotify systemd ];
    text = ''
      exec python3 ${../scripts/region-record.py} "$@"
    '';
  };
in
{
  home.packages = [ recorder ];
}
