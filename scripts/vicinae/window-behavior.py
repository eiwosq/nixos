#!/usr/bin/env python3
# @vicinae.schemaVersion 1
# @vicinae.title Window behavior for this application
# @vicinae.mode silent
# @vicinae.description Set a persistent tiling or floating rule for the focused application.

"""Open the focused application's persistent Sway window-behavior menu."""

import subprocess


def main() -> int:
    result = subprocess.run(
        ["workstation-window-rules", "menu"],
        check=False,
    )
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
