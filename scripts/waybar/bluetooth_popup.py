#!/usr/bin/env python3
"""Compatibility entry point for the manager-owned Bluetooth content view."""

from __future__ import annotations

from popup_client import main


if __name__ == "__main__":
    raise SystemExit(main(["bluetooth"]))
