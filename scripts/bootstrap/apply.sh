#!/usr/bin/env bash
set -euo pipefail

readonly flake="/etc/nixos"

action="${1:-test}"

case "$action" in
  build)
    exec sudo nixos-rebuild build --flake "${flake}#bootstrap"
    ;;
  test)
    exec sudo nixos-rebuild test --flake "${flake}#bootstrap"
    ;;
  switch)
    exec sudo nixos-rebuild switch --flake "${flake}#bootstrap"
    ;;
  rollback)
    exec sudo nixos-rebuild switch --rollback
    ;;
  *)
    printf 'Usage: bootstrap-apply [build|test|switch|rollback]\n' >&2
    exit 2
    ;;
esac
