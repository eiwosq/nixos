{ lib, pkgs, ... }:
let
  theme = import ./theme.nix;
in
{
  programs.kitty = {
    enable = true;

    font = {
      name = "FiraCode Nerd Font Mono";
      size = 10;
    };

    shellIntegration = {
      mode = "no-cursor";
      enableZshIntegration = true;
    };

    settings = {
      linux_display_server = "wayland";

      background = theme.background;
      foreground = theme.foreground;
      selection_background = "#3E4451";
      selection_foreground = theme.foreground;

      cursor = theme.foreground;
      cursor_text_color = theme.background;
      cursor_shape = "beam";
      cursor_blink_interval = 0;

      disable_ligatures = "always";
      # Stylix supplies background_opacity = "1.000000" (fully opaque).
      # Do not redefine it here with a different Nix value type.

      color0 = "#1E2127";
      color1 = theme.red;
      color2 = theme.green;
      color3 = theme.yellow;
      color4 = theme.blue;
      color5 = theme.purple;
      color6 = theme.cyan;
      color7 = theme.foreground;
      color8 = theme.muted;
      color9 = theme.red;
      color10 = theme.green;
      color11 = theme.yellow;
      color12 = theme.blue;
      color13 = theme.purple;
      color14 = theme.cyan;
      color15 = "#C8CCD4";

      scrollback_lines = 100000;
      scrollbar = "never";

      # Kitty interprets padding in points. Confirm the physical pixel size
      # after the actual monitor scale is known.
      window_padding_width = 4;
      window_border_width = 1;
      active_border_color = theme.activeBorder;
      inactive_border_color = theme.inactiveBorder;

      # The first layout is the startup layout. Others remain selectable.
      enabled_layouts = "splits,tall,grid,stack";
      tab_bar_min_tabs = 2;

      # Ask only when closing an OS window that still has running processes.
      confirm_os_window_close = -1;

      # Mouse selection updates PRIMARY but does not overwrite CLIPBOARD.
      copy_on_select = "no";
    };

    keybindings = {
      "ctrl+n" = "new_tab_with_cwd";
      "ctrl+w" = "close_tab";
      "ctrl+tab" = "next_tab";
      "ctrl+shift+tab" = "previous_tab";

      "ctrl+c" = "copy_or_interrupt";
      "ctrl+v" = "paste_from_clipboard";
      "ctrl+f" = "search_scrollback";

      "ctrl+equal" = "change_font_size all +1";
      "ctrl+minus" = "change_font_size all -1";
      "ctrl+0" = "change_font_size all 0";

      "ctrl+alt+v" = "launch --location=vsplit --cwd=current";
      "ctrl+alt+h" = "launch --location=hsplit --cwd=current";

      "ctrl+alt+left" = "neighboring_window left";
      "ctrl+alt+right" = "neighboring_window right";
      "ctrl+alt+up" = "neighboring_window up";
      "ctrl+alt+down" = "neighboring_window down";

      # Launch Codex in another Sway-managed Kitty OS window at the active CWD.
      "ctrl+alt+shift+c" = "launch --type=os-window --cwd=current --title=Codex codex";
    };
  };

  # Yazi 26.9.1 owns these keys in its manager/input/completion layers.
  # Its wrapper sets this Kitty user variable only while Yazi is running,
  # so the general Kitty actions are disabled just for that terminal window.
  programs.kitty.extraConfig = lib.mkAfter ''
    map --when-focus-on var:in_yazi ctrl+c
    map --when-focus-on var:in_yazi ctrl+n
    map --when-focus-on var:in_yazi ctrl+w
    map --when-focus-on var:in_yazi ctrl+f
  '';
}
