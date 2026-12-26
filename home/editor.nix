{ pkgs, ... }:
{
  home.sessionVariables = {
    EDITOR = "code --wait";
    VISUAL = "code --wait";
  };

  programs.vscode = {
    enable = true;
    profiles.default = {
      # Versions are inherited from the pinned Nixpkgs revision.
      # Temporary fallback: Default Dark Modern plus explicit One Dark color
      # overrides. Wire this into Stylix when the desktop theme module is added;
      # do not add a separate VS Code theme extension.
      extensions = with pkgs.vscode-extensions; [
        alefragnani.project-manager
        christian-kohler.path-intellisense
        davidanson.vscode-markdownlint
        github.vscode-pull-request-github
        hediet.vscode-drawio
        llvm-vs-code-extensions.vscode-clangd
        mhutchie.git-graph
        ms-python.debugpy
        ms-python.python
        ms-python.vscode-python-envs
        ms-vscode.cmake-tools
        ms-vscode.cpptools
        oderwat.indent-rainbow
        redhat.java
        redhat.vscode-xml
        redhat.vscode-yaml
        streetsidesoftware.code-spell-checker
        tamasfe.even-better-toml
        usernamehw.errorlens
        vscjava.vscode-gradle
        vscjava.vscode-java-debug
        vscjava.vscode-java-dependency
        vscjava.vscode-java-test
        vscjava.vscode-maven
        yzane.markdown-pdf
        yzhang.markdown-all-in-one
      ];

      userSettings = builtins.fromJSON (builtins.readFile ./vscode/settings.json) // {
        "java.jdt.ls.java.home" = "${pkgs.jdk25}";
        "java.configuration.runtimes" = [
          {
            name = "JavaSE-25";
            path = "${pkgs.jdk25}";
            default = true;
          }
        ];
        "clangd.path" = "${pkgs.clang-tools}/bin/clangd";
      };

      keybindings = builtins.fromJSON (builtins.readFile ./vscode/keybindings.json);
    };
  };

  # Home Manager manages global tasks separately from settings/keybindings.
  xdg.configFile."Code/User/tasks.json".source = ./vscode/tasks.json;

  xdg.mimeApps.defaultApplications = {
    "text/plain" = [ "code.desktop" ];
    "text/markdown" = [ "code.desktop" ];
    "text/x-c" = [ "code.desktop" ];
    "text/x-c++" = [ "code.desktop" ];
    "text/x-python" = [ "code.desktop" ];
  };
}
