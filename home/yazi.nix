{ pkgs, ... }:
let
  theme = import ./theme.nix;
  key = on: run: desc: { inherit on run desc; };
in
{
  # Dependencies for local previews and filename/content search.
  home.packages = with pkgs; [ fd ripgrep poppler ffmpeg imagemagick p7zip jq ];

  programs.yazi = {
    enable = true;
    enableZshIntegration = true;
    shellWrapperName = "y";
    settings = {
      opener.edit = [{
        run = "code \"$@\"";
        orphan = true;
        desc = "VS Code";
      }];
      opener.play = [{
        run = "mpv -- \"$@\"";
        orphan = true;
        desc = "mpv";
      }];
      opener.archive = [{
        run = "xarchiver \"$1\"";
        orphan = true;
        desc = "Open archive";
      }];
      opener.document = [{
        run = "document-viewer \"$@\"";
        orphan = true;
        desc = "View document";
      }];
      open.prepend_rules = map (extension: {
        url = "*." + extension;
        use = "document";
      }) [ "pdf" "docx" "xlsx" "pptx" "PDF" "DOCX" "XLSX" "PPTX" ] ++ map (extension: {
        url = "*." + extension;
        use = "archive";
      }) [ "zip" "7z" "rar" "tar" "tar.gz" "tar.xz" "tgz" ];
      mgr = {
        show_hidden = true;
        linemode = "size";
        show_symlink = true;
        ratio = [ 1 3 4 ];
      };
      preview = {
        max_width = 1200;
        max_height = 1200;
      };
    };

    keymap.mgr.prepend_keymap = [
      (key "<Up>" "arrow -1" "Previous item")
      (key "<Down>" "arrow 1" "Next item")
      (key "<Left>" "leave" "Parent directory")
      (key "<Right>" "enter" "Enter directory")
      (key "<Enter>" "open" "Open")
      (key "<C-c>" "yank" "Copy files within Yazi")
      (key "<C-x>" "yank --cut" "Cut files within Yazi")
      (key "<C-v>" "paste" "Paste files within Yazi")
      (key "<C-a>" "toggle_all --state=on" "Select all")
      (key "<C-f>" "search --via=fd" "Find files")
      (key "<C-n>" "tab_create --current" "New tab")
      (key "<C-w>" "close" "Close current tab")
      (key "<F2>" "rename" "Rename")
      (key "<Delete>" "remove" "Move to trash")
      (key "<S-Delete>" "remove --permanently" "Delete permanently (confirm)")
      (key "<A-c>" "copy path" "Copy selected or hovered path")
    ];

    # Shared palette for core elements; retain packaged icons and filetype defaults.
    theme = {
      mgr = {
        cwd.fg = theme.blue;
        border_style.fg = theme.muted;
        marker_copied = { fg = theme.green; bg = theme.green; };
        marker_cut = { fg = theme.red; bg = theme.red; };
        marker_selected = { fg = theme.yellow; bg = theme.yellow; };
      };
      indicator.current = {
        fg = theme.background;
        bg = theme.blue;
        bold = true;
      };
      tabs = {
        active = { fg = theme.background; bg = theme.blue; bold = true; };
        inactive = { fg = theme.foreground; bg = theme.panel; };
      };
    };
  };

  # Use the graphical file manager for directory MIME opens, including browser
  # downloads. Super+E separately launches the primary terminal manager.
  xdg.mimeApps = {
    enable = true;
    defaultApplications."inode/directory" = [ "thunar.desktop" ];
  };
}
