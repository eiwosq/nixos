# Legacy Thunar/XFConf stack retained for the archived VM prototype only.
{ pkgs, ... }:
{
  programs.thunar.enable = true;
  programs.thunar.plugins = [ pkgs.thunar-archive-plugin ];
  programs.xfconf.enable = true;
  services.gvfs.enable = true;
  services.tumbler.enable = true;
  services.udisks2.enable = true;
}
