{ pkgs, lib, ... }:
let
  gitKey = pkgs.writeShellApplication {
    name = "git-key";
    runtimeInputs = with pkgs; [ git openssh python3 ];
    text = ''
      exec python3 ${../scripts/git/key.py} "$@"
    '';
  };
in
{
  home.packages = with pkgs; [ eza bat delta xdg-utils oh-my-posh openssh _7zz wl-clipboard gitKey ];

  programs.zsh = {
    enable = true;
    enableCompletion = true;
    autosuggestion.enable = true;
    syntaxHighlighting.enable = true;
    history = {
      size = 100000;
      save = 100000;
      share = true;
      ignoreDups = true;
    };
    shellAliases = {
      ll = "eza -la --icons --git";
      gs = "git status";
      ga = "git add";
      gaa = "git add .";
      gc = "git commit";
      gcm = "git commit -m";
      gp = "git push";
      gpl = "git pull";
      gb = "git branch";
      gco = "git checkout";
      gd = "git diff";
      gds = "git diff --staged";
      gl = "git log --oneline --graph --decorate --all";
    };
    initContent = lib.mkOrder 1100 ''
      source ${./zsh/theme.zsh}
      bindkey -e
      bindkey '^[[A' history-beginning-search-backward
      bindkey '^[[B' history-beginning-search-forward
      bindkey '^[OA' history-beginning-search-backward
      bindkey '^[OB' history-beginning-search-forward

      # Start in the native Linux data directory when a terminal inherits HOME.
      # Keep the inherited directory when launching a terminal from a project or another path.
      if [[ "$PWD" == "$HOME" && -d "$HOME/Data" ]]; then
        cd -- "$HOME/Data"
      fi

      # Backup helpers and their scanner are versioned with this configuration.
      export BACKUP_SCAN_SCRIPT="${../scripts/backup/scan.py}"
      source ${./zsh/backup.zsh}

      # File-object clipboard integration for Wayland (text/uri-list MIME type).
      export FILE_CLIPBOARD_SCRIPT="${../scripts/clipboard/files.py}"
      source ${./zsh/file-clipboard.zsh}

      # Wayland-native helpers. Workstation uses Yazi; Bootstrap overrides reveal for Thunar.
      opn() {
        if (( $# != 1 )); then
          print -u2 'Usage: opn FILE_OR_URL'
          return 2
        fi
        xdg-open "$1" >/dev/null 2>&1 &!
      }
      reveal() {
        if (( $# != 1 )); then
          print -u2 'Usage: reveal PATH'
          return 2
        fi
        local target="''${1:a}"
        local directory
        if [[ -d "$target" ]]; then
          directory="$target"
        else
          directory="''${target:h}"
        fi
        kitty --directory "$directory" yazi >/dev/null 2>&1 &!
      }
      cc() {
        if (( $# == 1 )) && [[ -f "$1" ]]; then
          wl-copy < "$1"
        elif (( $# == 0 )) && [[ ! -t 0 ]]; then
          wl-copy
        else
          print -u2 'Usage: cc FILE or COMMAND | cc'
          return 2
        fi
      }
    '';
  };

  # The selected identity and its SSH key are managed as mutable user data.
  services.ssh-agent.enable = true;

  programs.git = {
    enable = true;
    settings = {
      alias.key = "!git-key";
      core.quotePath = false;
      url."ssh://git@ssh.github.com:443/".insteadOf = "git@github.com:";
    };
  };
  programs.delta = {
    enable = true;
    enableGitIntegration = true;
  };

  programs.fzf = {
    enable = true;
    enableZshIntegration = true;
  };
  programs.zoxide = {
    enable = true;
    enableZshIntegration = true;
  };

  xdg.configFile."zsh/themes".source = ./zsh/themes;
  home.file.".poshthemes/omp-wrap.zsh".source = ./zsh/omp-wrap.zsh;
  home.file.".poshthemes/omp-path-wrap.py".source = ./zsh/omp-path-wrap.py;

  # Profiles are stored under XDG_CONFIG_HOME; private SSH key contents stay outside Nix and Git.
}
