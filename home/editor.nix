{ pkgs, ... }:
let
  theme = import ./theme.nix;
  # Managed defaults; change them in this module and rebuild.
  freshConfig = {
    theme = "atom-one-dark.json";
    editor = {
      auto_save_enabled = true;
      auto_save_interval_secs = 30;
    };
    lsp = {
      nix = { command = "nixd"; };
    };
  };
in
{
  home.packages = with pkgs; [
    fresh-editor
    (if pkgs ? intellij-idea then pkgs.intellij-idea else pkgs.jetbrains.idea)
  ];
  home.sessionVariables = {
    EDITOR = "fresh";
    VISUAL = "fresh";
    FRESH_NO_DESKTOP = "1";
  };

  xdg.configFile."fresh/config.json".text = builtins.toJSON freshConfig;
  xdg.configFile."fresh/themes/atom-one-dark.json".text = builtins.toJSON {
    name = "Atom One Dark";
    extends = "builtin://dark";
    editor = {
      bg = theme.background;
      fg = theme.foreground;
      cursor = theme.foreground;
      selection_bg = "#3E4451";
      current_line_bg = theme.panel;
    };
    syntax = {
      keyword = theme.purple;
      string = theme.green;
      comment = theme.muted;
      number = theme.yellow;
      function = theme.blue;
      type = theme.yellow;
      variable = theme.red;
    };
  };

  programs.vscode = {
    enable = true;
    profiles.default = {
      extensions = with pkgs.vscode-extensions; [
        llvm-vs-code-extensions.vscode-clangd
        ms-vscode.cmake-tools
        redhat.java
      ];
      userSettings = {
        "workbench.colorTheme" = "Default Dark Modern";
        "workbench.colorCustomizations" = {
          "editor.background" = theme.background;
          "editor.foreground" = theme.foreground;
          "sideBar.background" = theme.panel;
          "activityBar.background" = theme.panel;
          "statusBar.background" = theme.panel;
        };
        "editor.fontFamily" = "'FiraCode Nerd Font Mono', monospace";
        "editor.fontLigatures" = false;
        "editor.minimap.enabled" = false;
        "editor.quickSuggestions" = false;
        "editor.suggestOnTriggerCharacters" = false;
        "editor.inlineSuggest.enabled" = false;
        "editor.parameterHints.enabled" = false;
        "files.autoSave" = "afterDelay";
        "files.trimTrailingWhitespace" = true;
      };
    };
  };

  xdg.desktopEntries.fresh-local = {
    name = "Fresh";
    exec = "wezterm start --always-new-process -- fresh %F";
    terminal = false;
    type = "Application";
    categories = [ "Development" "TextEditor" ];
    mimeType = [ "text/plain" "text/markdown" "text/x-c" "text/x-c++" "text/x-python" ];
  };
  xdg.mimeApps.defaultApplications = {
    "text/plain" = [ "fresh-local.desktop" ];
    "text/markdown" = [ "fresh-local.desktop" ];
    "text/x-c" = [ "fresh-local.desktop" ];
    "text/x-c++" = [ "fresh-local.desktop" ];
    "text/x-python" = [ "fresh-local.desktop" ];
  };
}
