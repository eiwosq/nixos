{ pkgs, ... }:
let
  pythonEnv = pkgs.python3.withPackages (pythonPackages: [
    pythonPackages.tomlkit
  ]);

  workstation = pkgs.writeShellApplication {
    name = "workstation";
    runtimeInputs = [
      pkgs.git
      pkgs.nix
      pkgs.nh
      pkgs.chezmoi
    ];
    text = ''
      export PYTHONPATH="${../scripts}''${PYTHONPATH:+:$PYTHONPATH}"
      exec ${pythonEnv}/bin/python -m workstation "$@"
    '';
  };
in
{
  home.packages = [
    pkgs.chezmoi
    pythonEnv
    workstation
  ];
}
