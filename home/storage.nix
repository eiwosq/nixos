{ pkgs, ... }:
{
  home.packages = with pkgs; [ veracrypt p7zip qbittorrent xarchiver ];
  services.syncthing = {
    enable = true;
    tray.enable = false;
  };
  xdg.mimeApps.defaultApplications = {
    "application/x-bittorrent" = [ "org.qbittorrent.qBittorrent.desktop" ];
    "x-scheme-handler/magnet" = [ "org.qbittorrent.qBittorrent.desktop" ];
    "application/zip" = [ "xarchiver.desktop" ];
    "application/x-7z-compressed" = [ "xarchiver.desktop" ];
    "application/x-rar" = [ "xarchiver.desktop" ];
    "application/vnd.rar" = [ "xarchiver.desktop" ];
    "application/x-tar" = [ "xarchiver.desktop" ];
  };
}
