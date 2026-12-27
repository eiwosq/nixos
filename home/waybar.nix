{ pkgs, ... }:
let
  theme = import ./theme.nix;

  panel = pkgs.writeShellApplication {
    name = "workstation-panel";
    runtimeInputs = with pkgs; [
      python3
      libnotify
      wireplumber
      yad
      wl-clipboard
    ];
    text = ''
      exec python3 ${../scripts/waybar/panel.py} "$@"
    '';
  };

  recordingStatus = pkgs.writeShellApplication {
    name = "workstation-recording-status";
    runtimeInputs = with pkgs; [ python3 systemd ];
    text = ''
      exec python3 ${../scripts/wayland/recording_status.py}
    '';
  };

  runner = pkgs.writeShellApplication {
    name = "workstation-waybar";
    runtimeInputs = with pkgs; [
      python3
      sway
      waybar
    ];
    text = ''
      exec python3 ${../scripts/waybar/runner.py}
    '';
  };

  config = {
    layer = "top";
    position = "bottom";
    height = 25;
    spacing = 0;
    exclusive = true;
    passthrough = false;
    "modules-left" = [
      "sway/workspaces"
      "custom/timer"
      "custom/stopwatch"
    ];
    "modules-center" = [ ];
    "modules-right" = [
      "custom/recording"
      "custom/microphone"
      "clock"
    ];

    "sway/workspaces" = {
      format = "{name}";
      "all-outputs" = false;
      "disable-scroll" = true;
    };

    "custom/timer" = {
      exec = "${panel}/bin/workstation-panel timer waybar";
      "return-type" = "json";
      interval = 1;
      format = "{text}";
      tooltip = true;
      "on-click" = "${panel}/bin/workstation-panel timer toggle";
      "on-click-right" = "${panel}/bin/workstation-panel timer reset";
      "on-click-middle" = "${panel}/bin/workstation-panel timer set";
      "on-scroll-up" = "${panel}/bin/workstation-panel timer up";
      "on-scroll-down" = "${panel}/bin/workstation-panel timer down";
    };

    "custom/stopwatch" = {
      exec = "${panel}/bin/workstation-panel stopwatch waybar";
      "return-type" = "json";
      interval = 1;
      format = "{text}";
      tooltip = true;
      "on-click" = "${panel}/bin/workstation-panel stopwatch toggle";
      "on-click-right" = "${panel}/bin/workstation-panel stopwatch reset";
      "on-click-middle" = "${panel}/bin/workstation-panel stopwatch copy";
      "on-scroll-up" = "${panel}/bin/workstation-panel stopwatch up";
      "on-scroll-down" = "${panel}/bin/workstation-panel stopwatch down";
    };

    "custom/recording" = {
      exec = "${recordingStatus}/bin/workstation-recording-status";
      "return-type" = "json";
      interval = 1;
      format = "{text}";
      tooltip = true;
      "on-click" = "workstation-recording toggle";
      "on-click-right" = "workstation-recording stop";
    };

    "custom/microphone" = {
      exec = "${panel}/bin/workstation-panel microphone";
      "return-type" = "json";
      interval = 2;
      format = "{text}";
      tooltip = true;
      "on-click" = "workstation-microphone-toggle";
    };

    clock = {
      interval = 30;
      format = "{:%d/%m %H:%M}";
      "tooltip-format" = "{:%A, %d %B %Y}";
    };
  };
in
{
  home.packages = [
    pkgs.waybar
    panel
    recordingStatus
    runner
  ];

  xdg.configFile."waybar/config".text = builtins.toJSON config;

  xdg.configFile."waybar/style.css".text = ''
    * {
      font-family: "FiraCode Nerd Font Mono";
      font-size: 10px;
      font-weight: normal;
      min-height: 0;
    }

    window#waybar {
      background: ${theme.panel};
      color: ${theme.foreground};
      border-top: 1px solid ${theme.inactiveBorder};
    }

    #workspaces button {
      background: transparent;
      color: ${theme.muted};
      border: none;
      border-radius: 0;
      padding: 0 5px;
      margin: 0;
      box-shadow: none;
    }

    #workspaces button.focused {
      background: ${theme.background};
      color: ${theme.blue};
    }

    #workspaces button.visible {
      color: ${theme.foreground};
    }

    #workspaces button.urgent {
      color: ${theme.red};
    }

    #custom-timer,
    #custom-stopwatch,
    #custom-recording,
    #custom-microphone,
    #clock {
      padding: 0 7px;
    }

    #custom-timer.running {
      color: ${theme.yellow};
    }

    #custom-timer.paused {
      color: ${theme.muted};
    }

    #custom-stopwatch.running {
      color: ${theme.blue};
    }

    #custom-stopwatch.paused {
      color: ${theme.muted};
    }

    #custom-recording.recording {
      color: ${theme.red};
    }

    #custom-recording.paused,
    #custom-recording.starting {
      color: ${theme.yellow};
    }

    #custom-recording.saving {
      color: ${theme.cyan};
    }

    #custom-recording.idle {
      color: ${theme.muted};
    }

    #custom-microphone {
      color: ${theme.foreground};
    }
  '';

  systemd.user.services.workstation-waybar = {
    Unit = {
      Description = "Single-instance Waybar for the selected Sway output";
      PartOf = [ "sway-session.target" ];
      After = [ "sway-session.target" ];
    };
    Service = {
      ExecStart = "${runner}/bin/workstation-waybar";
      Restart = "on-failure";
      RestartSec = "2s";
    };
    Install.WantedBy = [ "sway-session.target" ];
  };
}
