{ pkgs, config, lib, ... }:
let
  theme = import ./theme.nix;
  key = on: run: desc: { inherit on run desc; };
in
{
  programs.yazi = {
    enable = true;
    enableZshIntegration = true;
    shellWrapperName = "y";

    # The pinned Nixpkgs wrapper normally adds Chafa. Keep only the
    # selected preview dependencies and use RAR-capable 7-Zip. Wrap the
    # executable so Kitty can temporarily yield Yazi's native Ctrl mappings.
    package =
      let
        base = pkgs.yazi.override {
          _7zz = pkgs._7zz-rar;
          optionalDeps = with pkgs; [
            jq
            poppler-utils
            _7zz-rar
            ffmpeg-headless
            fd
            ripgrep
            fzf
            zoxide
            imagemagick
            resvg
            exiftool
            ouch
            wl-clipboard
            nsxiv
            mpv
          ];
        };
      in
      pkgs.symlinkJoin {
        name = "yazi-workstation";
        paths = [ base ];
        postBuild = ''
          rm -f "$out/bin/yazi"
          cat > "$out/bin/yazi" <<'EOF'
#!/bin/sh
if [ -n "$KITTY_WINDOW_ID" ]; then
  printf '\033]1337;SetUserVar=in_yazi=MQ==\007'
  trap 'printf "\033]1337;SetUserVar=in_yazi\007"' EXIT
fi
set +e
@YAZI_REAL@ "$@"
status=$?
exit "$status"
EOF
          substituteInPlace "$out/bin/yazi" --replace-fail \
            "@YAZI_REAL@" "${base}/bin/yazi"
          chmod 755 "$out/bin/yazi"
        '';
      };

    settings = {
      mgr = {
        # Keep Yazi's native three-column parent/current/preview interface.
        ratio = [ 1 4 3 ];
        show_hidden = true;
        show_symlink = true;
        sort_by = "natural";
        sort_sensitive = false;
        sort_reverse = false;
        sort_dir_first = true;
        sort_translit = false;
        linemode = "size";
      };

      opener = {
        edit = [{
          run = ''code -- "$@"'';
          desc = "VS Code";
          orphan = true;
        }];
        document = [{
          run = ''document-viewer "$@"'';
          desc = "Open document";
          orphan = true;
        }];
        office = [{
          run = ''libreoffice --view "$@"'';
          desc = "LibreOffice";
          orphan = true;
        }];
        image = [{
          run = ''nsxiv "$@"'';
          desc = "View image";
          orphan = true;
        }];
        play = [{
          run = ''mpv -- "$@"'';
          desc = "Play media";
          orphan = true;
        }];
        browser = [{
          run = ''google-chrome-stable "$@"'';
          desc = "Google Chrome";
          orphan = true;
        }];
      };

      open.prepend_rules = [
        { mime = "text/html"; use = "browser"; }
        { mime = "application/pdf"; use = "document"; }
        {
          mime = "application/vnd.openxmlformats-officedocument.{wordprocessingml.document,spreadsheetml.sheet,presentationml.presentation}";
          use = [ "document" "office" ];
        }
        { mime = "text/*"; use = "edit"; }
        { mime = "application/{json,ndjson,javascript,xml}"; use = "edit"; }
        { mime = "image/*"; use = "image"; }
        { mime = "{audio,video}/*"; use = "play"; }
      ];

      plugin = {
        prepend_fetchers = [
          { url = "*"; run = "git"; group = "git"; }
          { url = "*/"; run = "git"; group = "git"; }
        ];
        prepend_previewers = [
          {
            mime = "application/{*zip,tar,bzip2,7z*,rar,xz,zstd,java-archive}";
            run = "ouch";
          }
          { mime = "audio/*"; run = "exifaudio"; }
        ];
      };
    };

    # Plugins are installed declaratively. Four come from the locked
    # Nixpkgs revision; the two without Nixpkgs packages are vendored at
    # immutable upstream commits under ./yazi-plugins.
    plugins = {
      yamb = {
        package = pkgs.yaziPlugins.yamb;
        setup = true;
        settings = {
          bookmarks = [ ];
          jump_notify = true;
          cli = "fzf";
          path = "${config.xdg.configHome}/yazi/bookmark";
        };
      };
      what-size = {
        package = ./yazi-plugins/what-size;
        setup = true;
        settings = {
          priority = 400;
          LEFT = "";
          RIGHT = " ";
        };
      };
      ouch = pkgs.yaziPlugins.ouch;
      exifaudio = ./yazi-plugins/exifaudio;
      git = {
        package = pkgs.yaziPlugins.git;
        setup = true;
        settings.order = 1500;
      };
      toggle-pane = pkgs.yaziPlugins.toggle-pane;
    };

    # Keep Yazi's native file-operation/navigation keymap. These are only
    # plugin controls and the explicitly approved path-copy shortcut.
    keymap.mgr.prepend_keymap = [
      (key [ "u" "a" ] "plugin yamb -- save" "Save bookmark")
      (key [ "u" "g" ] "plugin yamb -- jump_by_key" "Jump to bookmark by key")
      (key [ "u" "G" ] "plugin yamb -- jump_by_fzf" "Find bookmark")
      (key [ "u" "d" ] "plugin yamb -- delete_by_key" "Delete bookmark by key")
      (key [ "u" "D" ] "plugin yamb -- delete_by_fzf" "Delete bookmark")
      (key [ "u" "A" ] "plugin yamb -- delete_all" "Delete all bookmarks")
      (key [ "u" "r" ] "plugin yamb -- rename_by_key" "Rename bookmark by key")
      (key [ "u" "R" ] "plugin yamb -- rename_by_fzf" "Rename bookmark")
      (key [ "m" "z" ] "plugin what-size" "Calculate selected/current directory size")
      (key "T" "plugin toggle-pane min-preview" "Show or hide preview pane")
      (key "C" "plugin ouch" "Compress selected files")
      (key "<C-S-c>" "copy path" "Copy selected paths to clipboard")
    ];

    theme = {
      mgr = {
        cwd.fg = theme.blue;
        border_style.fg = lib.mkForce theme.muted;
        marker_copied = { fg = theme.green; bg = theme.background; };
        marker_cut = { fg = theme.red; bg = theme.background; };
        marker_selected = { fg = theme.yellow; bg = theme.panel; };
      };
      indicator.current = {
        fg = theme.background;
        bg = lib.mkForce theme.blue;
        bold = true;
      };
      tabs = {
        active = { fg = theme.background; bg = theme.blue; bold = true; };
        inactive = { fg = theme.foreground; bg = theme.panel; };
      };
      git = {
        unknown = { fg = theme.muted; };
        ignored = { fg = theme.muted; };
        untracked = { fg = theme.cyan; };
        unstaged = { fg = theme.yellow; };
        staged = { fg = theme.green; };
        added = { fg = theme.green; };
        deleted = { fg = theme.red; };
        updated = { fg = theme.blue; };
        clean = { fg = theme.muted; };
      };
    };
  };

  # Opening a directory from a graphical application starts a separate
  # Kitty window running Yazi. The shell wrapper "y" still returns to the
  # last visited directory in the current Zsh session.
  xdg.desktopEntries.kitty-yazi = {
    name = "Yazi (Kitty)";
    genericName = "File Manager";
    comment = "Browse files in Yazi using Kitty";
    exec = "kitty --directory=%f yazi";
    terminal = false;
    categories = [ "System" "FileTools" ];
    mimeType = [ "inode/directory" ];
  };

  xdg.mimeApps = {
    enable = true;
    defaultApplications."inode/directory" = [ "kitty-yazi.desktop" ];
  };
}
