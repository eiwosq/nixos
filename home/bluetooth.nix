{ pkgs, ... }:
let
  bluetooth = pkgs.writeShellApplication {
    name = "workstation-bluetooth";
    runtimeInputs = [
      pkgs.bluez
      pkgs.python3
    ];
    text = ''
      exec python3 ${../scripts/waybar/bluetooth_control.py} "$@"
    '';
  };
in
{
  home.packages = [ bluetooth ];

  # Blueman installs an XDG autostart entry for its own tray applet.
  # Waybar owns the workstation tray, so keep the manager available but hide
  # that duplicate applet. The detailed manager remains explicitly launchable.
  xdg.configFile."autostart/blueman.desktop".text = ''
    [Desktop Entry]
    Type=Application
    Name=Blueman Applet
    Hidden=true
  '';
}
