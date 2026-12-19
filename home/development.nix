{ pkgs, ... }:
{
  home.packages = with pkgs; [
    gcc gdb clang clang-tools cmake ninja gnumake gtest bear shellcheck
    jdk25 maven gradle jdt-language-server
    python3 uv
    (if pkgs ? nodejs_24 then pkgs.nodejs_24 else pkgs.nodejs)
    docker-compose lazydocker
    posting
    nixfmt nixd
    codex
  ];

  home.sessionVariables.JAVA_HOME = pkgs.jdk25.home or "${pkgs.jdk25}";

  # TypeScript and other project dependencies belong in project manifests.
  # Nix-native C/C++ libraries should be supplied by the project's devShell.
}
