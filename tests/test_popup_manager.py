"""Tests for pure Waybar popup manager request identity rules."""

from __future__ import annotations

import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "waybar"))

from popup_manager_core import classify_open_request, request_signature  # noqa: E402
from popup_manager import _context_from_request  # noqa: E402


def request(
    *,
    view: str = "diagnostic",
    output_x: int = -1920,
    module_x: int = -1840,
) -> dict:
    return {
        "version": 1,
        "action": "open",
        "view": view,
        "anchor": {
            "output_name": "DP-1",
            "output": {"x": output_x, "y": 0, "width": 1920, "height": 1080},
            "module_name": "custom/bluetooth",
            "module": {"x": module_x, "y": 1048, "width": 64, "height": 25},
        },
    }


class PopupManagerRequestIdentityTests(unittest.TestCase):
    def test_first_request_opens(self):
        status, signature = classify_open_request(None, request())

        self.assertEqual(status, "opened")
        self.assertEqual(signature, request_signature(request()))

    def test_same_view_and_exact_anchor_are_idempotent(self):
        current = request_signature(request())
        status, signature = classify_open_request(current, request())

        self.assertEqual(status, "already-open")
        self.assertEqual(signature, current)

    def test_changed_module_geometry_replaces_current_view(self):
        current = request_signature(request())
        status, signature = classify_open_request(
            current,
            request(module_x=-1800),
        )

        self.assertEqual(status, "replaced")
        self.assertNotEqual(signature, current)

    def test_changed_output_origin_replaces_current_view(self):
        current = request_signature(request())
        status, signature = classify_open_request(
            current,
            request(output_x=0, module_x=80),
        )

        self.assertEqual(status, "replaced")
        self.assertNotEqual(signature, current)

    def test_changed_view_replaces_current_view(self):
        current = request_signature(request())
        status, signature = classify_open_request(
            current,
            request(view="bluetooth"),
        )

        self.assertEqual(status, "replaced")
        self.assertNotEqual(signature, current)

    def test_request_anchor_preserves_negative_monitor_origin(self):
        context = _context_from_request(request())

        self.assertEqual(context.output.x, -1920)
        self.assertEqual(context.module.x, -1840)
        self.assertEqual(context.output_name, "DP-1")
        self.assertEqual(context.module_name, "custom/bluetooth")


if __name__ == "__main__":
    unittest.main()
