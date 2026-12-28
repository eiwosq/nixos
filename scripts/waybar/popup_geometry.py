#!/usr/bin/env python3
"""Pure geometry helpers for Waybar-anchored popups.

All coordinates are Wayland logical/application pixels. Output and module
rectangles use compositor-global coordinates; Placement uses output-local
coordinates suitable for GTK Layer Shell margins with TOP + LEFT anchors.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
from typing import Mapping


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    width: int
    height: int

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValueError("rectangle width and height must be positive")

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height

    @property
    def center_x(self) -> float:
        return self.x + self.width / 2

    def intersects(self, other: "Rect") -> bool:
        return (
            self.x < other.right
            and self.right > other.x
            and self.y < other.bottom
            and self.bottom > other.y
        )


@dataclass(frozen=True)
class AnchorContext:
    output_name: str
    output: Rect
    module: Rect
    module_name: str


@dataclass(frozen=True)
class Placement:
    """Final output-local window margins and caret position."""

    x: int
    y: int
    width: int
    height: int
    side: str
    caret_x: int


def _read_int(env: Mapping[str, str], name: str) -> int:
    raw = env.get(name)
    if raw is None or not raw.strip():
        raise ValueError(f"missing required environment variable {name}")
    try:
        return int(raw, 10)
    except ValueError as error:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from error


def context_from_env(env: Mapping[str, str] | None = None) -> AnchorContext:
    """Read the geometry contract exported by the patched Waybar."""

    source = os.environ if env is None else env
    output_name = source.get("WAYBAR_OUTPUT_NAME", "").strip()
    module_name = source.get("WAYBAR_MODULE_NAME", "").strip()
    if not output_name:
        raise ValueError("missing required environment variable WAYBAR_OUTPUT_NAME")
    if not module_name:
        raise ValueError("missing required environment variable WAYBAR_MODULE_NAME")

    output = Rect(
        _read_int(source, "WAYBAR_OUTPUT_X"),
        _read_int(source, "WAYBAR_OUTPUT_Y"),
        _read_int(source, "WAYBAR_OUTPUT_WIDTH"),
        _read_int(source, "WAYBAR_OUTPUT_HEIGHT"),
    )
    module = Rect(
        _read_int(source, "WAYBAR_MODULE_X"),
        _read_int(source, "WAYBAR_MODULE_Y"),
        _read_int(source, "WAYBAR_MODULE_WIDTH"),
        _read_int(source, "WAYBAR_MODULE_HEIGHT"),
    )
    if not module.intersects(output):
        raise ValueError("the invoking Waybar module does not intersect its reported output")
    return AnchorContext(output_name, output, module, module_name)


def calculate_placement(
    context: AnchorContext,
    requested_width: int,
    requested_height: int,
    *,
    gap: int = 6,
    margin: int = 8,
    caret_half_width: int = 8,
) -> Placement:
    """Place a popup above its module, falling below when necessary.

    If neither side has enough vertical space, use the side with more room and
    constrain the popup height to that space. Width is similarly constrained
    to the output. Callers should make the constrained dimension scrollable.
    """

    for name, value in (
        ("requested_width", requested_width),
        ("requested_height", requested_height),
        ("gap", gap),
        ("margin", margin),
        ("caret_half_width", caret_half_width),
    ):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} must be an integer")
    if requested_width <= 0 or requested_height <= 0:
        raise ValueError("requested popup dimensions must be positive")
    if gap < 0 or margin < 0 or caret_half_width < 0:
        raise ValueError("gap, margin and caret_half_width cannot be negative")

    output = context.output
    module = context.module
    available_width = output.width - 2 * margin
    available_height = output.height - 2 * margin
    if available_width <= 0 or available_height <= 0:
        raise ValueError("output is too small for the configured popup margins")

    width = min(requested_width, available_width)
    height = min(requested_height, available_height)
    raw_x = module.center_x - output.x - width / 2
    x = max(margin, min(round(raw_x), output.width - margin - width))

    above_space = max(0, module.y - output.y - gap - margin)
    below_space = max(0, output.bottom - module.bottom - gap - margin)
    if height <= above_space:
        side = "above"
        y = module.y - output.y - gap - height
    elif height <= below_space:
        side = "below"
        y = module.bottom - output.y + gap
    elif above_space >= below_space:
        side = "above"
        height = above_space
        y = margin
    else:
        side = "below"
        height = below_space
        y = module.bottom - output.y + gap

    if height <= 0:
        raise ValueError("there is no vertical space for a popup on this output")

    caret_min = min(caret_half_width, max(0, width // 2))
    caret_max = max(caret_min, width - caret_min)
    caret_x = round(module.center_x - (output.x + x))
    caret_x = max(caret_min, min(caret_x, caret_max))

    if x < margin or x + width > output.width - margin:
        raise AssertionError("horizontal placement escaped output bounds")
    if y < margin or y + height > output.height - margin:
        raise AssertionError("vertical placement escaped output bounds")

    return Placement(x, y, width, height, side, caret_x)
