#!/usr/bin/env python3
"""Open a registered popup through the per-session Popup Manager socket."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from popup_protocol import PopupProtocolError, encode_request
from popup_transport import (
    PopupTransportError,
    request_manager,
)

# This allowlist mirrors the manager's explicit view registry.
SUPPORTED_VIEWS = ("diagnostic", "bluetooth", "audio-output", "microphone", "brightness", "power-profile", "timer", "calendar", "recording", "music", "network", "tray")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("view", choices=SUPPORTED_VIEWS, help="registered popup view to open")
    args = parser.parse_args(argv)

    try:
        message = encode_request(args.view)
        response = request_manager(message)
    except (PopupProtocolError, PopupTransportError, OSError) as error:
        print(f"workstation-popup: {error}", file=sys.stderr)
        return 1

    if not response.get("ok"):
        diagnostic = response.get("error") or "Popup Manager rejected the request"
        print(f"workstation-popup: {diagnostic}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
