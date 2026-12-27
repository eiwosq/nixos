{ pkgs, ... }:
let
  theme = import ./theme.nix;
  vscodeExtensions = pkgs.nix-vscode-extensions.forVSCodeVersion pkgs.vscode.version;
  marketplace = vscodeExtensions.vscode-marketplace-release;

  # ReprEng.csv 1.5.2 includes an older PapaParse. Replace it with 5.7.2,
  # which contains the upstream fix for CVE-2026-127056.
  papaparseArchive = pkgs.fetchurl {
    url = "https://registry.npmjs.org/papaparse/-/papaparse-5.7.2.tgz";
    hash = "sha256-BvqbAO7n2fYG3PHiwbOz3vMhaI9ZAZEyO3+5bnFwJB8=";
  };

  csvExtension = pkgs.vscode-utils.buildVscodeMarketplaceExtension {
    mktplcRef = {
      publisher = "repreng";
      name = "csv";
      version = "1.5.2";
      hash = "sha256-jj3AFhUs5G7Fe8XAqTFE5EKzlqS8/0BoHvh/OwbcihA=";
    };
    vsix = pkgs.fetchurl {
      url = "https://open-vsx.org/api/repreng/csv/1.5.2/file/repreng.csv-1.5.2.vsix";
      hash = "sha256-jj3AFhUs5G7Fe8XAqTFE5EKzlqS8/0BoHvh/OwbcihA=";
    };
    nativeBuildInputs = [ pkgs.gnutar ];
    postInstall = ''
      extensionDir="$out/share/vscode/extensions/repreng.csv"
      papaparseDir="$extensionDir/node_modules/papaparse"
      rm -rf "$papaparseDir"
      mkdir -p "$papaparseDir"
      tar -xzf ${papaparseArchive} -C "$papaparseDir" --strip-components=1
      grep -q '"version"[[:space:]]*:[[:space:]]*"5.7.2"' "$papaparseDir/package.json"
    '';
  };
in
{
  home.sessionVariables = {
    EDITOR = "code --wait";
    VISUAL = "code --wait";
  };

  programs.vscode = {
    enable = true;
    profiles.default = {
      extensions =
        (with pkgs.vscode-extensions; [
          alefragnani.project-manager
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
          vscjava.vscode-gradle
          vscjava.vscode-java-debug
          vscjava.vscode-java-dependency
          vscjava.vscode-java-test
          vscjava.vscode-maven
          yzane.markdown-pdf
        ])
        ++ (with marketplace; [
          chadalen.vscode-jetbrains-icon-theme
          editorconfig.editorconfig
          bierner.markdown-checkbox
          mtxr.sqltools
          mtxr.sqltools-driver-pg
          ms-vscode.makefile-tools
          openai.codex-audio
          openai.chatgpt
          streetsidesoftware.code-spell-checker-russian
          tomoki1207.pdf
          vscjava.vscode-java-pack
        ])
        ++ [ csvExtension ];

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
        # Preserve the semantic panel role outside Base16 without duplicating
        # its color values in VS Code's generated theme.
        "workbench.colorCustomizations" = {
          "[Stylix]" = {
            "sideBar.background" = theme.panel;
            "activityBar.background" = theme.panel;
            "activityBar.foreground" = theme.foreground;
            "statusBar.background" = theme.panel;
            "statusBar.foreground" = theme.foreground;
            "titleBar.activeBackground" = theme.panel;
            "titleBar.activeForeground" = theme.foreground;
            "titleBar.inactiveBackground" = theme.panel;
            "titleBar.inactiveForeground" = theme.muted;
          };
        };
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
