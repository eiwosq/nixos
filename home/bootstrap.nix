{ pkgs, ... }:
{
  home.username = "ilumjin";
  home.homeDirectory = "/home/ilumjin";
  home.stateVersion = "26.11";

  programs.kitty = {
    enable = true;
    settings = {
      linux_display_server = "wayland";
      copy_on_select = "no";
    };
  };

  programs.yazi.enable = true;

  services.dunst.enable = true;

  home.packages = with pkgs; [
    google-chrome
    amnezia-vpn
    fuzzel
    python3
    nixfmt
    jq
    ripgrep
    curl
    wget
    rsync
    vim
    libnotify
    wl-clipboard
    xdg-utils
    lxqt.lxqt-policykit
  ];

  home.sessionVariables.BROWSER = "google-chrome-stable";

  xdg.mimeApps = {
    enable = true;
    defaultApplications = {
      "text/html" = [ "google-chrome.desktop" ];
      "application/xhtml+xml" = [ "google-chrome.desktop" ];
      "x-scheme-handler/http" = [ "google-chrome.desktop" ];
      "x-scheme-handler/https" = [ "google-chrome.desktop" ];
    };
  };

  wayland.windowManager.sway = {
    enable = true;

    # NixOS owns the Sway package, session entry and system integration.
    package = null;
    systemd.enable = false;

    extraConfigEarly = ''
      include /etc/sway/config.d/*
    '';

    # App IDs are set explicitly at launch so startup windows can be routed
    # to stable Bootstrap workspaces in the native Wayland session.
    extraConfig = ''
      # Chromium's native Wayland app_id is the desktop ID without .desktop.
      for_window [app_id="google-chrome"] move container to workspace "1: CHATGPT"
      # Fallback for Chrome when it is running through XWayland.
      for_window [class="Google-chrome"] move container to workspace "1: CHATGPT"

      for_window [app_id="bootstrap-terminal"] move container to workspace "2: TERMINAL"
      for_window [class="bootstrap-terminal"] move container to workspace "2: TERMINAL"

      for_window [app_id="bootstrap-yazi"] move container to workspace "3: FILES"
      for_window [class="bootstrap-yazi"] move container to workspace "3: FILES"
    '';

    config = {
      modifier = "Mod4";
      terminal = "kitty --class=bootstrap-terminal";
      menu = "fuzzel --dmenu";
      workspaceAutoBackAndForth = false;

      fonts = {
        names = [ "Noto Sans" ];
        size = 10;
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

      input = {
        "*" = {
          xkb_layout = "us,ru";
        };
      };

      keycodebindings = {
        # The physical grave key (XKB keycode 49) switches US/RU layouts.
        "49" = "input type:keyboard xkb_switch_layout next";
      };

      keybindings = {
        "Mod4+1" = ''workspace "1: CHATGPT"'';
        "Mod4+2" = ''workspace "2: TERMINAL"'';
        "Mod4+3" = ''workspace "3: FILES"'';
        "Mod4+4" = ''workspace "4: EXPERIMENT"'';

        "Mod4+Shift+1" = ''move container to workspace "1: CHATGPT"'';
        "Mod4+Shift+2" = ''move container to workspace "2: TERMINAL"'';
        "Mod4+Shift+3" = ''move container to workspace "3: FILES"'';
        "Mod4+Shift+4" = ''move container to workspace "4: EXPERIMENT"'';

        "Ctrl+Mod1+t" = ''workspace "2: TERMINAL"; exec kitty --class=bootstrap-terminal'';
        "Mod4+b" = ''workspace "1: CHATGPT"; exec google-chrome-stable --ozone-platform=wayland'';
        "Mod4+e" = ''workspace "3: FILES"; exec kitty --class=bootstrap-yazi --title=Yazi yazi'';
        "Mod4+space" = "exec fuzzel";

        "Mod4+Left" = "focus left";
        "Mod4+Right" = "focus right";
        "Mod4+Up" = "focus up";
        "Mod4+Down" = "focus down";
        "Mod4+Shift+Left" = "move left";
        "Mod4+Shift+Right" = "move right";
        "Mod4+Shift+Up" = "move up";
        "Mod4+Shift+Down" = "move down";

        "Mod4+f" = "fullscreen toggle";
        "Mod4+Shift+q" = "kill";
        "Mod4+Shift+c" = "reload";
      };

      # This is a workspace indicator, not a taskbar: no tray, app buttons,
      # window titles or status modules. The status process intentionally
      # emits nothing so swaybar displays only workspace buttons.
      bars = [
        {
          command = "swaybar";
          position = "top";
          workspaceButtons = true;
          workspaceNumbers = true;
          trayOutput = "none";
        }
      ];

      startup = [
        { command = "lxqt-policykit-agent"; }
        { command = "google-chrome-stable --ozone-platform=wayland"; }
        { command = "kitty --class=bootstrap-terminal"; }
        { command = "kitty --class=bootstrap-yazi --title=Yazi yazi"; }
        { command = "swaymsg 'workspace \"1: CHATGPT\"'"; }
      ];
    };
  };
}
