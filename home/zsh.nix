{ pkgs, lib, ... }:
{
  home.packages = with pkgs; [ eza bat delta xdg-utils ];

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
      gcm = "git commit -m";
      gd = "git diff";
      gds = "git diff --staged";
      gl = "git log";
    };
    initContent = lib.mkOrder 1100 ''
      bindkey -e
      bindkey '^[[A' history-beginning-search-backward
      bindkey '^[[B' history-beginning-search-forward
      bindkey '^[OA' history-beginning-search-backward
      bindkey '^[OB' history-beginning-search-forward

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

  # Temporary two-line prompt until the original WSL theme is provided.
  programs.oh-my-posh = {
    enable = true;
    enableZshIntegration = true;
    settings = {
      version = 3;
      final_space = true;
      blocks = [
        {
          type = "prompt";
          alignment = "left";
          segments = [{
            type = "path";
            style = "plain";
            foreground = "#61AFEF";
            template = "╭─ {{ .Path }}";
            properties.style = "full";
          }];
        }
        {
          type = "prompt";
          alignment = "left";
          newline = true;
          segments = [{
            type = "text";
            style = "plain";
            foreground = "#98C379";
            template = "╰─❯";
          }];
        }
      ];
    };
  };

  # Do not overwrite the user's identity or SSH credentials.
  # cf/pf, backup helpers and git key require the original definitions.
}
