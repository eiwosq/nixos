{ pkgs, ... }:
let
  viewer = pkgs.writeShellApplication {
    name = "document-viewer";
    runtimeInputs = [ pkgs.python3 pkgs.libreoffice pkgs.kdePackages.okular pkgs.libnotify ];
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
  home.packages = with pkgs; [ obsidian kdePackages.okular libreoffice qalculate-gtk libqalculate viewer ];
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
