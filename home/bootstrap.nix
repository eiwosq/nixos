{ lib, pkgs, ... }:
let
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
