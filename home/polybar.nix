{ pkgs, ... }:
let
  theme = import ./theme.nix;
  panel = pkgs.writeShellApplication {
    name = "workstation-panel";
    runtimeInputs = with pkgs; [
      python3 i3 xkb-switch iproute2 wireplumber brightnessctl ddcutil
      playerctl power-profiles-daemon yad libnotify xclip wezterm
      btop networkmanager pavucontrol pipewire docker lazydocker systemd kdePackages.kdeconnect-kde xdg-utils psmisc wirelesstools xrandr polybar
    ];
    text = ''
      exec python3 ${../scripts/polybar}/panel.py "$@"
    '';
  };
  command = "${panel}/bin/workstation-panel";
  # The prefix disappears together with the custom/script module on empty output.
  optionalGroupPrefix = ''
    format-prefix = "│ "
    format-prefix-foreground = ${theme.muted}
  '';
  scriptModule = name: interval: extra: ''
    [module/${name}]
    type = custom/script
    exec = ${command} ${name}
    interval = ${toString interval}
    format = <label>
    label = %output%
    ${extra}
  '';
in
{
  home.packages = with pkgs; [
    polybar panel playerctl brightnessctl ddcutil btop pavucontrol yad
  ];

  xdg.configFile."polybar/config.ini".text = ''
    [bar/main]
    width = 100%
    height = 25
    bottom = true
    fixed-center = false
    background = ${theme.panel}
    foreground = ${theme.foreground}
    font-0 = FiraCode Nerd Font Mono:size=9;2
    padding-left = 1
    padding-right = 1
    module-margin = 2px
    modules-left = workspace sep1 syncthing phone sep2 cpu ram gpu docker sep3 timer stopwatch music sep4 tray-arrow tray
    modules-right = recording mic camera sep5 network speed sep6 volume brightness layout sep7 date battery
    enable-ipc = true
    wm-restack = i3

    ${builtins.concatStringsSep "\n" (builtins.genList (i: ''
      [module/sep${toString (i + 1)}]
      type = custom/text
      content = │
      content-foreground = ${theme.muted}
    '') 7)}

    [module/recording]
    type = custom/script
    exec = region-record status
    interval = 1
    click-left = region-record toggle
    click-right = region-record stop

    [module/cpu]
    type = internal/cpu
    interval = 2
    label = C%percentage:3%%
    format = <label>
    format-prefix =
    

    [module/ram]
    type = internal/memory
    interval = 2
    label = R%percentage_used:3%%
    format = <label>
    

    [module/date]
    type = internal/date
    interval = 1
    date = %a %d/%m
    time = %H:%M
    label = %date% %time%
    format = <label>
    click-left = ${command} calendar

    [module/tray-arrow]
    type = custom/text
    content = ›
    click-left = ${command} tray toggle

    [module/tray]
    type = internal/tray
    tray-spacing = 2px
    tray-size = 65%

    ${scriptModule "workspace" 1 ''
      format-foreground = ${theme.blue}
      
    ''}
    ${scriptModule "music" 2 ''
      ${optionalGroupPrefix}
      click-left = ${command} music menu
      click-right = ${command} music open
      scroll-up = ${command} music volume-up
      scroll-down = ${command} music volume-down
    ''}
    ${scriptModule "timer" 1 ''
      format-foreground = ${theme.yellow}
      click-left = ${command} timer toggle
      click-right = ${command} timer reset
      click-middle = ${command} timer set
      scroll-up = ${command} timer up
      scroll-down = ${command} timer down
    ''}
    ${scriptModule "stopwatch" 1 ''
      format-foreground = ${theme.blue}
      click-left = ${command} stopwatch toggle
      click-right = ${command} stopwatch reset
      click-middle = ${command} stopwatch copy
      scroll-up = ${command} stopwatch up
      scroll-down = ${command} stopwatch down
    ''}
    ${scriptModule "gpu" 3 ""}
    ${scriptModule "speed" 2 ""}
    ${scriptModule "network" 3 "click-left = ${command} connections"}
    ${scriptModule "volume" 1 ''
      click-left = ${command} volume menu
      click-right = ${command} audio-settings
      scroll-up = ${command} volume up
      scroll-down = ${command} volume down
    ''}
    ${scriptModule "brightness" 5 ''
      click-left = ${command} brightness menu
      scroll-up = ${command} brightness up
      scroll-down = ${command} brightness down
    ''}
    ${scriptModule "battery" 10 ''
      ${optionalGroupPrefix}
      click-left = ${command} battery menu
    ''}
    ${scriptModule "mic" 2 ''
      click-left = ${command} mic toggle
      click-right = ${command} mic menu
    ''}
    ${scriptModule "docker" 3 "click-left = ${command} docker open"}
    ${scriptModule "syncthing" 5 "click-left = ${command} syncthing open"}
    ${scriptModule "phone" 5 "click-left = ${command} phone open"}
    ${scriptModule "camera" 1 "click-right = ${command} camera details"}
    ${scriptModule "layout" 1 "click-left = xkb-switch -n"}
  '';

  systemd.user.services.workstation-polybar = {
    Unit.Description = "Workstation Polybar";
    Service = {
      ExecStart = "${pkgs.polybar}/bin/polybar --reload main";
      Restart = "on-failure";
      RestartSec = 2;
    };
  };
}
