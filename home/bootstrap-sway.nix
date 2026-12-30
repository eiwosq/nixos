{ pkgs, lib, ... }:
let
  theme = import ./theme.nix;

  microphoneToggle = pkgs.writeShellApplication {
    name = "bootstrap-microphone-toggle";
    runtimeInputs = [ pkgs.wireplumber ];
    text = "wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle";
  };

  typeBacktick = pkgs.writeShellApplication {
    name = "bootstrap-type-backtick";
    runtimeInputs = [ pkgs.wtype ];
    text = "printf '\\140' | wtype -";
  };

  typeTilde = pkgs.writeShellApplication {
    name = "bootstrap-type-tilde";
    runtimeInputs = [ pkgs.wtype ];
    text = "printf '~' | wtype -";
  };

  scrollAction = pkgs.writeShellApplication {
    name = "workstation-scroll";
    runtimeInputs = [ pkgs.python3 pkgs.sudo ];
    text = "exec python3 ${../scripts/sway/scroll_action.py} \"$@\"";
  };

  inputControlsPython = pkgs.python3.withPackages (pythonPackages: [
    pythonPackages.pygobject3
  ]);

  gtkRuntime = [
    pkgs.gtk4
    pkgs.glib
    pkgs.gdk-pixbuf
    pkgs.pango
    pkgs.cairo
  ];

  inputControls = pkgs.writeShellApplication {
    name = "bootstrap-input-controls";
    runtimeInputs = [ inputControlsPython scrollAction ] ++ gtkRuntime;
    text = ''
      export GI_TYPELIB_PATH="${lib.makeSearchPath "lib/girepository-1.0" gtkRuntime}''${GI_TYPELIB_PATH:+:$GI_TYPELIB_PATH}"
      export LD_LIBRARY_PATH="${lib.makeLibraryPath gtkRuntime}''${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
      exec ${inputControlsPython}/bin/python3 ${../scripts/sway/input_controls.py} "$@"
    '';
  };

  # Home Manager contributes the standard i3-compatible Mod4 bindings as
  # mkOptionDefault values. Disable unrequested defaults explicitly so the
  # recovery session has exactly four workspaces and no hidden exit/resize/
  # scratchpad or alternate window-management shortcuts.
  disabledDefaultBindings = {
    "Mod4+Return" = null;
    "Mod4+Shift+q" = null;
    "Mod4+d" = null;
    "Mod4+j" = null;
    "Mod4+k" = null;
    "Mod4+l" = null;
    "Mod4+Shift+h" = null;
    "Mod4+Shift+j" = null;
    "Mod4+Shift+k" = null;
    "Mod4+Shift+l" = null;
    "Mod4+s" = null;
    "Mod4+Shift+space" = null;
    "Mod4+Shift+e" = null;
    "Mod4+r" = null;
    "Mod4+5" = null;
    "Mod4+6" = null;
    "Mod4+7" = null;
    "Mod4+8" = null;
    "Mod4+9" = null;
    "Mod4+0" = null;
    "Mod4+Shift+5" = null;
    "Mod4+Shift+6" = null;
    "Mod4+Shift+7" = null;
    "Mod4+Shift+8" = null;
    "Mod4+Shift+9" = null;
    "Mod4+Shift+0" = null;
    "Mod4+minus" = null;
    "Mod4+Shift+minus" = null;
  };
in
{
  home.packages = [
    microphoneToggle
    typeBacktick
    typeTilde
    scrollAction
    inputControls
    pkgs.brightnessctl
    pkgs.wtype
  ];

  wayland.windowManager.sway = {
    enable = true;

    # NixOS owns Sway, session registration and system-level integration.
    package = null;
    systemd.enable = false;

    extraConfigEarly = ''
      include /etc/sway/config.d/*
    '';

    # Release bindings stop held-scroll workers; mouse side buttons use the
    # same backend as Workstation. No application is permanently assigned
    # to a workspace: new windows stay where they were launched.
    extraConfig = ''
      bindsym --release Mod4+a exec workstation-scroll stop super-a
      bindsym --release Mod4+z exec workstation-scroll stop super-z
      bindsym button8 exec workstation-scroll start xbutton1
      bindsym --release button8 exec workstation-scroll stop xbutton1
      bindsym button9 exec workstation-scroll start xbutton2
      bindsym --release button9 exec workstation-scroll stop xbutton2
      for_window [app_id="org.workstation.bootstrap-input-controls"] floating enable
    '';

    config = {
      modifier = "Mod4";
      terminal = "kitty";
      menu = "vicinae toggle";
      bindkeysToCode = true;
      workspaceAutoBackAndForth = false;

      fonts = {
        names = [ "Noto Sans" ];
        size = 10.0;
      };

      window = {
        titlebar = false;
        border = 1;
      };

      floating = {
        modifier = "Mod4";
        titlebar = false;
        border = 1;
      };

      focus = {
        followMouse = "no";
        mouseWarping = false;
        wrapping = "no";
      };

      gaps = {
        inner = 0;
        outer = 0;
      };

      colors = {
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

      input = {
        "*" = {
          xkb_layout = "us,ru";
        };
        "type:pointer" = {
          accel_profile = "flat";
          pointer_accel = "0";
          scroll_factor = "2.0";
        };
        "type:touchpad" = {
          tap = "enabled";
          natural_scroll = "enabled";
          dwt = "enabled";
        };
      };

      # The unmodified physical grave key changes US/RU. Super+grave keeps
      # the Workstation fullscreen gesture without stealing the bare key.
      keycodebindings = {
        "49" = "input type:keyboard xkb_switch_layout next";
        "Mod4+49" = "fullscreen toggle";
      };

      keybindings = disabledDefaultBindings // {
        # Exactly four neutral workspaces. Applications are never routed by
        # app_id/class rules and remain on the workspace from which they launch.
        "Mod4+1" = ''workspace "1"'';
        "Mod4+2" = ''workspace "2"'';
        "Mod4+3" = ''workspace "3"'';
        "Mod4+4" = ''workspace "4"'';

        "Mod4+Shift+1" = ''move container to workspace "1"'';
        "Mod4+Shift+2" = ''move container to workspace "2"'';
        "Mod4+Shift+3" = ''move container to workspace "3"'';
        "Mod4+Shift+4" = ''move container to workspace "4"'';

        "Mod4+Left" = "focus left";
        "Mod4+Right" = "focus right";
        "Mod4+Up" = "focus up";
        "Mod4+Down" = "focus down";
        "Mod4+Shift+Left" = "move left";
        "Mod4+Shift+Right" = "move right";
        "Mod4+Shift+Up" = "move up";
        "Mod4+Shift+Down" = "move down";

        "Mod4+f" = "fullscreen toggle";
        "Mod4+t" = "floating toggle";
        "Mod4+h" = "splith";
        "Mod4+Shift+v" = "splitv";
        "Mod4+w" = "layout tabbed";
        "Mod4+Shift+w" = "layout toggle split";
        "Mod4+u" = "resize shrink width 5 ppt or 5 px";
        "Mod4+p" = "resize grow width 5 ppt or 5 px";

        # Alt+F4 follows the normal desktop convention: close the focused app.
        "Mod1+F4" = "kill";

        "Ctrl+Mod1+t" = "exec kitty";
        "Mod4+b" = "exec google-chrome-stable --ozone-platform=wayland";
        "Mod4+e" = "exec thunar";
        "Mod4+space" = "exec vicinae toggle";
        "Mod4+v" = "exec vicinae deeplink vicinae://extensions/vicinae/clipboard/history";
        "Mod4+i" = "exec bootstrap-input-controls";
        "Mod4+l" = "exec swaylock";
        "Mod4+Shift+c" = "reload";

        "Ctrl+Mod1+m" = "exec bootstrap-microphone-toggle";
        "XF86AudioRaiseVolume" = "exec ${pkgs.wireplumber}/bin/wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+";
        "XF86AudioLowerVolume" = "exec ${pkgs.wireplumber}/bin/wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-";
        "XF86AudioMute" = "exec ${pkgs.wireplumber}/bin/wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle";
        "XF86AudioMicMute" = "exec bootstrap-microphone-toggle";
        "XF86MonBrightnessUp" = "exec ${pkgs.brightnessctl}/bin/brightnessctl set 5%+";
        "XF86MonBrightnessDown" = "exec ${pkgs.brightnessctl}/bin/brightnessctl set 5%-";

        "Mod4+a" = "exec workstation-scroll start super-a";
        "Mod4+z" = "exec workstation-scroll start super-z";
        "Mod4+Mod1+a" = "exec workstation-scroll speed";

        "Ctrl+Escape" = "exec bootstrap-type-backtick";
        "Ctrl+Mod1+Shift+t" = "exec bootstrap-type-tilde";
      };

      # Waybar is intentionally a separate lightweight panel module.
      bars = [ ];

      startup = [
        { command = "vicinae server"; }
        { command = "nm-applet --indicator"; }
        { command = "lxqt-policykit-agent"; }
        { command = "workstation-scroll session-start"; }
        { command = "bootstrap-waybar"; }
        # Sway's initial workspace is 1, so Chrome starts there without an
        # application-assignment rule. Later launches stay on the current one.
        { command = "google-chrome-stable --ozone-platform=wayland"; }
      ];
    };
  };
}
