"""Command-line interface for the workstation configuration manager."""

from __future__ import annotations

import argparse
import shutil
import sys

from . import __version__
from .config import discover_repo, load_config
from .git import status as git_status, update as git_update
from .process import CommandError
from .safety import operation_lock, validate_target
from . import settings, system


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="workstation",
        description="Safely manage the NixOS workstation and selected application settings.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--repo", help="Path inside the NixOS workstation Git repository.")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("status", help="Show Git, application-settings and NixOS generation status.")
    commands.add_parser("doctor", help="Check required tools, repository layout and Flake target.")
    commands.add_parser("update", help="Fetch and fast-forward the Git repository; never apply NixOS.")

    commands.add_parser("snapshot", help="Copy changes from already-managed settings into chezmoi source.")
    capture_parser = commands.add_parser("capture", help="Explicitly add one reviewed application settings file.")
    capture_parser.add_argument("path", help="Absolute path or path relative to the home directory.")
    commands.add_parser("restore", help="Review and apply repository versions of managed settings.")

    commands.add_parser("preview", help="Preview NixOS activation with nh.")
    commands.add_parser("test", help="Temporarily activate the NixOS configuration with nh.")
    commands.add_parser("apply", help="Preview and confirm permanent NixOS activation.")
    commands.add_parser("rollback", help="Roll back to the previous NixOS generation.")
    return parser


def _doctor(config) -> int:
    failed = False
    print(f"Repository: {config.repo}")
    print(f"Manifest: {config.repo / 'workstation.toml'}")
    print(f"Chezmoi source: {config.source_dir}")
    print(f"Managed settings: {len(config.managed_files)}")

    for program in ("git", "nix", "nh", "chezmoi"):
        if shutil.which(program):
            print(f"[OK] {program}")
        else:
            print(f"[MISSING] {program}")
            failed = True

    if not config.source_dir.is_dir():
        print(f"[MISSING] chezmoi source directory: {config.source_dir}")
        failed = True
    else:
        print("[OK] chezmoi source directory")

    for relative in config.managed_files:
        try:
            checked, _ = validate_target(config, relative, must_exist=False)
            if checked != relative:
                raise CommandError(f"Non-canonical manifest path: {relative}")
            print(f"[OK] managed path: {relative}")
        except CommandError as error:
            print(f"[ERROR] managed path {relative}: {error}")
            failed = True

    if shutil.which("nix"):
        try:
            outputs = system.available_outputs(config)
            if config.hostname in outputs:
                print("[OK] nixosConfigurations.workstation exists")
            else:
                print("[BLOCKED] nixosConfigurations.workstation does not exist")
                if "audit" in outputs:
                    print("         audit is evaluation-only and cannot be activated.")
                failed = True
        except CommandError as error:
            print(f"[ERROR] Flake output check: {error}")
            failed = True
    else:
        print("[SKIPPED] Flake output check; nix is unavailable.")

    if failed:
        print("Doctor found issues.")
        return 1
    print("All checks passed.")
    return 0


def dispatch(args: argparse.Namespace, config) -> int:
    command = args.command
    if command == "status":
        print("Git:")
        print(git_status(config.repo))
        print("\nApplication settings:")
        if shutil.which("chezmoi"):
            print(settings.status(config))
        else:
            print("chezmoi: unavailable")
        print("\nNixOS generation:")
        print(system.generation_info())
        return 0

    if command == "doctor":
        return _doctor(config)

    if command == "update":
        git_update(config.repo)
        print("Repository updated by fast-forward.")
        return 0

    if command == "snapshot":
        settings.snapshot(config)
        print("Snapshot complete. Review Git status and diff; no commit or push was created.")
        return 0

    if command == "capture":
        settings.capture(config, args.path)
        return 0

    if command == "restore":
        settings.restore(config)
        return 0

    if command == "preview":
        system.preview(config)
        return 0

    if command == "test":
        system.test(config)
        return 0

    if command == "apply":
        system.apply(config)
        return 0

    if command == "rollback":
        system.rollback(config)
        return 0

    raise CommandError(f"Unknown command: {command}")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        repo = discover_repo(args.repo)
        config = load_config(repo)
        with operation_lock(repo):
            return dispatch(args, config)
    except CommandError as error:
        print(f"workstation: {error}", file=sys.stderr)
        return error.returncode
    except KeyboardInterrupt:
        print("workstation: interrupted", file=sys.stderr)
        return 130
    except (OSError, ValueError, KeyError) as error:
        print(f"workstation: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
