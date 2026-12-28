"""Small persistence bridge used by the pinned Waybar GTK3 SNI drag source."""

from __future__ import annotations

import argparse
import subprocess
import sys

import tray_state


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    move = commands.add_parser("move-before")
    move.add_argument("source")
    move.add_argument("target")
    args = parser.parse_args()

    if args.command == "move-before":
        if not args.source or not args.target or args.source == args.target:
            return 2
        tray_state.move_in_order(args.source, args.target)
        try:
            result = subprocess.run(
                ["systemctl", "--user", "restart", "workstation-waybar.service"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                check=False,
                timeout=10,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            print(f"workstation-tray-state: {error}", file=sys.stderr)
            return 1
        if result.returncode:
            print(
                f"workstation-tray-state: {result.stderr.strip() or 'Waybar restart failed'}",
                file=sys.stderr,
            )
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
