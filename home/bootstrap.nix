{ lib, pkgs, ... }:
let
  theme = import ./theme.nix;
  cursorPackage = import ./cursor-package.nix { inherit pkgs; };

  bootstrapApply = pkgs.writeScriptBin "bootstrap-apply" (
    builtins.readFile ../scripts/bootstrap/apply.sh
  );
in
{
  imports = [
    ./bootstrap-sway.nix
    ./bootstrap-waybar.nix
    ./kitty.nix
    ./zsh.nix
  ];

  home.username = "ilumjin";
  home.homeDirectory = "/home/ilumjin";
  home.stateVersion = "26.11";

  home.packages = with pkgs; [
    google-chrome
    vicinae
    thunar
    python3
    nixfmt
    jq
    ripgrep
    curl
    wget
    rsync
    libnotify
    wl-clipboard
    xdg-utils
    lxqt.lxqt-policykit
    nerd-fonts.fira-code
    papirus-icon-theme
    bootstrapApply
  ];

  home.sessionVariables.BROWSER = "google-chrome-stable";

  gtk.enable = true;
  gtk.iconTheme = {
    package = pkgs.papirus-icon-theme;
    name = "Papirus-Dark";
  };

  # GTK3 styles the Bootstrap-only Thunar UI. GTK4 styles the system input
  # controls panel. Both consume the same local Atom One Dark semantic palette.
  gtk.gtk3.extraCss = ''
    @define-color theme_bg_color ${theme.background};
    @define-color theme_fg_color ${theme.foreground};
    @define-color theme_base_color ${theme.panel};
    @define-color theme_text_color ${theme.foreground};
    @define-color theme_selected_bg_color ${theme.blue};
    @define-color theme_selected_fg_color ${theme.background};
    @define-color borders ${theme.inactiveBorder};

    * {
      color: @theme_fg_color;
      border-radius: 0;
      outline-color: ${theme.blue};
    }

    window,
    dialog,
    .background {
      background-color: @theme_bg_color;
      color: @theme_fg_color;
    }

    headerbar,
    .titlebar {
      background-color: ${theme.panel};
      color: @theme_fg_color;
      border-bottom: 1px solid ${theme.inactiveBorder};
      box-shadow: none;
    }

    button {
      background-color: ${theme.inactiveBorder};
      color: @theme_fg_color;
      border: 1px solid ${theme.inactiveBorder};
      box-shadow: none;
    }

    button:hover {
      background-color: ${theme.activeBorder};
    }

    button:checked,
    button:active,
    treeview.view:selected,
    *:selected {
      background-color: @theme_selected_bg_color;
      color: @theme_selected_fg_color;
    }

    entry,
    textview,
    treeview.view,
    list,
    row {
      background-color: @theme_base_color;
      color: @theme_text_color;
    }

    scrollbar trough {
      background-color: ${theme.panel};
    }

    scrollbar slider {
      background-color: ${theme.muted};
    }
  '';

  gtk.gtk4.extraCss = ''
    @define-color accent_color ${theme.blue};
    @define-color accent_bg_color ${theme.blue};
    @define-color accent_fg_color ${theme.background};
    @define-color window_bg_color ${theme.background};
    @define-color window_fg_color ${theme.foreground};
    @define-color view_bg_color ${theme.panel};
    @define-color view_fg_color ${theme.foreground};
    @define-color headerbar_bg_color ${theme.panel};
    @define-color headerbar_fg_color ${theme.foreground};
    @define-color popover_bg_color ${theme.panel};
    @define-color popover_fg_color ${theme.foreground};
    @define-color card_bg_color ${theme.panel};
    @define-color card_fg_color ${theme.foreground};
    @define-color borders ${theme.inactiveBorder};

    window,
    popover,
    dialog {
      background-color: @window_bg_color;
      color: @window_fg_color;
    }

    headerbar {
      background-color: @headerbar_bg_color;
      color: @headerbar_fg_color;
      box-shadow: none;
    }

    button {
      background-color: ${theme.inactiveBorder};
      color: ${theme.foreground};
      border: 1px solid ${theme.inactiveBorder};
      border-radius: 0;
      box-shadow: none;
    }

    button:hover {
      background-color: ${theme.activeBorder};
    }

    button:checked,
    button:active,
    row:selected,
    *:selected {
      background-color: @accent_bg_color;
      color: @accent_fg_color;
    }

    entry,
    textview,
    listview,
    columnview,
    treeview {
      background-color: @view_bg_color;
      color: @view_fg_color;
    }

    scrollbar trough {
      background-color: ${theme.panel};
    }

    scrollbar slider {
      background-color: ${theme.muted};
    }
  '';

  # Bootstrap uses the same reproducible One Dark cursor artwork as
  # Workstation, but at the larger 48 px size requested for the recovery UI.
  home.pointerCursor = {
    package = cursorPackage;
    name = "Simp1e-One-Dark";
    size = 48;
    gtk.enable = true;
    sway.enable = true;
    x11.enable = true;
  };

  services.dunst = {
    enable = true;
    settings = {
      global = {
        font = "Noto Sans 10";
        frame_width = 1;
        separator_color = "frame";
        corner_radius = 0;
      };
      urgency_low = {
        background = (import ./theme.nix).panel;
        foreground = (import ./theme.nix).foreground;
        frame_color = (import ./theme.nix).muted;
      };
      urgency_normal = {
        background = (import ./theme.nix).background;
        foreground = (import ./theme.nix).foreground;
        frame_color = (import ./theme.nix).activeBorder;
      };
      urgency_critical = {
        background = (import ./theme.nix).background;
        foreground = (import ./theme.nix).foreground;
        frame_color = (import ./theme.nix).red;
      };
    };
  };

  xdg.mimeApps = {
    enable = true;
    defaultApplications = {
      "text/html" = [ "google-chrome.desktop" ];
      "application/xhtml+xml" = [ "google-chrome.desktop" ];
      "x-scheme-handler/http" = [ "google-chrome.desktop" ];
      "x-scheme-handler/https" = [ "google-chrome.desktop" ];
      "inode/directory" = [ "thunar.desktop" ];
    };
  };

  # The shared Zsh module targets Yazi in Workstation. Bootstrap intentionally
  # overrides only reveal(), opening the parent directory in its Thunar UI.
  programs.zsh.initContent = lib.mkAfter ''
    reveal() {
      if (( $# != 1 )); then
        print -u2 'Usage: reveal PATH'
        return 2
      fi
      local target="''${1:a}"
      local directory
      if [[ -d "$target" ]]; then
        directory="$target"
      else
        directory="''${target:h}"
      fi
      thunar "$directory" >/dev/null 2>&1 &!
    }
  '';
}
