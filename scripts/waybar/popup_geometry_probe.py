#!/usr/bin/env python3
"""GTK4 Layer Shell probe for exact Waybar module anchoring.

This is a development probe, not the production popup daemon. It requires the
Stage 1 Waybar patch, a running Wayland session and the geometry environment
contract documented in docs/popup-system-stage-1.md.
"""

from __future__ import annotations

import ctypes
import os
import sys

from popup_geometry import calculate_placement, context_from_env


def main() -> int:
    try:
        context = context_from_env()
        placement = calculate_placement(context, 380, 210)
    except (ValueError, AssertionError) as error:
        print(f"workstation-popup-probe: {error}", file=sys.stderr)
        return 2

    if os.environ.get("WAYLAND_DISPLAY") is None:
        print(
            "workstation-popup-probe: WAYLAND_DISPLAY is not set; run inside Sway/Wayland",
            file=sys.stderr,
        )
        return 2

    try:
        # Gtk4LayerShell's typelib depends on its shared library being loaded
        # before the GI namespace is imported (see the upstream Python example).
        ctypes.CDLL("libgtk4-layer-shell.so", mode=ctypes.RTLD_GLOBAL)
        import gi  # noqa: PLC0415

        gi.require_version("Gtk", "4.0")
        gi.require_version("Gdk", "4.0")
        gi.require_version("Gtk4LayerShell", "1.0")
        from gi.repository import Gdk, Gtk, Gtk4LayerShell  # noqa: PLC0415
    except (OSError, ImportError, ValueError) as error:
        print(
            f"workstation-popup-probe: GTK4 Layer Shell bindings unavailable: {error}",
            file=sys.stderr,
        )
        return 2

    class Probe(Gtk.Application):
        def __init__(self) -> None:
            super().__init__(application_id="dev.workstation.PopupGeometryProbe")
            self.window = None

        def do_activate(self) -> None:
            display = Gdk.Display.get_default()
            if display is None:
                print("workstation-popup-probe: no GDK display", file=sys.stderr)
                self.quit()
                return

            monitors = display.get_monitors()
            matches = []
            found = []
            for index in range(monitors.get_n_items()):
                monitor = monitors.get_item(index)
                connector = monitor.get_connector()
                found.append(connector)
                if connector == context.output_name:
                    matches.append(monitor)

            if len(matches) != 1:
                print(
                    "workstation-popup-probe: expected exactly one GDK monitor matching "
                    f"{context.output_name!r}, found {len(matches)}; connectors={found!r}",
                    file=sys.stderr,
                )
                self.quit()
                return

            if not Gtk4LayerShell.is_supported():
                print(
                    "workstation-popup-probe: the compositor does not support wlr-layer-shell",
                    file=sys.stderr,
                )
                self.quit()
                return

            css = Gtk.CssProvider()
            css.load_from_data(b"""
                .popup-probe { background: #21252b; color: #abb2bf; border: 1px solid #5c6370; }
                .popup-probe label { color: #abb2bf; }
                .popup-probe .title-3 { color: #e5c07b; font-weight: 600; }
                .popup-probe button { background: #282c34; color: #abb2bf; border: 1px solid #5c6370; border-radius: 0; }
            """)
            Gtk.StyleContext.add_provider_for_display(
                display, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

            self.window = Gtk.Window(application=self)
            self.window.set_title("Popup geometry probe")
            self.window.set_decorated(False)
            Gtk4LayerShell.init_for_window(self.window)
            Gtk4LayerShell.set_namespace(self.window, "workstation-popup-geometry-probe")
            Gtk4LayerShell.set_layer(self.window, Gtk4LayerShell.Layer.TOP)
            Gtk4LayerShell.set_monitor(self.window, matches[0])
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.TOP, True)
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.LEFT, True)
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.RIGHT, False)
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.BOTTOM, False)
            Gtk4LayerShell.set_margin(self.window, Gtk4LayerShell.Edge.LEFT, placement.x)
            Gtk4LayerShell.set_margin(self.window, Gtk4LayerShell.Edge.TOP, placement.y)
            Gtk4LayerShell.set_exclusive_zone(self.window, 0)
            Gtk4LayerShell.set_keyboard_mode(
                self.window, Gtk4LayerShell.KeyboardMode.ON_DEMAND
            )

            root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            root.add_css_class("popup-probe")
            caret = Gtk.DrawingArea()
            caret.set_content_width(placement.width)
            caret.set_content_height(10)

            def draw_caret(_area, cr, _width, _height) -> None:
                center = placement.caret_x
                if placement.side == "above":
                    cr.move_to(center, 10)
                    cr.line_to(center - 8, 0)
                    cr.line_to(center + 8, 0)
                else:
                    cr.move_to(center, 0)
                    cr.line_to(center - 8, 10)
                    cr.line_to(center + 8, 10)
                cr.close_path()
                cr.set_source_rgba(0.38, 0.43, 0.52, 1.0)
                cr.fill()

            caret.set_draw_func(draw_caret)

            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            content.set_margin_start(14)
            content.set_margin_end(14)
            content.set_margin_top(10)
            content.set_margin_bottom(12)
            title = Gtk.Label(label="Waybar popup geometry probe")
            title.add_css_class("title-3")
            title.set_xalign(0)
            detail = Gtk.Label(
                label=(
                    f"Output: {context.output_name}\n"
                    f"Module: {context.module_name}\n"
                    f"Module rect: {context.module}\n"
                    f"Popup: {placement.width}×{placement.height}, {placement.side}\n"
                    f"Output-local margin: ({placement.x}, {placement.y})"
                )
            )
            detail.set_xalign(0)
            detail.set_selectable(True)
            hint = Gtk.Label(label="Press Escape or click Close to dismiss this probe.")
            hint.set_xalign(0)
            close = Gtk.Button(label="Close")
            close.set_halign(Gtk.Align.END)
            close.connect("clicked", lambda *_: self.quit())
            content.append(title)
            content.append(detail)
            content.append(hint)
            content.append(close)
            if placement.side == "below":
                root.append(caret)
            root.append(content)
            if placement.side == "above":
                root.append(caret)
            self.window.set_child(root)
            self.window.set_default_size(placement.width, placement.height)

            keys = Gtk.EventControllerKey()

            def close_on_escape(_controller, keyval, _keycode, _state) -> bool:
                if keyval == Gdk.KEY_Escape:
                    self.quit()
                    return True
                return False

            keys.connect("key-pressed", close_on_escape)
            self.window.add_controller(keys)
            self.window.present()

    app = Probe()
    app.run([])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
