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



def same_view_owner(
    active_request: Mapping[str, Any] | None,
    request: Mapping[str, Any],
) -> bool:
    """Whether a new anchor still belongs to the same registered panel view."""

    if active_request is None:
        return False
    active_anchor = active_request["anchor"]
    anchor = request["anchor"]
    return (
        active_request["view"] == request["view"]
        and active_anchor["output_name"] == anchor["output_name"]
        and active_anchor["module_name"] == anchor["module_name"]
    )


class RepositionGate:
    """Coalesce output/workspace notifications without accepting stale results.

    At most one geometry query is current at a time. Additional notifications
    mark the result dirty so exactly one follow-up query is scheduled after the
    current query finishes. A completion from an older generation cannot clear
    a newer query's pending state.
    """

    def __init__(self) -> None:
        self.pending_generation: int | None = None
        self.dirty = False

    def begin(self, generation: int) -> bool:
        if self.pending_generation is not None:
            self.dirty = True
            return False
        self.pending_generation = generation
        return True

    def finish(self, generation: int) -> bool:
        if self.pending_generation != generation:
            return False
        self.pending_generation = None
        should_repeat = self.dirty
        self.dirty = False
        return should_repeat

    def reset(self) -> None:
        self.pending_generation = None
        self.dirty = False
