{ pkgs, ... }:
{
  home.packages = [ (if pkgs ? intellij-idea then pkgs.intellij-idea else pkgs.jetbrains.idea) ];
  home.sessionVariables = { EDITOR = "code --wait"; VISUAL = "code --wait"; };
  programs.vscode = {
    enable = true;
    profiles.default = {
      extensions = with pkgs.vscode-extensions; [
        llvm-vs-code-extensions.vscode-clangd
        ms-vscode.cmake-tools
        redhat.java
      ];
      userSettings = builtins.fromJSON (builtins.readFile ./vscode/settings.json) // {
        "java.jdt.ls.java.home" = "${pkgs.jdk25}";
        "java.configuration.runtimes" = [{ name = "JavaSE-25"; path = "${pkgs.jdk25}"; default = true; }];
        "clangd.path" = "${pkgs.clang-tools}/bin/clangd";
      };
      keybindings = builtins.fromJSON (builtins.readFile ./vscode/keybindings.json);
    };
  };
  xdg.mimeApps.defaultApplications = {
    "text/plain" = [ "code.desktop" ];
    "text/markdown" = [ "code.desktop" ];
    "text/x-c" = [ "code.desktop" ];
    "text/x-c++" = [ "code.desktop" ];
    "text/x-python" = [ "code.desktop" ];
  };
}
