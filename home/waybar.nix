{ lib, pkgs, ... }:
let
  theme = import ./theme.nix;

  waybarWithPopupContext =
    assert pkgs.waybar.version == "0.16.0";
    pkgs.waybar.overrideAttrs (old: {
      patches = (old.patches or []) ++ [
        ../patches/waybar/0001-export-module-geometry-to-event-commands.patch
        ../patches/waybar/0002-match-tray-ignore-identities-exactly.patch
        ../patches/waybar/0003-tray-drag-and-drop.patch
      ];
    });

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

  status = pkgs.writeShellApplication {
    name = "workstation-waybar-status";
    runtimeInputs = with pkgs; [
      python3
      docker
      systemd
      power-profiles-daemon
      kdePackages.kdeconnect-kde
      psmisc
      libnotify
      yad
    ];
    text = ''
      exec python3 ${../scripts/waybar/status.py} "$@"
    '';
  };

  audio = pkgs.writeShellApplication {
    name = "workstation-audio";
    runtimeInputs = with pkgs; [
      python3
      wireplumber
      pipewire
      yad
      pavucontrol
    ];
    text = ''
      exec python3 ${../scripts/waybar/audio.py} "$@"
    '';
  };

  brightness = pkgs.writeShellApplication {
    name = "workstation-brightness";
    runtimeInputs = with pkgs; [
      python3
      brightnessctl
      ddcutil
      yad
      libnotify
    ];
    text = ''
      exec python3 ${../scripts/waybar/brightness.py} "$@"
    '';
  };

  music = pkgs.writeShellApplication {
    name = "workstation-music";
    runtimeInputs = [ pkgs.python3 pkgs.playerctl ];
    text = ''
      exec python3 ${../scripts/waybar/music.py}
    '';
  };

  recordingStatus = pkgs.writeShellApplication {
    name = "workstation-recording-status";
    runtimeInputs = with pkgs; [ python3 systemd ];
    text = ''
      exec python3 ${../scripts/wayland/recording_status.py}
    '';
  };

  trayStateCommand = pkgs.writeShellApplication {
    name = "workstation-tray-state";
    runtimeInputs = with pkgs; [ python3 systemd ];
    text = ''
      export PYTHONPATH="${../scripts/waybar}''${PYTHONPATH:+:$PYTHONPATH}"
      exec ${pkgs.python3}/bin/python3 ${../scripts/waybar/tray_state_cli.py} "$@"
    '';
  };

  runner = pkgs.writeShellApplication {
    name = "workstation-waybar";
    runtimeInputs = with pkgs; [
      python3
      sway
      waybarWithPopupContext
      systemd
    ];
    text = ''
      exec python3 ${../scripts/waybar/runner.py}
    '';
  };

  # GTK4 owns popup windows and the SNI host/view. Waybar remains the visible
  # tray presenter; both surfaces share the persisted tray identity/order state.
  popupPython = pkgs.python3.withPackages (pythonPackages: [
    pythonPackages.pygobject3
    pythonPackages.pycairo
  ]);

  popupGiPath = lib.makeSearchPath "lib/girepository-1.0" [
    pkgs.gtk4
    pkgs.gtk4-layer-shell
    pkgs.glib
    pkgs.gdk-pixbuf
    pkgs.pango
  ];

  popupLibraryPath = lib.makeLibraryPath [
    pkgs.gtk4
    pkgs.gtk4-layer-shell
    pkgs.glib
    pkgs.gdk-pixbuf
    pkgs.pango
  ];

  popupProbe = pkgs.writeShellApplication {
    name = "workstation-popup-probe";
    runtimeInputs = [
      popupPython
      pkgs.gtk4
      pkgs.gtk4-layer-shell
    ];
    text = ''
      export GI_TYPELIB_PATH="${popupGiPath}''${GI_TYPELIB_PATH:+:$GI_TYPELIB_PATH}"
      export LD_LIBRARY_PATH="${popupLibraryPath}''${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
      export PYTHONPATH="${../scripts/waybar}''${PYTHONPATH:+:$PYTHONPATH}"
      export GDK_BACKEND=wayland
      exec ${popupPython}/bin/python3 ${../scripts/waybar/popup_geometry_probe.py} "$@"
    '';
  };

  popupClient = pkgs.writeShellApplication {
    name = "workstation-popup";
    runtimeInputs = [ pkgs.python3 ];
    text = ''
      export PYTHONPATH="${../scripts/waybar}''${PYTHONPATH:+:$PYTHONPATH}"
      exec ${pkgs.python3}/bin/python3 ${../scripts/waybar/popup_client.py} "$@"
    '';
  };

  selectionOverlay = pkgs.writeShellApplication {
    name = "workstation-selection-overlay";
    runtimeInputs = [ popupPython pkgs.gtk4 pkgs.gtk4-layer-shell ];
    text = ''
      export GI_TYPELIB_PATH="${popupGiPath}''${GI_TYPELIB_PATH:+:$GI_TYPELIB_PATH}"
      export LD_LIBRARY_PATH="${popupLibraryPath}''${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
      export GDK_BACKEND=wayland
      exec ${popupPython}/bin/python3 ${../scripts/wayland/selection_overlay.py} "$@"
    '';
  };

  recordingCommand = pkgs.writeShellApplication {
    name = "workstation-recording";
    runtimeInputs = with pkgs; [
      python3
      ffmpeg
      wf-recorder
      pulseaudio
      sway
      systemd
      libnotify
      selectionOverlay
      popupClient
    ];
    text = ''
      exec python3 ${../scripts/wayland/recording.py} "$@"
    '';
  };

  popupManager = pkgs.writeShellApplication {
    name = "workstation-waybar-popup-manager";
    runtimeInputs = [
      popupPython
      pkgs.gtk4
      pkgs.gtk4-layer-shell
      pkgs.sway
      pkgs.bluez
      pkgs.blueman
      pkgs.wireplumber
      pkgs.pipewire
      pkgs.pavucontrol
      pkgs.brightnessctl
      pkgs.ddcutil
      pkgs.power-profiles-daemon
      pkgs.systemd
      pkgs.wf-recorder
      pkgs.ffmpeg
      pkgs.pulseaudio
      pkgs.libnotify
      selectionOverlay
    ];
    text = ''
      export GI_TYPELIB_PATH="${popupGiPath}''${GI_TYPELIB_PATH:+:$GI_TYPELIB_PATH}"
      export LD_LIBRARY_PATH="${popupLibraryPath}''${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
      export PYTHONPATH="${../scripts/waybar}:${../scripts/wayland}''${PYTHONPATH:+:$PYTHONPATH}"
      export GDK_BACKEND=wayland
      export WORKSTATION_THEME_BACKGROUND="${theme.background}"
      export WORKSTATION_THEME_PANEL="${theme.panel}"
      export WORKSTATION_THEME_FOREGROUND="${theme.foreground}"
      export WORKSTATION_THEME_MUTED="${theme.muted}"
      export WORKSTATION_THEME_BLUE="${theme.blue}"
      export WORKSTATION_THEME_GREEN="${theme.green}"
      export WORKSTATION_THEME_RED="${theme.red}"
      export WORKSTATION_THEME_YELLOW="${theme.yellow}"
      export WORKSTATION_THEME_INACTIVE_BORDER="${theme.inactiveBorder}"
      exec ${popupPython}/bin/python3 ${../scripts/waybar/popup_manager.py}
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
      "custom/syncthing"
      "custom/phone"
      "custom/cpu"
      "custom/memory"
      "custom/gpu"
      "custom/docker"
      "custom/timer"
      "custom/stopwatch"
      "custom/music"
      "custom/tray-overflow"
      "tray"
    ];

    "modules-center" = [ ];

    "modules-right" = [
      "custom/recording"
      "custom/microphone"
      "custom/camera"
      "network"
      "custom/network-rate"
      "custom/bluetooth"
      "pulseaudio"
      "custom/brightness"
      "sway/language"
      "clock"
      "custom/power-profile"
      "custom/battery"
    ];

    "sway/workspaces" = {
      format = "{name}";
      "all-outputs" = true;
      "current-only" = true;
      "disable-click" = true;
      "disable-scroll" = true;
    };

    "sway/language" = {
      format = "{short}";
      tooltip = true;
    };

    "custom/timer" = {
      exec = "${panel}/bin/workstation-panel timer waybar";
      "return-type" = "json";
      interval = 1;
      format = "{text}";
      tooltip = true;
      "on-click" = "${panel}/bin/workstation-panel timer toggle";
      "on-click-right" = "workstation-popup timer";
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
    };

    "custom/music" = {
      exec = "${music}/bin/workstation-music";
      "return-type" = "json";
      interval = 2;
      format = "{text}";
      tooltip = true;
      escape = true;
      "max-length" = 20;
      "on-click" = "playerctl play-pause";
      "on-click-right" = "kitty --title Music -- rmpc";
      "on-click-middle" = "playerctl stop";
      "on-scroll-up" = "playerctl volume 0.05+";
      "on-scroll-down" = "playerctl volume 0.05-";
    };


    "custom/syncthing" = {
      exec = "${status}/bin/workstation-waybar-status syncthing";
      "return-type" = "json";
      interval = 10;
      format = "{text}";
      tooltip = true;
      "on-click" = "xdg-open http://127.0.0.1:8384";
    };

    "custom/phone" = {
      exec = "${status}/bin/workstation-waybar-status phone";
      "return-type" = "json";
      interval = 30;
      format = "{text}";
      tooltip = true;
      "on-click" = "kdeconnect-app";
    };

    "custom/docker" = {
      exec = "${status}/bin/workstation-waybar-status docker";
      "return-type" = "json";
      interval = 5;
      format = "{text}";
      tooltip = true;
      "on-click" = "kitty --title Docker -- lazydocker";
    };

    "custom/gpu" = {
      exec = "${status}/bin/workstation-waybar-status gpu";
      "return-type" = "json";
      interval = 3;
      format = "{text}";
      tooltip = true;
      "hide-empty-text" = true;
    };

    "custom/camera" = {
      exec = "${status}/bin/workstation-waybar-status camera";
      "return-type" = "json";
      interval = 3;
      format = "{text}";
      tooltip = true;
      "on-click-right" = "${status}/bin/workstation-waybar-status camera details";
      "hide-empty-text" = true;
    };

    "custom/recording" = {
      exec = "${recordingStatus}/bin/workstation-recording-status";
      "return-type" = "json";
      interval = 1;
      format = "{text}";
      tooltip = true;
      "on-click" = "workstation-recording toggle";
      "on-click-right" = "workstation-recording right-click";
    };

    "custom/microphone" = {
      exec = "${audio}/bin/workstation-audio mic status";
      "return-type" = "json";
      interval = 2;
      format = "{text}";
      tooltip = true;
      "on-click" = "wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle";
      "on-click-right" = "workstation-popup microphone";
      "on-click-middle" = "pavucontrol --tab=4";
    };

    "custom/bluetooth" = {
      exec = "workstation-bluetooth status --waybar";
      "return-type" = "json";
      interval = 5;
      format = "{text}";
      tooltip = true;
      "on-click" = "workstation-popup bluetooth";
      "max-length" = 1;
    };

    pulseaudio = {
      format = "{icon} {volume}%";
      "format-muted" = "{icon}";
      "format-icons" = {
        default = [ "󰕿" "󰖀" "󰕾" ];
        headphone = "󰋋";
        headset = "󰋋";
        hdmi = "󰍹";
        "alsa_output.usb" = "󰕓";
      };
      "on-click" = "workstation-popup audio-output";
      "on-click-right" = "pavucontrol --tab=3";
      "on-scroll-up" = "wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+";
      "on-scroll-down" = "wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-";
      "scroll-step" = 5;
      tooltip = true;
    };

    "custom/brightness" = {
      exec = "${brightness}/bin/workstation-brightness status";
      "return-type" = "json";
      interval = 10;
      format = "{text}";
      tooltip = true;
      "on-click" = "workstation-popup brightness";
      "hide-empty-text" = true;
    };

    network = {
      interval = 3;
      "format-wifi" = "󰖩 {essid:5} {signalStrength}%";
      "format-ethernet" = "󰈀 {ifname}";
      "format-linked" = "󰈀 {ifname}";
      "format-disconnected" = "󰖪";
      "format-disabled" = "󰖪";
      "tooltip-format-wifi" = "{essid} ({signalStrength}%)\n{ipaddr}\n↓ {bandwidthDownBytes}/s  ↑ {bandwidthUpBytes}/s";
      "tooltip-format-ethernet" = "{ifname}\n{ipaddr}\n↓ {bandwidthDownBytes}/s  ↑ {bandwidthUpBytes}/s";
      "tooltip-format-disconnected" = "Network disconnected";
      "on-click" = "nm-connection-editor";
      tooltip = true;
      "max-length" = 38;
    };

    "custom/cpu" = {
      exec = "${status}/bin/workstation-waybar-status cpu";
      "return-type" = "json";
      interval = 2;
      format = "{text}";
      tooltip = true;
    };

    "custom/memory" = {
      exec = "${status}/bin/workstation-waybar-status memory";
      "return-type" = "json";
      interval = 3;
      format = "{text}";
      tooltip = true;
    };

    "custom/network-rate" = {
      exec = "${status}/bin/workstation-waybar-status network-rate";
      "return-type" = "json";
      interval = 2;
      format = "{text}";
      tooltip = true;
      "hide-empty-text" = true;
    };

    "custom/battery" = {
      exec = "${status}/bin/workstation-waybar-status battery";
      "return-type" = "json";
      interval = 10;
      format = "{text}";
      tooltip = true;
      "on-click" = "workstation-popup power-profile";
      "hide-empty-text" = true;
    };

    "custom/power-profile" = {
      exec = "${status}/bin/workstation-waybar-status power-profile";
      "return-type" = "json";
      interval = 10;
      format = "{text}";
      tooltip = true;
      "on-click" = "workstation-popup power-profile";
      "hide-empty-text" = true;
    };

    tray = {
      "icon-size" = 18;
      spacing = 5;
      "show-passive-items" = true;
      tooltip = true;
      "ignore-list" = [ ];
    };

    "custom/tray-overflow" = {
      exec = "${status}/bin/workstation-waybar-status tray";
      "return-type" = "json";
      interval = 3;
      format = "{text}";
      tooltip = true;
      "on-click" = "workstation-popup tray";
    };

    clock = {
      interval = 30;
      format = "{:%a %d/%m %H:%M}";
      "tooltip-format" = "{:%A, %d %B %Y}";
      "on-click" = "workstation-popup calendar";
    };
  };
in
{
  home.packages = [
    waybarWithPopupContext
    popupProbe
    popupClient
    popupManager
    selectionOverlay
    recordingCommand
    trayStateCommand
    pkgs.playerctl
    pkgs.lazydocker
    pkgs.kdePackages.kdeconnect-kde
    pkgs.pavucontrol
    pkgs.networkmanagerapplet
    pkgs.gnome-calendar
    music
    panel
    status
    audio
    brightness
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
    #custom-syncthing,
    #custom-phone,
    #custom-docker,
    #custom-gpu,
    #custom-camera,
    #custom-recording,
    #custom-microphone,
    #language,
    #custom-brightness,
    #custom-power-profile,
    #custom-tray-overflow,
    #custom-music,
    #network,
    #custom-network-rate,
    #custom-bluetooth,
    #custom-cpu,
    #custom-memory,
    #custom-battery,
    #pulseaudio,
    #clock {
      padding: 0 5px;
    }

    /* Quiet dividers mark groups without touching either edge or the center. */
    #custom-syncthing,
    #custom-cpu,
    #custom-timer,
    #custom-music,
    #tray,
    #network,
    #pulseaudio,
    #clock,
    #custom-battery {
      border-left: 1px solid ${theme.muted};
      margin-left: 4px;
      padding-left: 6px;
    }

    #custom-bluetooth {
      padding: 0 7px;
    }

    #custom-music.playing {
      color: ${theme.foreground};
    }

    #custom-music.paused,
    #custom-music.stopped {
      color: ${theme.muted};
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

    #custom-syncthing.syncing {
      color: ${theme.blue};
    }

    #custom-syncthing.pending,
    #custom-phone.critical,
    #custom-battery.warning,
    #custom-power-profile.performance {
      color: ${theme.yellow};
    }

    #custom-syncthing.error,
    #custom-battery.critical,
    #custom-recording.recording,
    #custom-camera.active {
      color: ${theme.red};
    }

    #custom-syncthing.idle,
    #custom-battery.normal,
    #custom-microphone.muted,
    #pulseaudio.muted {
      color: ${theme.muted};
    }

    #custom-battery.charging,
    #custom-recording.paused,
    #custom-recording.starting,
    #custom-phone.charging,
    #custom-camera.busy {
      color: ${theme.yellow};
    }

    #custom-recording.saving {
      color: ${theme.cyan};
    }

    #custom-recording.idle,
    #custom-camera.normal,
    #custom-power-profile.balanced {
      color: ${theme.muted};
    }

    #custom-tray-overflow {
      color: ${theme.blue};
      padding-left: 7px;
      padding-right: 7px;
    }

    #custom-microphone.active {
      color: ${theme.red};
    }

    #custom-power-profile.power-saver {
      color: ${theme.green};
    }

    #custom-power-profile.performance {
      color: ${theme.yellow};
    }

    #custom-cpu.warning,
    #custom-memory.warning,
    #custom-gpu.warning {
      color: ${theme.yellow};
    }

    #custom-cpu.critical,
    #custom-memory.critical,
    #custom-gpu.critical {
      color: ${theme.red};
    }

    #custom-cpu.unavailable,
    #custom-memory.unavailable,
    #custom-gpu.unavailable,
    #custom-docker.unavailable {
      color: ${theme.muted};
    }

    #custom-docker.active {
      color: ${theme.green};
    }

    #custom-phone.unknown,
    #custom-syncthing.unknown {
      color: ${theme.muted};
    }

    #tray {
      padding: 0 4px;
    }
  '';

  systemd.user.services = {
    workstation-waybar-popup = {
      Unit = {
        Description = "Shared GTK4 Layer Shell manager for Waybar popups";
        PartOf = [ "sway-session.target" ];
        After = [ "sway-session.target" ];
      };
      Service = {
        ExecStart = "${popupManager}/bin/workstation-waybar-popup-manager";
        Restart = "on-failure";
        RestartSec = "2s";
        KillSignal = "SIGTERM";
        TimeoutStopSec = "5s";
      };
      Install.WantedBy = [ "sway-session.target" ];
    };

    workstation-waybar = {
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

  };
}
