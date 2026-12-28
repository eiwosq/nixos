#!/usr/bin/env python3
"""Pure geometry helpers for Waybar-anchored popups.

All coordinates are Wayland logical/application pixels. Output, module and
usable-area rectangles use compositor-global coordinates; Placement contains
output-local margins for GTK Layer Shell TOP + LEFT anchors.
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
        for name, value in (
            ("x", self.x),
            ("y", self.y),
            ("width", self.width),
            ("height", self.height),
        ):
            if type(value) is not int:
                raise ValueError(f"rectangle {name} must be an integer")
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

    def contains(self, other: "Rect") -> bool:
        return (
            self.x <= other.x
            and self.y <= other.y
            and self.right >= other.right
            and self.bottom >= other.bottom
        )

    def intersection(self, other: "Rect") -> "Rect | None":
        left = max(self.x, other.x)
        top = max(self.y, other.y)
        right = min(self.right, other.right)
        bottom = min(self.bottom, other.bottom)
        if right <= left or bottom <= top:
            return None
        return Rect(left, top, right - left, bottom - top)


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


def rebase_context_to_output(context: AnchorContext, new_output: Rect) -> AnchorContext:
    """Rebase a live popup anchor when its physical output moves or resizes.

    The horizontal module center is kept at the same relative output position;
    its vertical offset from the bottom edge is preserved for the bottom Waybar
    panel. Module dimensions remain in logical pixels.
    """

    old_output = context.output
    horizontal_fraction = (
        (context.module.center_x - old_output.x) / old_output.width
    )
    new_center_x = new_output.x + horizontal_fraction * new_output.width
    new_x = round(new_center_x - context.module.width / 2)
    bottom_inset = old_output.bottom - context.module.bottom
    new_y = new_output.bottom - bottom_inset - context.module.height

    new_module = Rect(
        new_x,
        new_y,
        context.module.width,
        context.module.height,
    )
    if not new_module.intersects(new_output):
        raise ValueError("rebased Waybar module no longer intersects the output")
    return AnchorContext(
        output_name=context.output_name,
        output=new_output,
        module=new_module,
        module_name=context.module_name,
    )


def calculate_placement(
    context: AnchorContext,
    requested_width: int,
    requested_height: int,
    *,
    usable_area: Rect | None = None,
    gap: int = 6,
    margin: int = 8,
    caret_half_width: int = 8,
) -> Placement:
    """Fit a popup into the monitor's usable area and aim it at its module.

    Coordinates accepted by this function are compositor-global logical
    pixels. The returned x/y values are local to the invoking output, as
    required by GTK Layer Shell. If neither side has enough vertical space,
    the popup is shortened to the roomier side and its content must scroll.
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
    area = output if usable_area is None else output.intersection(usable_area)
    if area is None:
        raise ValueError("usable work area does not intersect the invoking output")

    available_width = area.width - 2 * margin
    available_height = area.height - 2 * margin
    if available_width <= 0 or available_height <= 0:
        raise ValueError("usable work area is too small for the configured popup margins")

    width = min(requested_width, available_width)
    height = min(requested_height, available_height)
    left_min = area.x + margin
    left_max = area.right - margin - width
    raw_left = round(module.center_x - width / 2)
    left = max(left_min, min(raw_left, left_max))

    above_bottom = min(module.y - gap, area.bottom - margin)
    above_space = max(0, above_bottom - (area.y + margin))
    below_top = max(module.bottom + gap, area.y + margin)
    below_space = max(0, area.bottom - margin - below_top)

    if height <= above_space:
        side = "above"
        top = above_bottom - height
    elif height <= below_space:
        side = "below"
        top = below_top
    elif above_space >= below_space:
        side = "above"
        height = above_space
        top = area.y + margin
    else:
        side = "below"
        height = below_space
        top = area.bottom - margin - height

    if height <= 0:
        raise ValueError("there is no vertical space for a popup in the usable work area")

    caret_min = min(caret_half_width, max(0, width // 2))
    caret_max = max(caret_min, width - caret_min)
    caret_x = round(module.center_x - left)
    caret_x = max(caret_min, min(caret_x, caret_max))

    if left < left_min or left + width > area.right - margin:
        raise AssertionError("horizontal placement escaped the usable work area")
    if top < area.y + margin or top + height > area.bottom - margin:
        raise AssertionError("vertical placement escaped the usable work area")

    return Placement(
        x=left - output.x,
        y=top - output.y,
        width=width,
        height=height,
        side=side,
        caret_x=caret_x,
    )
