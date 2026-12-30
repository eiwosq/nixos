{ pkgs, lib, ... }:
let
  # Expose only three fixed keyd operations to the desktop user. The helper
  # validates every action/state pair before invoking keyd's privileged IPC.
  keydControl = pkgs.writeShellApplication {
    name = "workstation-keyd-control";
    runtimeInputs = [ pkgs.keyd ];
    text = ''
      if [ "$#" -ne 2 ]; then
        echo "Usage: workstation-keyd-control ACTION enable|disable" >&2
        exit 2
      fi

      action="$1"
      state="$2"

      case "$action:$state" in
        right-alt-control:enable)
          exec keyd bind "main.rightalt = leftcontrol"
          ;;
        right-alt-control:disable)
          exec keyd bind "main.rightalt = layer(altgr)"
          ;;
        menu-nav:enable)
          exec keyd bind "main.menu = layer(nav)"
          ;;
        menu-nav:disable)
          exec keyd bind "main.menu = menu"
          ;;
        help-nav:enable)
          exec keyd bind "main.help = layer(nav)"
          ;;
        help-nav:disable)
          exec keyd bind "main.help = help"
          ;;
        *)
          echo "Unsupported keyd action/state: $action/$state" >&2
          exit 2
          ;;
      esac
    '';
  };
in
{
  hardware.graphics.enable = true;
  security.polkit.enable = true;
  programs.dconf.enable = true;

  programs.sway = {
    enable = true;
    wrapperFeatures.gtk = true;
    xwayland.enable = true;
    extraPackages = with pkgs; [
      swayidle
      swaylock
      wl-clipboard
    ];
  };

  # The held-scroll backend creates a narrowly scoped virtual wheel with uinput.
  hardware.uinput.enable = true;

  # keyd changes its effective group to "keyd" before creating its IPC socket.
  # The NixOS module normally drops CAP_SETGID from its bounding set, so add
  # only that capability back to this daemon. The desktop user is deliberately
  # not added to the group; only the fixed root helper can access the socket.
  users.groups.keyd = { };
  systemd.services.keyd.serviceConfig.CapabilityBoundingSet =
    lib.mkAfter [ "CAP_SETGID" ];

  services.keyd = {
    enable = true;
    keyboards.default = {
      ids = [ "*" ];
      settings = {
        main = {
          rightalt = "leftcontrol";
          menu = "layer(nav)";
          help = "layer(nav)";
        };
        nav = {
          left = "home";
          right = "end";
          up = "pageup";
          down = "pagedown";
          backspace = "delete";
        };
      };
    };
  };

  # Only the validated keyd toggle helper is passwordless. The UI/backend
  # cannot run arbitrary keyd commands through sudo.
  environment.systemPackages = [ keydControl ];
  security.sudo.extraRules = [
    {
      users = [ "ilumjin" ];
      runAs = "root";
      commands = [
        {
          command = "/run/current-system/sw/bin/workstation-keyd-control";
          options = [ "NOPASSWD" ];
        }
      ];
    }
  ];

  services.displayManager = {
    defaultSession = "sway";
    ly = {
      enable = true;
      x11Support = false;
    };
  };

  fonts.packages = with pkgs; [
    noto-fonts
    noto-fonts-color-emoji
  ];
}
