{ pkgs, ... }:

{
  home.packages = with pkgs; [
    veracrypt
    qbittorrent
  ];

  # Syncthing's mutable device IDs and folder definitions are configured
  # locally through its loopback-only GUI. Preserve those choices across
  # Home Manager activations until the final filesystem layout is known.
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
