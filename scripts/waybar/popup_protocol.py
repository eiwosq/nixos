#!/usr/bin/env python3
"""Validated, versioned JSON protocol for the shared Waybar popup manager."""

from __future__ import annotations

import json
import re
from typing import Any, Mapping

PROTOCOL_VERSION = 1
MAX_MESSAGE_BYTES = 16 * 1024
MAX_OUTPUT_NAME_LENGTH = 128
MAX_MODULE_NAME_LENGTH = 128
MAX_VIEW_ID_LENGTH = 32
MAX_DIAGNOSTIC_LENGTH = 512

_VIEW_ID = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")
_OUTPUT_NAME = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
_MODULE_NAME = re.compile(r"^[A-Za-z0-9_./:-]{1,128}$")
_ALLOWED_REQUEST_KEYS = {"version", "action", "view", "anchor"}
_ALLOWED_ANCHOR_KEYS = {"output_name", "output", "module_name", "module"}
_RECT_KEYS = {"x", "y", "width", "height"}
_SUCCESS_RESULTS = {"opened", "already-open", "replaced"}


class PopupProtocolError(ValueError):
    """Raised when a popup IPC message is malformed or violates the schema."""


def _require_exact_keys(value: Mapping[str, Any], expected: set[str], name: str) -> None:
    actual = set(value)
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        details = []
        if missing:
            details.append(f"missing keys: {', '.join(missing)}")
        if extra:
            details.append(f"unexpected keys: {', '.join(extra)}")
        raise PopupProtocolError(f"{name} has invalid fields ({'; '.join(details)})")


def _validate_rect(value: Any, name: str) -> dict[str, int]:
    if not isinstance(value, dict):
        raise PopupProtocolError(f"{name} must be an object")
    _require_exact_keys(value, _RECT_KEYS, name)

    rect: dict[str, int] = {}
    for key in ("x", "y", "width", "height"):
        number = value[key]
        # bool is a subclass of int, so isinstance(number, int) is not strict enough.
        if type(number) is not int:
            raise PopupProtocolError(f"{name}.{key} must be an integer")
        rect[key] = number

    if not -1_000_000 <= rect["x"] <= 1_000_000:
        raise PopupProtocolError(f"{name}.x is outside the supported coordinate range")
    if not -1_000_000 <= rect["y"] <= 1_000_000:
        raise PopupProtocolError(f"{name}.y is outside the supported coordinate range")
    if not 1 <= rect["width"] <= 100_000:
        raise PopupProtocolError(f"{name}.width must be between 1 and 100000")
    if not 1 <= rect["height"] <= 100_000:
        raise PopupProtocolError(f"{name}.height must be between 1 and 100000")
    return rect


def _intersects(left: Mapping[str, int], right: Mapping[str, int]) -> bool:
    return (
        left["x"] < right["x"] + right["width"]
        and left["x"] + left["width"] > right["x"]
        and left["y"] < right["y"] + right["height"]
        and left["y"] + left["height"] > right["y"]
    )


def validate_request(payload: Any) -> dict[str, Any]:
    """Validate and return a normalized version-1 open request."""

    if not isinstance(payload, dict):
        raise PopupProtocolError("request must be a JSON object")
    _require_exact_keys(payload, _ALLOWED_REQUEST_KEYS, "request")

    version = payload["version"]
    if type(version) is not int or version != PROTOCOL_VERSION:
        raise PopupProtocolError(f"unsupported popup protocol version: {version!r}")
    if payload["action"] != "open":
        raise PopupProtocolError("unsupported popup action")

    view = payload["view"]
    if not isinstance(view, str) or len(view) > MAX_VIEW_ID_LENGTH or not _VIEW_ID.fullmatch(view):
        raise PopupProtocolError("view must be a registered-style lowercase identifier")

    anchor = payload["anchor"]
    if not isinstance(anchor, dict):
        raise PopupProtocolError("anchor must be an object")
    _require_exact_keys(anchor, _ALLOWED_ANCHOR_KEYS, "anchor")

    output_name = anchor["output_name"]
    if (
        not isinstance(output_name, str)
        or len(output_name) > MAX_OUTPUT_NAME_LENGTH
        or not _OUTPUT_NAME.fullmatch(output_name)
    ):
        raise PopupProtocolError("anchor.output_name is invalid")

    module_name = anchor["module_name"]
    if (
        not isinstance(module_name, str)
        or len(module_name) > MAX_MODULE_NAME_LENGTH
        or not _MODULE_NAME.fullmatch(module_name)
    ):
        raise PopupProtocolError("anchor.module_name is invalid")

    output = _validate_rect(anchor["output"], "anchor.output")
    module = _validate_rect(anchor["module"], "anchor.module")
    if not _intersects(module, output):
        raise PopupProtocolError("invoking module does not intersect its reported output")

    return {
        "version": PROTOCOL_VERSION,
        "action": "open",
        "view": view,
        "anchor": {
            "output_name": output_name,
            "output": output,
            "module_name": module_name,
            "module": module,
        },
    }


def encode_request(view: str, env: Mapping[str, str] | None = None) -> bytes:
    """Build a request from Waybar's event-command geometry environment."""

    from popup_geometry import context_from_env

    try:
        context = context_from_env(env)
    except (TypeError, ValueError) as error:
        raise PopupProtocolError(str(error)) from error

    payload = {
        "version": PROTOCOL_VERSION,
        "action": "open",
        "view": view,
        "anchor": {
            "output_name": context.output_name,
            "output": {
                "x": context.output.x,
                "y": context.output.y,
                "width": context.output.width,
                "height": context.output.height,
            },
            "module_name": context.module_name,
            "module": {
                "x": context.module.x,
                "y": context.module.y,
                "width": context.module.width,
                "height": context.module.height,
            },
        },
    }
    return encode_payload(payload)


def encode_payload(payload: Any) -> bytes:
    """Validate a request and encode it as one newline-delimited JSON message."""

    normalized = validate_request(payload)
    try:
        message = json.dumps(
            normalized, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        ).encode("utf-8") + b"\n"
    except (TypeError, ValueError, UnicodeEncodeError) as error:
        raise PopupProtocolError(f"could not encode popup request: {error}") from error
    if len(message) > MAX_MESSAGE_BYTES:
        raise PopupProtocolError("popup request exceeds the maximum message size")
    return message


def decode_request(message: bytes | bytearray | memoryview | str) -> dict[str, Any]:
    """Decode exactly one newline-delimited request, enforcing the size limit."""

    if isinstance(message, str):
        try:
            raw = message.encode("utf-8")
        except UnicodeEncodeError as error:
            raise PopupProtocolError("popup request is not valid UTF-8") from error
    elif isinstance(message, (bytes, bytearray, memoryview)):
        raw = bytes(message)
    else:
        raise PopupProtocolError("popup request must be bytes or text")

    if len(raw) > MAX_MESSAGE_BYTES:
        raise PopupProtocolError("popup request exceeds the maximum message size")
    if not raw.endswith(b"\n") or raw.count(b"\n") != 1:
        raise PopupProtocolError("popup request must contain exactly one newline-terminated message")

    try:
        payload = json.loads(raw[:-1].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise PopupProtocolError(f"popup request is not valid UTF-8 JSON: {error}") from error
    return validate_request(payload)


def encode_response(
    *,
    ok: bool,
    result: str | None = None,
    error: str | None = None,
) -> bytes:
    """Encode a bounded response to a validated client request."""

    if type(ok) is not bool:
        raise PopupProtocolError("response ok flag must be a boolean")
    if ok:
        if not isinstance(result, str) or result not in _SUCCESS_RESULTS or error is not None:
            raise PopupProtocolError("successful response requires a supported result only")
        payload: dict[str, Any] = {
            "version": PROTOCOL_VERSION,
            "ok": True,
            "result": result,
        }
    else:
        if result is not None or not isinstance(error, str) or not error.strip():
            raise PopupProtocolError("error response requires a non-empty diagnostic only")
        if any(ord(char) < 32 for char in error):
            raise PopupProtocolError("error diagnostic contains control characters")
        diagnostic = error.strip()
        if len(diagnostic) > MAX_DIAGNOSTIC_LENGTH:
            raise PopupProtocolError("error diagnostic is invalid or too long")
        payload = {"version": PROTOCOL_VERSION, "ok": False, "error": diagnostic}

    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"


def decode_response(message: bytes | bytearray | memoryview | str) -> dict[str, Any]:
    """Decode and validate one manager response."""

    if isinstance(message, str):
        try:
            raw = message.encode("utf-8")
        except UnicodeEncodeError as error:
            raise PopupProtocolError("popup response is not valid UTF-8") from error
    elif isinstance(message, (bytes, bytearray, memoryview)):
        raw = bytes(message)
    else:
        raise PopupProtocolError("popup response must be bytes or text")

    if len(raw) > MAX_MESSAGE_BYTES:
        raise PopupProtocolError("popup response exceeds the maximum message size")
    if not raw.endswith(b"\n") or raw.count(b"\n") != 1:
        raise PopupProtocolError("popup response must contain exactly one newline-terminated message")

    try:
        payload = json.loads(raw[:-1].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise PopupProtocolError(f"popup response is not valid UTF-8 JSON: {error}") from error

    if not isinstance(payload, dict):
        raise PopupProtocolError("popup response must be a JSON object")
    version = payload.get("version")
    if type(version) is not int or version != PROTOCOL_VERSION:
        raise PopupProtocolError(f"unsupported popup response version: {version!r}")
    if type(payload.get("ok")) is not bool:
        raise PopupProtocolError("popup response ok flag must be a boolean")

    if payload["ok"]:
        _require_exact_keys(payload, {"version", "ok", "result"}, "successful response")
        if not isinstance(payload["result"], str) or payload["result"] not in _SUCCESS_RESULTS:
            raise PopupProtocolError("popup response contains an unsupported result")
    else:
        _require_exact_keys(payload, {"version", "ok", "error"}, "error response")
        diagnostic = payload["error"]
        if (
            not isinstance(diagnostic, str)
            or not diagnostic.strip()
            or len(diagnostic) > MAX_DIAGNOSTIC_LENGTH
            or any(ord(char) < 32 for char in diagnostic)
        ):
            raise PopupProtocolError("popup response contains an invalid error diagnostic")
    return payload
