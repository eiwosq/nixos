{ pkgs, ... }:

{
  home.packages = with pkgs; [
    veracrypt
    qbittorrent
  ];

  # Keep the peer identity and complete folder definitions in local Syncthing
  # state. Home Manager POSTs every declared folder as a whole object, so a
  # partial Nix definition could overwrite its GUI-managed device associations.
  # overrideFolders = false preserves GUI-only folders across activations.
  services.syncthing = {
    enable = true;
    guiAddress = "127.0.0.1:8384";
    overrideDevices = false;
    overrideFolders = false;
    tray.enable = false;

    # Defaults for folders added later through the local GUI.
    settings.defaults.folder = {
      fsWatcherEnabled = true;
      fsWatcherDelayS = 10;
      rescanIntervalS = 3600;
    };
  };

  # Open torrent and magnet links with qBittorrent. Download locations and
  # categories remain application-owned settings and are selected locally.
  xdg.mimeApps.defaultApplications = {
    "application/x-bittorrent" = [ "org.qbittorrent.qBittorrent.desktop" ];
    "x-scheme-handler/magnet" = [ "org.qbittorrent.qBittorrent.desktop" ];
  };
}
