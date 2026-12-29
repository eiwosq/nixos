{ pkgs, lib, config, ... }:
let
  theme = import ./theme.nix;

  gtkPython = pkgs.python3.withPackages (pythonPackages: with pythonPackages; [
    pygobject3
    pycairo
  ]);

  selectionOverlay = pkgs.writeShellApplication {
    name = "workstation-selection-overlay";
    runtimeInputs = [
      gtkPython
      pkgs.gtk4
      pkgs.gtk4-layer-shell
      pkgs.sway
    ];
    text = ''
      export GDK_BACKEND=wayland
      export GTK4_LAYER_SHELL_LIB="${pkgs.gtk4-layer-shell}/lib"
      export GI_TYPELIB_PATH="${pkgs.gtk4}/lib/girepository-1.0:${pkgs.gtk4-layer-shell}/lib/girepository-1.0''${GI_TYPELIB_PATH:+:$GI_TYPELIB_PATH}"
      export LD_LIBRARY_PATH="${pkgs.gtk4-layer-shell}/lib''${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
      exec ${gtkPython}/bin/python3 ${../scripts/wayland/selection_overlay.py} "$@"
    '';
  };

  microphoneToggle = pkgs.writeShellApplication {
    name = "workstation-microphone-toggle";
    runtimeInputs = [ pkgs.wireplumber ];
    text = ''
      wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle
    '';
  };

  typeBacktick = pkgs.writeShellApplication {
    name = "workstation-type-backtick";
    runtimeInputs = [ pkgs.wtype ];
    text = "printf '\\140' | wtype -";
  };

  typeTilde = pkgs.writeShellApplication {
    name = "workstation-type-tilde";
    runtimeInputs = [ pkgs.wtype ];
    text = "printf '~' | wtype -";
  };

  # Start the locked-session idle observer only after swaylock confirms that
  # the compositor has committed the session lock.
  lockSession = pkgs.writeShellApplication {
    name = "workstation-lock-session";
    runtimeInputs = [
      pkgs.python3
      pkgs.swaylock
      pkgs.swayidle
      pkgs.sway
    ];
    text = ''
      exec python3 ${../scripts/sway/lock_session.py} \
        --color "${lib.removePrefix "#" theme.background}"
    '';
  };

  idleManager = pkgs.writeShellApplication {
    name = "workstation-idle-manager";
    runtimeInputs = [
      pkgs.swayidle
      pkgs.systemd
    ];
    text = ''
      exec swayidle -w \
        timeout 300 "systemctl --user start workstation-lock.service" \
        before-sleep "systemctl --user start workstation-lock.service" \
        lock "systemctl --user start workstation-lock.service"
    '';
  };

  windowRules = pkgs.writeShellApplication {
    name = "workstation-window-rules";
    runtimeInputs = [ pkgs.python3 pkgs.sway pkgs.vicinae ];
    text = "exec python3 ${../scripts/sway/window_rules.py} \"$@\"";
  };

  windowSwitcher = pkgs.writeShellApplication {
    name = "workstation-window-switcher";
    runtimeInputs = [ pkgs.python3 pkgs.sway pkgs.wl-find-cursor ];
    text = "exec python3 ${../scripts/sway/window_switcher.py} \"$@\"";
  };

  displayConfig = pkgs.writeShellApplication {
    name = "workstation-display";
    runtimeInputs = [ pkgs.python3 pkgs.sway pkgs.systemd ];
    text = "exec python3 ${../scripts/waybar/display_config.py} \"$@\"";
  };

  wallpaper = pkgs.writeShellApplication {
    name = "workstation-wallpaper";
    runtimeInputs = [ pkgs.python3 pkgs.swaybg pkgs.systemd ];
    text = ''
      export WORKSTATION_DEFAULT_WALLPAPER_COLOR="${theme.background}"
      exec python3 ${../scripts/sway/wallpaper.py} "$@"
    '';
  };

  scrollAction = pkgs.writeShellApplication {
    name = "workstation-scroll";
    runtimeInputs = [ pkgs.python3 ];
    text = "exec python3 ${../scripts/sway/scroll_action.py} \"$@\"";
  };

  tesseractOCR = pkgs.tesseract5.override {
    enableLanguages = [ "eng" "rus" ];
  };

  capture = pkgs.writeShellApplication {
    name = "workstation-capture";
    runtimeInputs = [
      pkgs.python3 pkgs.sway pkgs.grim pkgs.slurp pkgs.wl-clipboard
      pkgs.libnotify pkgs.satty pkgs.yad tesseractOCR
    ];
    text = "exec python3 ${../scripts/wayland/capture.py} \"$@\"";
  };

  recording = pkgs.writeShellApplication {
    name = "workstation-recording";
    runtimeInputs = [
      pkgs.python3 pkgs.wf-recorder pkgs.sway
      pkgs.systemd pkgs.ffmpeg pkgs.yad pkgs.libnotify
      selectionOverlay
    ];
    text = "exec python3 ${../scripts/wayland/recording.py} \"$@\"";
  };

  # Home Manager supplies these by default. Disable shortcuts that are not
  # part of the approved Alt-based workflow rather than leaving hidden
  # i3-compatible bindings active.
  disabledDefaultBindings = {
    "Mod1+Return" = null;
    "Mod1+Shift+q" = null;
    "Mod1+d" = null;
    "Mod1+j" = null;
    "Mod1+k" = null;
    "Mod1+l" = null;
    "Mod1+Shift+h" = null;
    "Mod1+Shift+j" = null;
    "Mod1+Shift+k" = null;
    "Mod1+Shift+l" = null;
    "Mod1+b" = null;
    "Mod1+f" = null;
    "Mod1+a" = null;
    "Mod1+e" = null;
    "Mod1+space" = null;
    "Mod1+Shift+space" = null;
    "Mod1+7" = null;
    "Mod1+8" = null;
    "Mod1+9" = null;
    "Mod1+0" = null;
    "Mod1+Shift+7" = null;
    "Mod1+Shift+8" = null;
    "Mod1+Shift+9" = null;
    "Mod1+Shift+0" = null;
    "Mod1+minus" = null;
    "Mod1+Shift+minus" = null;
    "Mod1+Shift+c" = null;
    "Mod1+Shift+e" = null;
    "Mod1+r" = null;
    # F3 is not a workspace. Neither Alt+F3 nor Alt+Shift+F3 is assigned.
    "Mod1+F3" = null;
    "Mod1+Shift+F3" = null;
    # Reserved for the monitor-local application switcher (not focus mode_toggle).
    "Mod1+Tab" = null;
  };

  workspaceBindings = {
    "Mod1+1" = ''workspace "1:1"'';
    "Mod1+Shift+1" = ''move container to workspace "1:1"'';
    "Mod1+2" = ''workspace "2:2"'';
    "Mod1+Shift+2" = ''move container to workspace "2:2"'';
    "Mod1+3" = ''workspace "3:3"'';
    "Mod1+Shift+3" = ''move container to workspace "3:3"'';
    "Mod1+F1" = ''workspace "4:F1"'';
    "Mod1+Shift+F1" = ''move container to workspace "4:F1"'';
    "Mod1+F2" = ''workspace "5:F2"'';
    "Mod1+Shift+F2" = ''move container to workspace "5:F2"'';
    "Mod1+4" = ''workspace "6:4"'';
    "Mod1+Shift+4" = ''move container to workspace "6:4"'';
    "Mod1+5" = ''workspace "7:5"'';
    "Mod1+Shift+5" = ''move container to workspace "7:5"'';
    "Mod1+6" = ''workspace "8:6"'';
    "Mod1+Shift+6" = ''move container to workspace "8:6"'';
  };
in
{
  home.packages = with pkgs; [
    vicinae
    lxqt.lxqt-policykit
    microphoneToggle
    typeBacktick
    typeTilde
    windowRules
    windowSwitcher
    scrollAction
    capture
    recording
    displayConfig
    wallpaper
    pkgs.brightnessctl
    pkgs.wev
  ];

  services.dunst = {
    enable = true;
    settings = {
      global = {
        font = "Noto Sans 10";
        frame_width = 1;
        separator_color = "#${lib.toLower theme.base16Scheme.base02}";
        corner_radius = 0;
      };
      urgency_low = {
        background = theme.panel;
        foreground = theme.foreground;
        frame_color = theme.muted;
      };
      urgency_normal = {
        background = theme.background;
        foreground = theme.foreground;
        frame_color = theme.activeBorder;
      };
      urgency_critical = {
        background = theme.background;
        foreground = theme.foreground;
        frame_color = theme.red;
      };
    };
  };

  wayland.windowManager.sway = {
    enable = true;
    # NixOS owns the Sway package, session entry and systemd/DBus integration.
    package = null;
    systemd.enable = false;

    # The NixOS Sway module places critical session integration in this
    # directory. Home Manager's generated config must include it explicitly.
    extraConfigEarly = ''
      include /etc/sway/config.d/*
    '';

    # Release bindings are required for hold-to-scroll; the generated keymap
    # above owns the key-down event and these stop the matching worker.
    extraConfig = ''
      include ${config.xdg.configHome}/sway/outputs.conf
      bindsym --release Mod4+a exec workstation-scroll stop super-a
      bindsym --release Mod4+z exec workstation-scroll stop super-z
      bindsym button8 exec workstation-scroll start xbutton1
      bindsym --release button8 exec workstation-scroll stop xbutton1
      bindsym button9 exec workstation-scroll start xbutton2
      bindsym --release button9 exec workstation-scroll stop xbutton2
    '';

    config = {
      modifier = "Mod1";
      terminal = "kitty";
      menu = "vicinae toggle";
      bindkeysToCode = true;

      fonts = {
        names = [ "Noto Sans" ];
        size = 10.0;
      };

      window = {
        titlebar = false;
        border = 1;
      };

      floating = {
        modifier = "Mod1";
        titlebar = false;
        border = 1;
        criteria = [
          { window_type = "dialog"; }
          { window_type = "utility"; }
          { window_type = "toolbar"; }
          { window_type = "splash"; }
        ];
      };

      focus = {
        followMouse = "no";
        mouseWarping = false;
        wrapping = "no";
      };

      gaps = {
        inner = 0;
        outer = 0;
        smartGaps = "off";
        smartBorders = "off";
      };

      workspaceAutoBackAndForth = false;

      colors = lib.mkForce {
        focused = {
          border = theme.activeBorder;
          background = theme.background;
          text = theme.foreground;
          indicator = theme.blue;
          childBorder = theme.activeBorder;
        };
        focusedInactive = {
          border = theme.inactiveBorder;
          background = theme.background;
          text = theme.foreground;
          indicator = theme.muted;
          childBorder = theme.inactiveBorder;
        };
        unfocused = {
          border = theme.inactiveBorder;
          background = theme.background;
          text = theme.muted;
          indicator = theme.inactiveBorder;
          childBorder = theme.inactiveBorder;
        };
        urgent = {
          border = theme.red;
          background = theme.background;
          text = theme.foreground;
          indicator = theme.red;
          childBorder = theme.red;
        };
        placeholder = {
          border = theme.inactiveBorder;
          background = theme.panel;
          text = theme.muted;
          indicator = theme.inactiveBorder;
          childBorder = theme.inactiveBorder;
        };
        background = theme.background;
      };

      keybindings =
        disabledDefaultBindings
        // workspaceBindings
        // {
          "Mod1+Left" = "focus left";
          "Mod1+Right" = "focus right";
          "Mod1+Up" = "focus up";
          "Mod1+Down" = "focus down";
          "Mod1+Shift+Left" = "move left";
          "Mod1+Shift+Right" = "move right";
          "Mod1+Shift+Up" = "move up";
          "Mod1+Shift+Down" = "move down";

          "Mod1+s" = "workspace next";
          "Mod1+F4" = "kill";
          "Mod1+u" = "resize shrink width 5 ppt or 5 px";
          "Mod1+p" = "resize grow width 5 ppt or 5 px";
          "Mod1+t" = "floating toggle";
          "Mod1+h" = "splith";
          "Mod1+v" = "splitv";
          "Mod1+w" = "layout tabbed";

          "Ctrl+Mod1+t" = "exec kitty";
          "Ctrl+Mod1+m" = "exec workstation-microphone-toggle";

          # Hardware media keys are emitted by firmware after Fn is pressed.
          "XF86AudioRaiseVolume" = "exec ${pkgs.wireplumber}/bin/wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+";
          "XF86AudioLowerVolume" = "exec ${pkgs.wireplumber}/bin/wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-";
          "XF86AudioMute" = "exec ${pkgs.wireplumber}/bin/wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle";
          "XF86AudioMicMute" = "exec workstation-microphone-toggle";
          "XF86MonBrightnessUp" = "exec ${pkgs.brightnessctl}/bin/brightnessctl set 5%+";
          "XF86MonBrightnessDown" = "exec ${pkgs.brightnessctl}/bin/brightnessctl set 5%-";
          "Mod4+space" = "exec vicinae toggle";
          "Mod4+v" = "exec vicinae deeplink vicinae://extensions/vicinae/clipboard/history";
          "Mod4+l" = "exec ${pkgs.systemd}/bin/systemctl --user start workstation-lock.service";
          "Mod4+Shift+s" = "exec workstation-capture clipboard";
          "Mod4+Shift+e" = "exec workstation-capture save";
          "Mod4+Shift+o" = "exec workstation-capture ocr";
          "Mod4+e" = "exec kitty -- yazi";
          # The switcher queries the Wayland pointer position and only cycles
          # application windows on the output containing that pointer.
          "Mod1+Tab" = "exec workstation-window-switcher";
          "Mod1+Shift+Tab" = "exec workstation-window-switcher --backward";
          "Mod4+a" = "exec workstation-scroll start super-a";
          "Mod4+z" = "exec workstation-scroll start super-z";
          "Mod4+Mod1+a" = "exec workstation-scroll speed";
          "Mod4+Shift+x" = "exec workstation-recording toggle";
          "Print" = "exec workstation-capture screen";
          "Mod1+Print" = "exec workstation-capture window";

          # Type literal characters independently of the active keyboard layout.
          "Ctrl+Escape" = "exec workstation-type-backtick";
          "Ctrl+Mod1+Shift+t" = "exec workstation-type-tilde";
        };

      keycodebindings = {
        # On a standard PC keyboard keycode 49 is the physical grave/tilde key.
        # Bare grave switches US/RU layouts; Super+grave toggles fullscreen.
        # Fullscreen is independent of floating/tiling state: a floating window
        # remains floating and returns to its previous floating geometry.
        "49" = "input type:keyboard xkb_switch_layout next";
        "Mod4+49" = "fullscreen toggle";
      };

      input = {
        "*" = {
          xkb_layout = "us,ru";
        };
        "type:pointer" = {
          accel_profile = "flat";
          pointer_accel = "0";
        };
      };

      startup = [
        { command = "vicinae server"; }
        { command = "lxqt-policykit-agent"; }
        { command = "workstation-scroll session-start"; }
      ];
    };
  };

  systemd.user.services = {
    workstation-lock = {
      Unit = {
        Description = "Lock the Sway session and manage display power while locked";
        PartOf = [ "sway-session.target" ];
        After = [ "sway-session.target" ];
      };
      Service = {
        Type = "notify";
        NotifyAccess = "main";
        TimeoutStartSec = "20s";
        TimeoutStopSec = "10s";
        KillMode = "control-group";
        ExecStart = "${lockSession}/bin/workstation-lock-session";
        ExecStopPost = "${pkgs.sway}/bin/swaymsg 'output * power on'";
      };
    };

    workstation-idle = {
      Unit = {
        Description = "Automatic and pre-suspend Sway session locking";
        PartOf = [ "sway-session.target" ];
        After = [ "sway-session.target" ];
      };
      Service = {
        ExecStart = "${idleManager}/bin/workstation-idle-manager";
        Restart = "on-failure";
        RestartSec = "2s";
      };
      Install.WantedBy = [ "sway-session.target" ];
    };

    workstation-wallpaper = {
      Unit = {
        Description = "Wayland wallpaper for the Sway session";
        PartOf = [ "sway-session.target" ];
        After = [ "sway-session.target" ];
      };
      Service = {
        ExecStart = "${wallpaper}/bin/workstation-wallpaper start";
        Restart = "on-failure";
        RestartSec = "5s";
      };
      Install.WantedBy = [ "sway-session.target" ];
    };

    workstation-window-rules = {
      Unit = {
        Description = "Apply persistent Sway application floating rules";
        PartOf = [ "sway-session.target" ];
        After = [ "sway-session.target" ];
      };
      Service = {
        ExecStart = "${windowRules}/bin/workstation-window-rules watch";
        Restart = "on-failure";
        RestartSec = "2s";
      };
      Install.WantedBy = [ "sway-session.target" ];
    };
  };

  home.activation.ensureSwayOutputConfig = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    output_config="${config.xdg.configHome}/sway/outputs.conf"
    if [ ! -e "$output_config" ]; then
      $DRY_RUN_CMD mkdir -p "$(dirname "$output_config")"
      $DRY_RUN_CMD install -m 600 /dev/null "$output_config"
    fi
  '';

  home.file.".local/share/vicinae/scripts/window-behavior.py" = {
    source = ../scripts/vicinae/window-behavior.py;
    executable = true;
  };
}
