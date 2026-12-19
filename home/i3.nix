{ pkgs, lib, ... }:
let
  theme = import ./theme.nix;
  workspaceKeys = [ "1" "2" "3" "F1" "F2" "F3" "4" "5" "6" ];
  # Numeric prefixes keep i3's next-workspace order independent of the labels.
  workspaces = lib.imap1 (index: key: { inherit key; name = "${toString index}:${key}"; }) workspaceKeys;
  workspaceBindings = lib.concatMapStringsSep "\n" (ws: ''
    bindsym --to-code Mod1+${ws.key} workspace "${ws.name}"
    bindsym --to-code Mod1+Shift+${ws.key} move container to workspace "${ws.name}"
  '') workspaces;

  screenshot = pkgs.writeShellApplication {
    name = "screenshot-clipboard";
    runtimeInputs = [ pkgs.maim pkgs.xclip ];
    text = ''
      tmp=$(mktemp)
      trap 'rm -f -- "$tmp"' EXIT
      if maim -s "$tmp" && test -s "$tmp"; then
        xclip -selection clipboard -t image/png -i "$tmp"
      fi
    '';
  };
in
{
  xdg.enable = true;
  home.packages = with pkgs; [
    vicinae
    xclip
    xkb-switch
    xsetroot
    i3lock
    xss-lock
    lxqt.lxqt-policykit
    libnotify
    maim
    screenshot
  ];

  # The system module registers the i3 session with Ly. Home Manager owns its config.
  xdg.configFile."i3/config".text = ''
    font pango:Noto Sans 10
    default_border pixel 1
    default_floating_border pixel 1
    gaps inner 1
    gaps outer 0
    smart_gaps off
    focus_follows_mouse no
    mouse_warping none
    floating_modifier Mod1

    client.focused          ${theme.activeBorder} ${theme.background} ${theme.foreground} ${theme.activeBorder} ${theme.activeBorder}
    client.focused_inactive ${theme.inactiveBorder} ${theme.background} ${theme.foreground} ${theme.inactiveBorder} ${theme.inactiveBorder}
    client.unfocused        ${theme.inactiveBorder} ${theme.background} ${theme.muted} ${theme.inactiveBorder} ${theme.inactiveBorder}
    client.urgent           ${theme.red} ${theme.background} ${theme.foreground} ${theme.red} ${theme.red}

    ${workspaceBindings}
    bindsym --to-code Mod1+s workspace next
    bindsym Mod1+Left focus left
    bindsym Mod1+Right focus right
    bindsym Mod1+Up focus up
    bindsym Mod1+Down focus down
    bindsym Mod1+Shift+Left move left
    bindsym Mod1+Shift+Right move right
    bindsym Mod1+Shift+Up move up
    bindsym Mod1+Shift+Down move down

    bindsym Mod1+F4 kill
    bindsym Mod4+Escape exec --no-startup-id workstation-panel tray hide
    # Width first; preferred automatic resizing direction is to be tested.
    bindsym --to-code Mod1+u resize shrink width 5 px or 5 ppt
    bindsym --to-code Mod1+p resize grow width 5 px or 5 ppt
    bindsym --to-code Mod1+t floating toggle
    bindsym Mod1+Tab focus mode_toggle
    bindsym --to-code Mod1+h split h
    bindsym --to-code Mod1+v split v
    bindsym --to-code Mod1+w layout tabbed
    bindsym --to-code Mod1+Shift+r restart
    bindsym --to-code Mod1+Ctrl+r reload

    # Physical grave key on a standard PC X11 keyboard. Verify on the VM.
    bindcode 49 exec --no-startup-id xkb-switch -n
    bindcode Mod4+49 fullscreen toggle
    bindsym Ctrl+Mod1+t exec --no-startup-id wezterm
    bindsym Mod4+space exec --no-startup-id vicinae toggle
    bindsym --to-code Mod4+v exec --no-startup-id vicinae deeplink vicinae://extensions/vicinae/clipboard/history
    bindsym --to-code Mod4+l exec --no-startup-id loginctl lock-session
    bindsym --to-code Mod4+Shift+s exec --no-startup-id screenshot-clipboard

    for_window [class="(?i)^stalonetray$"] floating enable, border pixel 1
    for_window [class="(?i)^yad$"] floating enable
    for_window [window_type="dialog"] floating enable
    for_window [window_type="utility"] floating enable
    for_window [title="(?i)^picture.in.picture$"] floating enable
    for_window [class="(?i)^vicinae$"] floating enable
    for_window [class="(?i)^lxqt-policykit-agent$"] floating enable

    exec --no-startup-id vicinae server
    exec --no-startup-id lxqt-policykit-agent
    exec --no-startup-id xss-lock --transfer-sleep-lock -- i3lock -n -c ${lib.removePrefix "#" theme.background}
    exec_always --no-startup-id xsetroot -solid '${theme.background}'

    exec_always --no-startup-id sh -c 'systemctl --user import-environment DISPLAY; if test -n "$XAUTHORITY"; then systemctl --user import-environment XAUTHORITY; fi; systemctl --user restart workstation-polybar.service'
    bindsym --to-code Mod4+e exec --no-startup-id wezterm start --always-new-process -- yazi
    bindsym Print exec --no-startup-id capture-file screen
    bindsym Mod1+Print exec --no-startup-id capture-file window
    bindsym --to-code Mod4+Shift+e exec --no-startup-id flameshot gui
    bindsym --to-code Mod4+Shift+x exec --no-startup-id region-record toggle
    bindsym --to-code Mod4+Ctrl+Shift+x exec --no-startup-id region-record stop
    exec --no-startup-id systemctl --user start workstation-mpd-mpris.service
    # App assignments are deferred. Bare Shift+E/X must remain normal typing.
    # Super+Alt+C is handled in WezTerm when Yazi is foreground.
  '';
}
