"""Pure request identity and replacement rules for the Waybar popup manager."""

from __future__ import annotations

from typing import Any, Mapping


def request_signature(request: Mapping[str, Any]) -> tuple[Any, ...]:
    """Return the exact view/anchor identity used for idempotent open requests."""

    anchor = request["anchor"]

    def rectangle(name: str) -> tuple[int, int, int, int]:
        rect = anchor[name]
        return (rect["x"], rect["y"], rect["width"], rect["height"])

    return (
        request["view"],
        anchor["output_name"],
        anchor["module_name"],
        rectangle("output"),
        rectangle("module"),
    )


def classify_open_request(
    active_signature: tuple[Any, ...] | None,
    request: Mapping[str, Any],
) -> tuple[str, tuple[Any, ...]]:
    """Classify an open request without mutating manager state."""

    requested_signature = request_signature(request)
    if active_signature is None:
        return "opened", requested_signature
    if active_signature == requested_signature:
        return "already-open", requested_signature
    return "replaced", requested_signature
