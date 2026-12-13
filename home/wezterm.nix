{ ... }:
let
  theme = import ./theme.nix;
in
{
  programs.wezterm = {
    enable = true;
    extraConfig = ''
      local wezterm = require 'wezterm'
      local act = wezterm.action
      local config = wezterm.config_builder()

      config.enable_wayland = false
      config.front_end = 'Software'
      config.font = wezterm.font('FiraCode Nerd Font Mono')
      config.harfbuzz_features = { 'calt=0', 'clig=0', 'liga=0' }
      config.colors = {
        foreground = '${theme.foreground}',
        background = '${theme.background}',
        cursor_bg = '${theme.foreground}',
        cursor_fg = '${theme.background}',
        selection_bg = '#3E4451',
        selection_fg = '${theme.foreground}',
        ansi = {
          '${theme.panel}', '${theme.red}', '${theme.green}', '${theme.yellow}',
          '${theme.blue}', '${theme.purple}', '${theme.cyan}', '${theme.foreground}',
        },
        brights = {
          '${theme.muted}', '${theme.red}', '${theme.green}', '${theme.yellow}',
          '${theme.blue}', '${theme.purple}', '${theme.cyan}', '#FFFFFF',
        },
      }
      config.window_decorations = 'NONE'
      config.window_background_opacity = 1.0
      config.hide_tab_bar_if_only_one_tab = true
      config.enable_scroll_bar = false
      config.window_padding = { left = 4, right = 4, top = 4, bottom = 4 }
      config.default_cursor_style = 'SteadyBar'
      config.cursor_blink_rate = 0
      config.scrollback_lines = 100000

      -- Let Yazi own file-operation shortcuts instead of closing terminal tabs
      -- or pasting clipboard text into its file manager.
      local function is_yazi(pane)
        local name = pane:get_foreground_process_name() or ''
        return name:match('/yazi
        { key = 'n', mods = 'CTRL', action = yazi_or('n', act.SpawnTab 'CurrentPaneDomain') },
        { key = 'w', mods = 'CTRL', action = yazi_or('w', act.CloseCurrentTab { confirm = true }) },
        { key = 'Tab', mods = 'CTRL', action = act.ActivateTabRelative(1) },
        { key = 'Tab', mods = 'CTRL|SHIFT', action = act.ActivateTabRelative(-1) },
        { key = 'c', mods = 'CTRL', action = wezterm.action_callback(function(window, pane)
            if is_yazi(pane) then
              window:perform_action(act.SendKey { key = 'c', mods = 'CTRL' }, pane)
            elseif window:get_selection_text_for_pane(pane) ~= '' then
              window:perform_action(act.CopyTo 'Clipboard', pane)
              window:perform_action(act.ClearSelection, pane)
            else
              window:perform_action(act.SendKey { key = 'c', mods = 'CTRL' }, pane)
            end
          end) },
        { key = 'v', mods = 'CTRL', action = yazi_or('v', act.PasteFrom 'Clipboard') },
        { key = 'f', mods = 'CTRL', action = yazi_or('f', act.Search { CaseInSensitiveString = '' }) },
        { key = '=', mods = 'CTRL', action = act.IncreaseFontSize },
        { key = '-', mods = 'CTRL', action = act.DecreaseFontSize },
        { key = '0', mods = 'CTRL', action = act.ResetFontSize },
        { key = 'c', mods = 'SUPER|ALT', action = wezterm.action_callback(function(window, pane)
            if is_yazi(pane) then
              window:perform_action(act.SendKey { key = 'c', mods = 'ALT' }, pane)
            end
          end) },
      }

      -- Alternate keys to send the original control sequences to terminal apps.
      for _, key in ipairs({ 'n', 'w', 'v', 'f' }) do
        table.insert(config.keys, {
          key = key, mods = 'CTRL|SHIFT',
          action = act.SendKey { key = key, mods = 'CTRL' },
        })
      end

      return config
    '';
  };
}
) ~= nil or name == 'yazi'
      end

      local function yazi_or(key, fallback)
        return wezterm.action_callback(function(window, pane)
          local action = is_yazi(pane) and act.SendKey { key = key, mods = 'CTRL' } or fallback
          window:perform_action(action, pane)
        end)
      end

      config.keys = {
        { key = 'n', mods = 'CTRL', action = act.SpawnTab 'CurrentPaneDomain' },
        { key = 'w', mods = 'CTRL', action = act.CloseCurrentTab { confirm = true } },
        { key = 'Tab', mods = 'CTRL', action = act.ActivateTabRelative(1) },
        { key = 'Tab', mods = 'CTRL|SHIFT', action = act.ActivateTabRelative(-1) },
        { key = 'c', mods = 'CTRL', action = wezterm.action_callback(function(window, pane)
            if window:get_selection_text_for_pane(pane) ~= '' then
              window:perform_action(act.CopyTo 'Clipboard', pane)
              window:perform_action(act.ClearSelection, pane)
            else
              window:perform_action(act.SendKey { key = 'c', mods = 'CTRL' }, pane)
            end
          end) },
        { key = 'v', mods = 'CTRL', action = act.PasteFrom 'Clipboard' },
        { key = 'f', mods = 'CTRL', action = act.Search { CaseInSensitiveString = '' } },
        { key = '=', mods = 'CTRL', action = act.IncreaseFontSize },
        { key = '-', mods = 'CTRL', action = act.DecreaseFontSize },
        { key = '0', mods = 'CTRL', action = act.ResetFontSize },
      }

      -- Alternate keys to send the original control sequences to terminal apps.
      for _, key in ipairs({ 'n', 'w', 'v', 'f' }) do
        table.insert(config.keys, {
          key = key, mods = 'CTRL|SHIFT',
          action = act.SendKey { key = key, mods = 'CTRL' },
        })
      end

      return config
    '';
  };
}
