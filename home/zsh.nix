{ pkgs, lib, ... }:
{
  home.packages = with pkgs; [ eza bat delta xdg-utils oh-my-posh python3 _7zz wl-clipboard ];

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

      # Start in the user's data directory when a terminal inherits HOME.
      # Keep the inherited directory when launching a terminal from a project or another path.
      if [[ "$PWD" == "$HOME" && -d "/data/$USER" ]]; then
        cd -- "/data/$USER"
      fi

      # Backup helpers and their scanner are versioned with this configuration.
      export BACKUP_SCAN_SCRIPT="${../scripts/backup/scan.py}"
      source ${./zsh/backup.zsh}

      # File-object clipboard integration for Wayland (text/uri-list MIME type).
      export FILE_CLIPBOARD_SCRIPT="${../scripts/clipboard/files.py}"
      source ${./zsh/file-clipboard.zsh}

      # Linux-native provisional helpers. The original WSL functions are pending.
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
        if [[ -d "$target" ]]; then
          thunar "$target" >/dev/null 2>&1 &!
        else
          thunar "''${target:h}" >/dev/null 2>&1 &!
        fi
      }
      cc() {
        if (( $# == 1 )) && [[ -f "$1" ]]; then
          xclip -selection clipboard -i < "$1"
        elif (( $# == 0 )) && [[ ! -t 0 ]]; then
          xclip -selection clipboard -i
        else
          print -u2 'Usage: cc FILE or COMMAND | cc'
          return 2
        fi
      }
    '';
  };

  programs.git = {
    enable = true;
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

  # Git identity and SSH credentials remain user-managed; do not overwrite them.
}
