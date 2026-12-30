{ pkgs, ... }:
let
  theme = import ./theme.nix;

  settings = {
    layer = "top";
    position = "top";
    height = 26;
    spacing = 8;

    "modules-left" = [ "sway/workspaces" ];
    "modules-center" = [ ];
    # nm-applet owns the Wi-Fi menu and is hosted through the SNI tray.
    "modules-right" = [ "tray" "pulseaudio" "battery" "sway/language" "clock" ];

    "sway/workspaces" = {
      format = "{name}";
      "all-outputs" = false;
      "disable-scroll" = true;
      "persistent-workspaces" = {
        "*" = [ 1 2 3 4 ];
      };
    };

    tray = {
      "icon-size" = 16;
      spacing = 8;
    };

    pulseaudio = {
      format = "{volume}%";
      "format-muted" = "MUTE";
      "tooltip-format" = "{desc}";
      "scroll-step" = 0;
    };

    battery = {
      format = "{capacity}%";
      "format-charging" = "CHG {capacity}%";
      "format-plugged" = "AC";
      states = {
        warning = 30;
        critical = 15;
      };
      "tooltip-format" = "{timeTo}";
    };

    "sway/language" = {
      format = "{short}";
      "tooltip" = true;
    };

    clock = {
      format = "{:%a %d %b  %H:%M}";
      "tooltip-format" = "{:%A, %d %B %Y}";
    };
  };
in
{
  home.packages = [
    pkgs.waybar
    pkgs.networkmanagerapplet
  ];

  xdg.configFile."waybar/config".text = builtins.toJSON settings;

  xdg.configFile."waybar/style.css".text = ''
    * {
      font-family: "Noto Sans";
      font-size: 12px;
      min-height: 0;
    }

    window#waybar {
      background: ${theme.panel};
      color: ${theme.foreground};
      border: 0;
    }

    #workspaces button {
      padding: 0 9px;
      color: ${theme.muted};
      background: transparent;
      border: 0;
      border-radius: 0;
    }

    #workspaces button.focused {
      color: ${theme.foreground};
      background: ${theme.background};
      border-bottom: 2px solid ${theme.blue};
    }

    #workspaces button.urgent {
      color: ${theme.red};
    }

    #tray,
    #pulseaudio,
    #battery,
    #language,
    #clock {
      padding: 0 8px;
    }

    #pulseaudio.muted {
      color: ${theme.muted};
    }

    #battery.warning {
      color: ${theme.yellow};
    }

    #battery.critical {
      color: ${theme.red};
    }
  '';
}
