{ lib, pkgs, config, ... }:
let
  # Keep the keyboard shortcut scoped to Okular by patching its own XMLGUI action.
  okular = pkgs.kdePackages.okular.overrideAttrs (old: {
    patches = (old.patches or []) ++ [ ./okular/shift-i.patch ];
  });

  viewer = pkgs.writeShellApplication {
    name = "document-viewer";
    runtimeInputs = [ pkgs.python3 pkgs.libreoffice okular pkgs.libnotify pkgs.psmisc ];
    text = ''
      exec python3 ${../scripts/documents/viewer.py} "$@"
    '';
  };
  types = [
    "application/pdf"
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    "application/vnd.openxmlformats-officedocument.presentationml.presentation"
  ];
in {
  home.packages = with pkgs; [ obsidian okular libreoffice qalculate-gtk libqalculate viewer ];

  # Okular can continue managing its own preferences after first launch.
  # Seed only the reviewed SumatraPDF equivalents; do not symlink a read-only
  # Nix-store file over an application-owned configuration file.
  home.activation.okularConfig = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    target="${config.xdg.configHome}/okularpartrc"
    if [ ! -e "$target" ]; then
      $DRY_RUN_CMD install -D -m 600 ${./okular/okularpartrc} "$target"
    fi
  '';

  # Obsidian's global preferences live under its XDG config directory.
  # Vault-local appearance/plugins belong inside the actual vault. The supplied
  # backup has no vault contents or full .obsidian directory, so do not seed
  # incomplete settings or register a placeholder vault from Home Manager.
  home.activation.obsidianPreferences = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    target="${config.xdg.configHome}/obsidian/Preferences"
    if [ ! -e "$target" ]; then
      $DRY_RUN_CMD install -D -m 600 ${./obsidian/Preferences} "$target"
    fi
  '';

  xdg.desktopEntries.document-viewer = {
    name = "Document Viewer";
    exec = "document-viewer %F";
    terminal = false;
    mimeType = types;
    categories = [ "Office" "Viewer" ];
  };
  xdg.mimeApps.defaultApplications = builtins.listToAttrs (map (type: {
    name = type;
    value = [ "document-viewer.desktop" ];
  }) types);
}
