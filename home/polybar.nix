{ pkgs, ... }:
let
  theme = import ./theme.nix;
  panel = pkgs.writeShellApplication {
    name = "workstation-panel";
    runtimeInputs = with pkgs; [
      python3 i3 xkb-switch iproute2 wireplumber brightnessctl ddcutil
      playerctl power-profiles-daemon yad libnotify xclip wezterm
      btop networkmanager pavucontrol pipewire docker lazydocker systemd kdePackages.kdeconnect-kde xdg-utils psmisc
    ];
    text = ''
      exec python3 ${../scripts/polybar}/panel.py "$@"
    '';
  };
  command = "${panel}/bin/workstation-panel";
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
    modules-left = workspace timer stopwatch phone syncthing music docker recording
    modules-right = camera battery brightness gpu cpu ram speed network mic volume layout tray date
    enable-ipc = true
    wm-restack = i3

    [module/recording]
    type = custom/script
    exec = region-record status
    interval = 1
    format-foreground = ${theme.red}
    click-left = region-record toggle

    [module/cpu]
    type = internal/cpu
    interval = 2
    label = C%percentage%%
    format = <label>
    format-prefix =
    click-left = ${command} monitor

    [module/ram]
    type = internal/memory
    interval = 2
    label = R%percentage_used%%
    format = <label>
    click-left = ${command} monitor

    [module/date]
    type = internal/date
    interval = 1
    date = %d/%m
    time = %H:%M
    label = %date% %time%
    format = <label>
    click-left = ${command} calendar

    [module/tray]
    type = internal/tray
    tray-spacing = 2px
    tray-size = 65%

    ${scriptModule "workspace" 1 ''
      format-foreground = ${theme.blue}
      click-left = ${command} workspace menu
    ''}
    ${scriptModule "music" 2 ''
      click-left = ${command} music play-pause
      click-right = ${command} music next
      scroll-up = ${command} music previous
      scroll-down = ${command} music next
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
    ${scriptModule "gpu" 3 "click-left = ${command} monitor"}
    ${scriptModule "speed" 2 "click-left = ${command} monitor"}
    ${scriptModule "network" 3 "click-left = ${command} connections"}
    ${scriptModule "volume" 1 ''
      click-left = ${command} volume toggle
      click-right = ${command} audio-settings
      scroll-up = ${command} volume up
      scroll-down = ${command} volume down
    ''}
    ${scriptModule "brightness" 5 ''
      scroll-up = ${command} brightness up
      scroll-down = ${command} brightness down
    ''}
    ${scriptModule "battery" 10 "click-left = ${command} battery menu"}
    ${scriptModule "mic" 2 ''
      click-left = ${command} mic toggle
      click-right = ${command} audio-settings
    ''}
    ${scriptModule "docker" 3 "click-left = ${command} docker open"}
    ${scriptModule "syncthing" 5 "click-left = ${command} syncthing open"}
    ${scriptModule "phone" 5 "click-left = ${command} phone open"}
    ${scriptModule "camera" 1 "click-right = ${command} camera details"}
    ${scriptModule "layout" 1 ""}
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
