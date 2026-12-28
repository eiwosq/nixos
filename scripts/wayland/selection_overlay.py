#!/usr/bin/env python3
"""Wayland layer-shell selector and click-through recording outline for Sway."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from typing import Any


def run_json(*command: str) -> Any:
    result = subprocess.run(
        command, capture_output=True, text=True, check=False, timeout=8
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f"{command[0]} failed")
    return json.loads(result.stdout)


def active_outputs() -> list[dict[str, Any]]:
    items = run_json("swaymsg", "-t", "get_outputs", "-r")
    outputs = [item for item in items if item.get("active") and item.get("name")]
    if not outputs:
        raise RuntimeError("Sway reports no active displays")
    for item in outputs:
        rect = item.get("rect") or {}
        if int(rect.get("width", 0)) < 2 or int(rect.get("height", 0)) < 2:
            raise RuntimeError(f"Sway returned invalid geometry for {item['name']}")
    return outputs


def choose_main_output(outputs: list[dict[str, Any]]) -> dict[str, Any]:
    identity_path = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "workstation/displays.json"
    try:
        settings = json.loads(identity_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        settings = {}
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Cannot read main-display settings from {identity_path}: {error}") from error

    main = settings.get("main") if isinstance(settings, dict) else None
    if not isinstance(main, dict):
        raise RuntimeError(
            "The main display is not configured. Run workstation-display list --modes, "
            "then workstation-display select-main <OUTPUT>."
        )

    kind = main.get("kind")
    if kind == "edid":
        identity = main.get("identity")
        fields = ("make", "model", "serial")
        if not isinstance(identity, dict) or any(not str(identity.get(key, "")).strip() for key in fields):
            raise RuntimeError("The configured main-display EDID identity is incomplete.")
        matches = [
            item for item in outputs
            if all(str(item.get(key, "")).strip() == str(identity[key]).strip() for key in fields)
        ]
        selector = "EDID " + " / ".join(str(identity[key]) for key in fields)
    elif kind == "connector":
        connector = str(main.get("connector", "")).strip()
        if not connector:
            raise RuntimeError("The configured main-display connector is empty.")
        matches = [item for item in outputs if str(item.get("name", "")) == connector]
        selector = f"connector {connector}"
    else:
        raise RuntimeError(
            "The main-display setting has an unsupported identity. "
            "Select the main display again with workstation-display select-main <OUTPUT>."
        )

    if len(matches) != 1:
        raise RuntimeError(
            f"Configured main display ({selector}) is not connected or is ambiguous. "
            "Reconnect it or select the main display again with workstation-display select-main <OUTPUT>."
        )
    return matches[0]


def even(value: int) -> int:
    return value - value % 2


def clamp_point(
    point: tuple[float, float], size: tuple[int, int],
) -> tuple[float, float]:
    """Keep a drag endpoint inside the monitor-local drawing area."""
    width, height = size
    return (
        min(max(point[0], 0.0), float(max(0, width))),
        min(max(point[1], 0.0), float(max(0, height))),
    )


def normalize_drag(start: tuple[float, float], end: tuple[float, float]) -> tuple[float, float, float, float] | None:
    left, right = sorted((start[0], end[0]))
    top, bottom = sorted((start[1], end[1]))
    if right - left < 2 or bottom - top < 2:
        return None
    return left, top, right - left, bottom - top


def geometry_for_drag(
    output: dict[str, Any], local: tuple[float, float, float, float],
    widget_size: tuple[int, int],
) -> dict[str, Any]:
    left, top, width, height = local
    rect = output["rect"]
    scale_x = int(rect["width"]) / max(1, widget_size[0])
    scale_y = int(rect["height"]) / max(1, widget_size[1])
    x = int(rect["x"]) + round(left * scale_x)
    y = int(rect["y"]) + round(top * scale_y)
    width_px = even(round(width * scale_x))
    height_px = even(round(height * scale_y))
    if width_px < 2 or height_px < 2:
        raise ValueError("selected rectangle is too small")
    return {
        "output": str(output["name"]), "x": x, "y": y,
        "width": width_px, "height": height_px,
    }


def entire_output(output: dict[str, Any]) -> dict[str, Any]:
    rect = output["rect"]
    return {
        "output": str(output["name"]),
        "x": int(rect["x"]), "y": int(rect["y"]),
        "width": even(int(rect["width"])),
        "height": even(int(rect["height"])),
    }


def load_gtk() -> tuple[Any, Any, Any, Any, Any]:
    from ctypes import CDLL

    library = os.environ.get("GTK4_LAYER_SHELL_LIB")
    CDLL(str(Path(library) / "libgtk4-layer-shell.so") if library else "libgtk4-layer-shell.so")
    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    gi.require_version("Gtk4LayerShell", "1.0")
    from gi.repository import Gdk, GLib, Gtk
    from gi.repository import Gtk4LayerShell as LayerShell
    import cairo

    return Gtk, Gdk, GLib, LayerShell, cairo


class Selector:
    def __init__(self, outputs: list[dict[str, Any]], main: dict[str, Any]):
        self.Gtk, self.Gdk, self.GLib, self.LayerShell, self.cairo = load_gtk()
        self.outputs = {str(item["name"]): item for item in outputs}
        self.main = main
        self.windows: dict[str, Any] = {}
        self.areas: dict[str, Any] = {}
        self.selected: dict[str, Any] | None = None
        self.dragging: dict[str, Any] | None = None
        self.focus_output = str(main["name"])
        self.result: dict[str, Any] | None = None
        self.error: str | None = None
        self.app = self.Gtk.Application(application_id="org.workstation.Recorder.Selection")
        self.app.connect("activate", self.activate)

    def activate(self, app: Any) -> None:
        try:
            self.setup(app)
        except Exception as error:
            self.error = str(error)
            self.app.quit()

    def setup(self, app: Any) -> None:
        display = self.Gdk.Display.get_default()
        if display is None:
            raise RuntimeError("GTK could not connect to the Wayland display")
        monitor_model = display.get_monitors()
        by_connector: dict[str, Any] = {}
        for index in range(monitor_model.get_n_items()):
            monitor = monitor_model.get_item(index)
            connector = monitor.get_connector()
            if connector:
                by_connector[str(connector)] = monitor

        css = self.Gtk.CssProvider()
        css.load_from_data(b"window { background-color: transparent; } drawingarea { background-color: transparent; }")
        self.Gtk.StyleContext.add_provider_for_display(
            display, css, self.Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        for name, output in self.outputs.items():
            monitor = by_connector.get(name)
            if monitor is None:
                raise RuntimeError(f"GTK could not map Sway output {name} to a Wayland monitor")
            window = self.Gtk.Window(application=app)
            window.set_decorated(False)
            window.set_default_size(int(output["rect"]["width"]), int(output["rect"]["height"]))
            self.LayerShell.init_for_window(window)
            self.LayerShell.set_monitor(window, monitor)
            self.LayerShell.set_layer(window, self.LayerShell.Layer.OVERLAY)
            for edge in (
                self.LayerShell.Edge.TOP, self.LayerShell.Edge.BOTTOM,
                self.LayerShell.Edge.LEFT, self.LayerShell.Edge.RIGHT,
            ):
                self.LayerShell.set_anchor(window, edge, True)
            self.LayerShell.set_exclusive_zone(window, 0)
            self.LayerShell.set_keyboard_mode(
                window,
                self.LayerShell.KeyboardMode.EXCLUSIVE
                if name == self.focus_output else self.LayerShell.KeyboardMode.NONE,
            )
            area = self.Gtk.DrawingArea()
            area.set_hexpand(True)
            area.set_vexpand(True)
            area.set_draw_func(lambda widget, context, width, height, key=name: self.draw(
                key, context, width, height
            ))
            drag = self.Gtk.GestureDrag.new()
            drag.set_button(1)
            drag.connect("drag-begin", self.drag_begin, name)
            drag.connect("drag-update", self.drag_update, name)
            drag.connect("drag-end", self.drag_end, name)
            area.add_controller(drag)
            motion = self.Gtk.EventControllerMotion.new()
            motion.connect("enter", lambda controller, x, y, key=name: self.focus(key))
            area.add_controller(motion)
            keys = self.Gtk.EventControllerKey.new()
            keys.connect("key-pressed", self.key_pressed, name)
            window.add_controller(keys)
            window.set_child(area)
            self.windows[name] = window
            self.areas[name] = area

        for window in self.windows.values():
            window.present()

    def focus(self, output_name: str) -> None:
        if output_name not in self.windows:
            return
        self.focus_output = output_name
        for name, window in self.windows.items():
            self.LayerShell.set_keyboard_mode(
                window,
                self.LayerShell.KeyboardMode.EXCLUSIVE
                if name == output_name else self.LayerShell.KeyboardMode.NONE,
            )

    def drag_begin(self, gesture: Any, x: float, y: float, output_name: str) -> None:
        if output_name not in self.outputs:
            return
        self.focus(output_name)
        area = self.areas[output_name]
        start = clamp_point((x, y), (area.get_width(), area.get_height()))
        self.dragging = {"output": output_name, "start": start, "end": start}
        self.selected = None
        self.redraw()

    def drag_update(self, gesture: Any, offset_x: float, offset_y: float, output_name: str) -> None:
        if self.dragging and self.dragging["output"] == output_name:
            sx, sy = self.dragging["start"]
            area = self.areas[output_name]
            self.dragging["end"] = clamp_point(
                (sx + offset_x, sy + offset_y),
                (area.get_width(), area.get_height()),
            )
            self.redraw()

    def drag_end(self, gesture: Any, offset_x: float, offset_y: float, output_name: str) -> None:
        if not self.dragging or self.dragging["output"] != output_name:
            return
        sx, sy = self.dragging["start"]
        area = self.areas[output_name]
        end = clamp_point(
            (sx + offset_x, sy + offset_y),
            (area.get_width(), area.get_height()),
        )
        local = normalize_drag((sx, sy), end)
        if local is not None:
            area = self.areas[output_name]
            self.selected = geometry_for_drag(
                self.outputs[output_name], local,
                (area.get_width(), area.get_height()),
            )
            self.selected["local"] = local
        else:
            self.selected = None
        self.dragging = None
        self.redraw()

    def key_pressed(self, controller: Any, keyval: int, keycode: int, state: Any, output_name: str) -> bool:
        if keyval in (self.Gdk.KEY_Return, self.Gdk.KEY_KP_Enter):
            full_screen = self.selected is None
            self.result = dict(self.selected) if self.selected else entire_output(self.main)
            self.result["mode"] = "screen" if full_screen else "region"
            self.result.pop("local", None)
            self.app.quit()
            return True
        if keyval == self.Gdk.KEY_Escape:
            self.app.quit()
            return True
        return False

    def redraw(self) -> None:
        for area in self.areas.values():
            area.queue_draw()

    def draw(self, output_name: str, cr: Any, width: int, height: int) -> None:
        cr.save()
        cr.set_operator(self.cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.set_operator(self.cairo.OPERATOR_OVER)
        cr.set_source_rgba(0.0, 0.0, 0.0, 0.58)
        cr.paint()

        selected = self.selected
        active_drag = self.dragging
        local = None
        if selected and selected["output"] == output_name:
            local = selected.get("local")
        elif active_drag and active_drag["output"] == output_name:
            local = normalize_drag(active_drag["start"], active_drag["end"])
        if local:
            x, y, box_width, box_height = local
            cr.save()
            cr.set_operator(self.cairo.OPERATOR_CLEAR)
            cr.rectangle(x, y, box_width, box_height)
            cr.fill()
            cr.restore()
            cr.set_operator(self.cairo.OPERATOR_OVER)
            cr.set_source_rgba(0.08, 0.10, 0.13, 0.95)
            cr.set_line_width(6)
            cr.set_dash([8, 5], 0)
            cr.rectangle(x, y, box_width, box_height)
            cr.stroke()
            cr.set_source_rgba(0.38, 0.69, 0.94, 1.0)
            cr.set_line_width(2)
            cr.set_dash([8, 5], 0)
            cr.rectangle(x, y, box_width, box_height)
            cr.stroke()

            dimensions = geometry_for_drag(
                self.outputs[output_name], local, (width, height)
            )
            label = f"{dimensions['width']} × {dimensions['height']} px"
            label_width = max(104, len(label) * 9 + 16)
            label_height = 24
            candidates = (
                (x, y - label_height - 8),
                (x, y + box_height + 8),
                (x - label_width - 8, y),
                (x + box_width + 8, y),
            )
            for label_x, label_y in candidates:
                inside_monitor = (
                    label_x >= 0 and label_y >= 0
                    and label_x + label_width <= width
                    and label_y + label_height <= height
                )
                overlaps_selection = (
                    label_x < x + box_width and label_x + label_width > x
                    and label_y < y + box_height and label_y + label_height > y
                )
                if inside_monitor and not overlaps_selection:
                    cr.set_dash([])
                    cr.set_source_rgba(0.08, 0.10, 0.13, 0.95)
                    cr.rectangle(label_x, label_y, label_width, label_height)
                    cr.fill()
                    cr.set_source_rgba(0.92, 0.94, 0.97, 1.0)
                    cr.select_font_face("Sans", self.cairo.FONT_SLANT_NORMAL, self.cairo.FONT_WEIGHT_BOLD)
                    cr.set_font_size(13)
                    cr.move_to(label_x + 8, label_y + 17)
                    cr.show_text(label)
                    break

        show_hint = (
            not (self.selected and self.selected["output"] == output_name)
            and not (self.dragging and self.dragging["output"] == output_name)
        )
        if show_hint:
            cr.set_dash([])
            cr.set_source_rgba(0.08, 0.10, 0.13, 0.90)
            cr.rectangle(20, 20, min(width - 40, 720), 54)
            cr.fill()
            cr.set_source_rgba(0.92, 0.94, 0.97, 1.0)
            cr.select_font_face("Sans", self.cairo.FONT_SLANT_NORMAL, self.cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(15)
            cr.move_to(34, 53)
            cr.show_text("Drag to select  |  Enter: confirm  |  Esc: cancel  |  Enter without selection: main display")
        cr.restore()


    def run(self) -> dict[str, Any] | None:
        self.app.run([])
        if self.error:
            raise RuntimeError(self.error)
        return self.result


class Outline:
    def __init__(self, output: dict[str, Any], geometry: dict[str, int], ready_file: str | None):
        self.Gtk, self.Gdk, self.GLib, self.LayerShell, self.cairo = load_gtk()
        self.output = output
        self.geometry = geometry
        self.ready_file = Path(ready_file) if ready_file else None
        self.error: str | None = None
        self.app = self.Gtk.Application(application_id="org.workstation.Recorder.Outline")
        self.app.connect("activate", self.activate)

    def activate(self, app: Any) -> None:
        try:
            self.setup(app)
        except Exception as error:
            self.error = str(error)
            self.app.quit()

    def setup(self, app: Any) -> None:
        display = self.Gdk.Display.get_default()
        monitors = display.get_monitors()
        monitor = None
        for index in range(monitors.get_n_items()):
            candidate = monitors.get_item(index)
            if candidate.get_connector() == self.output["name"]:
                monitor = candidate
                break
        if monitor is None:
            raise RuntimeError(f"GTK could not map Sway output {self.output['name']} to a Wayland monitor")

        css = self.Gtk.CssProvider()
        css.load_from_data(b"window { background-color: transparent; } drawingarea { background-color: transparent; }")
        self.Gtk.StyleContext.add_provider_for_display(
            display, css, self.Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        window = self.Gtk.Window(application=app)
        window.set_decorated(False)
        window.set_default_size(int(self.output["rect"]["width"]), int(self.output["rect"]["height"]))
        self.LayerShell.init_for_window(window)
        self.LayerShell.set_monitor(window, monitor)
        self.LayerShell.set_layer(window, self.LayerShell.Layer.OVERLAY)
        for edge in (
            self.LayerShell.Edge.TOP, self.LayerShell.Edge.BOTTOM,
            self.LayerShell.Edge.LEFT, self.LayerShell.Edge.RIGHT,
        ):
            self.LayerShell.set_anchor(window, edge, True)
        self.LayerShell.set_exclusive_zone(window, 0)
        self.LayerShell.set_keyboard_mode(window, self.LayerShell.KeyboardMode.NONE)
        area = self.Gtk.DrawingArea()
        area.set_hexpand(True)
        area.set_vexpand(True)
        area.set_draw_func(self.draw)
        window.set_child(area)
        window.present()
        surface = window.get_surface()
        if surface is not None:
            surface.set_input_region(self.cairo.Region())
        if self.ready_file:
            self.GLib.timeout_add(200, self.mark_ready)
        signal.signal(signal.SIGTERM, lambda *_: self.GLib.idle_add(app.quit))
        signal.signal(signal.SIGINT, lambda *_: self.GLib.idle_add(app.quit))

    def mark_ready(self) -> bool:
        try:
            self.ready_file.write_text("ready\n", encoding="utf-8")
        except OSError:
            pass
        return False

    def draw(self, area: Any, cr: Any, width: int, height: int) -> None:
        cr.save()
        cr.set_operator(self.cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.set_operator(self.cairo.OPERATOR_OVER)
        output_rect = self.output["rect"]
        scale_x = width / max(1, int(output_rect["width"]))
        scale_y = height / max(1, int(output_rect["height"]))
        x = (self.geometry["x"] - int(output_rect["x"])) * scale_x
        y = (self.geometry["y"] - int(output_rect["y"])) * scale_y
        box_width = self.geometry["width"] * scale_x
        box_height = self.geometry["height"] * scale_y
        # Keep every painted pixel outside the captured rectangle.
        cr.set_source_rgba(0.02, 0.03, 0.05, 0.98)
        cr.set_line_width(7)
        cr.set_dash([10, 6], 0)
        cr.rectangle(x - 6, y - 6, box_width + 12, box_height + 12)
        cr.stroke()
        cr.set_source_rgba(0.38, 0.69, 0.94, 1.0)
        cr.set_line_width(3)
        cr.set_dash([10, 6], 0)
        cr.rectangle(x - 6, y - 6, box_width + 12, box_height + 12)
        cr.stroke()

        cr.restore()

    def run(self) -> None:
        self.app.run([])
        if self.error:
            raise RuntimeError(self.error)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("select")
    outline = sub.add_parser("outline")
    outline.add_argument("--output", required=True)
    outline.add_argument("--geometry", required=True)
    outline.add_argument("--ready-file")
    args = parser.parse_args()

    outputs = active_outputs()
    if args.command == "select":
        main = choose_main_output(outputs)
        selection = Selector(outputs, main).run()
        if selection is None:
            return 2
        print(json.dumps(selection, separators=(",", ":")))
        return 0

    target = next((item for item in outputs if item["name"] == args.output), None)
    if target is None:
        raise RuntimeError(f"selected output {args.output} is no longer connected")
    try:
        point, dimensions = args.geometry.split(maxsplit=1)
        x_text, y_text = point.split(",", maxsplit=1)
        width_text, height_text = dimensions.split("x", maxsplit=1)
        geometry = {"x": int(x_text), "y": int(y_text), "width": int(width_text), "height": int(height_text)}
    except (ValueError, AttributeError):
        raise ValueError("geometry must have the form 'x,y widthxheight'") from None
    rect = target["rect"]
    if not (
        geometry["x"] >= int(rect["x"])
        and geometry["y"] >= int(rect["y"])
        and geometry["x"] + geometry["width"] <= int(rect["x"]) + int(rect["width"])
        and geometry["y"] + geometry["height"] <= int(rect["y"]) + int(rect["height"])
    ):
        raise ValueError("outline geometry is outside the selected output")
    Outline(target, geometry, args.ready_file).run()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, TimeoutError) as error:
        print(f"workstation-selection-overlay: {error}", file=sys.stderr)
        raise SystemExit(1)
