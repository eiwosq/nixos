"""Tests for the versioned shared Waybar popup IPC protocol."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "waybar"))

from popup_protocol import (  # noqa: E402
    MAX_MESSAGE_BYTES,
    PopupProtocolError,
    decode_request,
    decode_response,
    encode_request,
    encode_response,
)


VALID_ENV = {
    "WAYBAR_OUTPUT_NAME": "DP-1",
    "WAYBAR_MODULE_NAME": "custom/bluetooth",
    "WAYBAR_OUTPUT_X": "-1920",
    "WAYBAR_OUTPUT_Y": "0",
    "WAYBAR_OUTPUT_WIDTH": "1920",
    "WAYBAR_OUTPUT_HEIGHT": "1080",
    "WAYBAR_MODULE_X": "-1840",
    "WAYBAR_MODULE_Y": "1048",
    "WAYBAR_MODULE_WIDTH": "64",
    "WAYBAR_MODULE_HEIGHT": "25",
}


class PopupRequestProtocolTests(unittest.TestCase):
    def test_round_trip_keeps_exact_output_and_module_geometry(self):
        message = encode_request("bluetooth", VALID_ENV)
        request = decode_request(message)

        self.assertEqual(request["version"], 1)
        self.assertEqual(request["action"], "open")
        self.assertEqual(request["view"], "bluetooth")
        self.assertEqual(request["anchor"]["output_name"], "DP-1")
        self.assertEqual(request["anchor"]["module_name"], "custom/bluetooth")
        self.assertEqual(
            request["anchor"]["output"],
            {"x": -1920, "y": 0, "width": 1920, "height": 1080},
        )
        self.assertEqual(
            request["anchor"]["module"],
            {"x": -1840, "y": 1048, "width": 64, "height": 25},
        )

    def test_rejects_missing_waybar_geometry(self):
        with self.assertRaisesRegex(PopupProtocolError, "WAYBAR_OUTPUT_NAME"):
            encode_request("bluetooth", {})

    def test_rejects_invalid_view_identifiers(self):
        for view in ("Bluetooth", "../bluetooth", "audio popup", "a" * 33, ""):
            with self.subTest(view=view):
                with self.assertRaises(PopupProtocolError):
                    encode_request(view, VALID_ENV)

    def test_rejects_malformed_or_unterminated_messages(self):
        for message in (b"{not json}\n", b"{} ", b"{}\n{}\n", b"{}"):
            with self.subTest(message=message):
                with self.assertRaises(PopupProtocolError):
                    decode_request(message)

    def test_rejects_oversized_messages(self):
        with self.assertRaisesRegex(PopupProtocolError, "maximum message size"):
            decode_request(b"x" * (MAX_MESSAGE_BYTES + 1))

    def test_rejects_unknown_version_action_and_extra_fields(self):
        valid = decode_request(encode_request("bluetooth", VALID_ENV))
        cases = []
        wrong_version = dict(valid, version=2)
        cases.append(wrong_version)
        wrong_action = dict(valid, action="exec")
        cases.append(wrong_action)
        arbitrary_command = dict(valid, command="touch /tmp/pwned")
        cases.append(arbitrary_command)
        for payload in cases:
            with self.subTest(payload=payload):
                import json

                message = json.dumps(payload).encode("utf-8") + b"\n"
                with self.assertRaises(PopupProtocolError):
                    decode_request(message)

    def test_rejects_boolean_and_fractional_coordinates(self):
        valid = decode_request(encode_request("bluetooth", VALID_ENV))
        for invalid in (True, 10.5):
            payload = {
                **valid,
                "anchor": {
                    **valid["anchor"],
                    "module": {**valid["anchor"]["module"], "x": invalid},
                },
            }
            import json

            with self.subTest(invalid=invalid):
                with self.assertRaisesRegex(PopupProtocolError, "integer"):
                    decode_request(json.dumps(payload).encode("utf-8") + b"\n")

    def test_rejects_non_positive_rectangles_and_non_intersecting_module(self):
        valid = decode_request(encode_request("bluetooth", VALID_ENV))
        cases = [
            {
                **valid,
                "anchor": {
                    **valid["anchor"],
                    "module": {**valid["anchor"]["module"], "width": 0},
                },
            },
            {
                **valid,
                "anchor": {
                    **valid["anchor"],
                    "module": {**valid["anchor"]["module"], "x": 0},
                },
            },
        ]
        import json

        for payload in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(PopupProtocolError):
                    decode_request(json.dumps(payload).encode("utf-8") + b"\n")


class PopupResponseProtocolTests(unittest.TestCase):
    def test_round_trip_success_responses(self):
        for result in ("opened", "already-open", "replaced"):
            with self.subTest(result=result):
                self.assertEqual(
                    decode_response(encode_response(ok=True, result=result)),
                    {"version": 1, "ok": True, "result": result},
                )

    def test_round_trip_error_response(self):
        message = encode_response(ok=False, error="No monitor matches DP-1")
        self.assertEqual(
            decode_response(message),
            {"version": 1, "ok": False, "error": "No monitor matches DP-1"},
        )

    def test_rejects_invalid_response_shapes(self):
        invalid = (
            b'{"version":1,"ok":true,"result":"unknown"}\n',
            b'{"version":1,"ok":true,"result":[]}\n',
            b'{"version":1,"ok":false,"error":""}\n',
            b'{"version":1,"ok":true,"result":"opened","command":"bad"}\n',
            b'{"version":1,"ok":1,"result":"opened"}\n',
        )
        for message in invalid:
            with self.subTest(message=message):
                with self.assertRaises(PopupProtocolError):
                    decode_response(message)

    def test_encoder_rejects_ambiguous_or_unsafe_response_values(self):
        with self.assertRaises(PopupProtocolError):
            encode_response(ok=True, result="opened", error="unexpected")
        with self.assertRaises(PopupProtocolError):
            encode_response(ok=False, error="\ninvalid")


if __name__ == "__main__":
    unittest.main()
