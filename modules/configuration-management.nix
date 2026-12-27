{ ... }:
{
  programs.nh = {
    enable = true;

    # NixOS already owns automatic garbage collection.
    # Do not create a second cleanup service through nh.
    clean.enable = false;
  };
}
