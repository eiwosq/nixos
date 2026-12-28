#!/usr/bin/env python3
"""Single-process GTK4 Layer Shell host for Waybar popups.

Socket requests are handled away from GTK and marshalled into the GTK main
context. This first registered view is deliberately diagnostic; production
views are migrated only after the shared shell has been accepted.
"""

from __future__ import annotations

import ctypes
from dataclasses import dataclass, field
import os
import signal
import sys
import threading
from typing import Any, Mapping

from popup_geometry import AnchorContext, Rect, calculate_placement
from popup_manager_core import classify_open_request
from popup_transport import PopupSocketServer, PopupTransportError


WINDOW_WIDTH = 380
WINDOW_HEIGHT = 210
CARET_HEIGHT = 10
MIN_WINDOW_HEIGHT = 96
DISPATCH_TIMEOUT = 1.0
FOCUS_LOSS_DELAY_MS = 220


@dataclass
class PendingRequest:
    request: dict[str, Any]
    completed: threading.Event = field(default_factory=threading.Event)
    result: str | None = None
    error: str | None = None


def _context_from_request(request: Mapping[str, Any]) -> AnchorContext:
    anchor = request["anchor"]
    output = anchor["output"]
    module = anchor["module"]
    return AnchorContext(
        output_name=anchor["output_name"],
        output=Rect(output["x"], output["y"], output["width"], output["height"]),
        module=Rect(module["x"], module["y"], module["width"], module["height"]),
        module_name=anchor["module_name"],
    )


def _create_application(Gtk: Any, Gdk: Any, Gio: Any, GLib: Any, Gtk4LayerShell: Any) -> Any:
    class PopupManager(Gtk.Application):
        def __init__(self) -> None:
            super().__init__(
                application_id="dev.workstation.WaybarPopupManager",
                flags=Gio.ApplicationFlags.NON_UNIQUE,
            )
            self._server = PopupSocketServer()
            self._server_thread: threading.Thread | None = None
            self._stop_event = threading.Event()
            self._started = False
            self._held = False
            self._startup_error = False
            self._display = None
            self._css_provider = None
            self._window = None
            self._window_had_focus = False
            self._active_signature: tuple[Any, ...] | None = None
            self._view_factories = {
                "diagnostic": self._build_diagnostic_view,
            }

        def do_activate(self) -> None:
            if self._started:
                return
            self._started = True

            self._display = Gdk.Display.get_default()
            if self._display is None:
                self._fail("no GDK display is available")
                return
            if not Gtk4LayerShell.is_supported():
                self._fail("the compositor does not support wlr-layer-shell")
                return

            try:
                self._install_theme()
                self._server.open()
                self.hold()
                self._held = True
            except (OSError, PopupTransportError, RuntimeError) as error:
                self._fail(str(error))
                return

            self._server_thread = threading.Thread(
                target=self._serve_socket,
                name="waybar-popup-socket",
                daemon=True,
            )
            self._server_thread.start()

        def _fail(self, diagnostic: str) -> None:
            self._startup_error = True
            print(f"workstation-waybar-popup-manager: {diagnostic}", file=sys.stderr)
            GLib.idle_add(self.quit)

        def _serve_socket(self) -> None:
            try:
                self._server.serve_forever(
                    self._dispatch_request,
                    stop_event=self._stop_event,
                )
            except PopupTransportError as error:
                if not self._stop_event.is_set():
                    print(
                        f"workstation-waybar-popup-manager: socket listener stopped: {error}",
                        file=sys.stderr,
                    )
                    GLib.idle_add(self._quit_after_listener_error)

        def _quit_after_listener_error(self) -> bool:
            self._startup_error = True
            self.quit()
            return GLib.SOURCE_REMOVE

        def _dispatch_request(self, request: dict[str, Any]) -> str:
            pending = PendingRequest(request=request)
            GLib.idle_add(self._process_pending_request, pending)
            if not pending.completed.wait(DISPATCH_TIMEOUT):
                raise PopupTransportError("GTK main loop did not process the popup request in time")
            if pending.error is not None:
                raise ValueError(pending.error)
            if pending.result is None:
                raise PopupTransportError("GTK main loop returned no popup result")
            return pending.result

        def _process_pending_request(self, pending: PendingRequest) -> bool:
            try:
                pending.result = self._open_request(pending.request)
            except (ValueError, RuntimeError, OSError) as error:
                pending.error = str(error) or "Popup request could not be opened"
            except Exception:
                import traceback

                traceback.print_exc()
                pending.error = "Popup Manager could not create the requested view"
            finally:
                pending.completed.set()
            return GLib.SOURCE_REMOVE

        def _install_theme(self) -> None:
            palette = {
                "background": os.environ.get("WORKSTATION_THEME_BACKGROUND", "#282C34"),
                "panel": os.environ.get("WORKSTATION_THEME_PANEL", "#21252B"),
                "foreground": os.environ.get("WORKSTATION_THEME_FOREGROUND", "#ABB2BF"),
                "muted": os.environ.get("WORKSTATION_THEME_MUTED", "#5C6370"),
                "yellow": os.environ.get("WORKSTATION_THEME_YELLOW", "#E5C07B"),
                "border": os.environ.get("WORKSTATION_THEME_MUTED", "#5C6370"),
            }
            css = f"""
                .workstation-popup-window {{
                    background-color: {palette["background"]};
                }}
                .workstation-popup-panel {{
                    background-color: {palette["panel"]};
                    color: {palette["foreground"]};
                    border: 1px solid {palette["border"]};
                    padding: 0;
                }}
                .workstation-popup-panel label {{
                    color: {palette["foreground"]};
                }}
                .workstation-popup-title {{
                    color: {palette["yellow"]};
                    font-weight: 700;
                    font-size: 14px;
                }}
                .workstation-popup-muted {{
                    color: {palette["muted"]};
                    font-size: 10px;
                }}
                .workstation-popup-panel scrolledwindow {{
                    background-color: transparent;
                    border: none;
                }}
            """
            self._css_provider = Gtk.CssProvider()
            self._css_provider.load_from_data(css.encode("utf-8"))
            Gtk.StyleContext.add_provider_for_display(
                self._display,
                self._css_provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )

        def _find_monitor(self, output_name: str) -> Any:
            monitors = self._display.get_monitors()
            matches = []
            connectors = []
            for index in range(monitors.get_n_items()):
                monitor = monitors.get_item(index)
                connector = monitor.get_connector()
                connectors.append(connector)
                if connector == output_name:
                    matches.append(monitor)

            if len(matches) != 1:
                raise ValueError(
                    "expected exactly one GDK monitor matching "
                    f"{output_name!r}, found {len(matches)}; connectors={connectors!r}"
                )
            return matches[0]

        def _open_request(self, request: dict[str, Any]) -> str:
            view_factory = self._view_factories.get(request["view"])
            if view_factory is None:
                raise ValueError(f"popup view {request['view']!r} is not registered")

            result, signature = classify_open_request(self._active_signature, request)
            if result == "already-open":
                return result

            context = _context_from_request(request)
            placement = calculate_placement(context, WINDOW_WIDTH, WINDOW_HEIGHT)
            if placement.height < MIN_WINDOW_HEIGHT:
                raise ValueError(
                    "not enough vertical space on the invoking output for the popup shell"
                )

            monitor = self._find_monitor(context.output_name)
            new_window = self._build_window(
                view_factory,
                request,
                context,
                placement,
                monitor,
            )

            old_window = self._window
            self._window = new_window
            self._window_had_focus = False
            self._active_signature = signature
            if old_window is not None:
                old_window.close()

            new_window.present()
            GLib.timeout_add(
                250,
                self._record_initial_focus,
                new_window,
            )
            return result

        def _build_window(
            self,
            view_factory: Any,
            request: dict[str, Any],
            context: AnchorContext,
            placement: Any,
            monitor: Any,
        ) -> Any:
            window = Gtk.Window(application=self)
            try:
                return self._configure_window(
                    window,
                    view_factory,
                    request,
                    context,
                    placement,
                    monitor,
                )
            except Exception:
                window.close()
                raise

        def _configure_window(
            self,
            window: Any,
            view_factory: Any,
            request: dict[str, Any],
            context: AnchorContext,
            placement: Any,
            monitor: Any,
        ) -> Any:
            window.set_title("Workstation popup")
            window.set_decorated(False)
            window.set_resizable(False)

            Gtk4LayerShell.init_for_window(window)
            Gtk4LayerShell.set_namespace(window, "workstation-waybar-popup")
            Gtk4LayerShell.set_layer(window, Gtk4LayerShell.Layer.TOP)
            Gtk4LayerShell.set_monitor(window, monitor)
            Gtk4LayerShell.set_anchor(window, Gtk4LayerShell.Edge.TOP, True)
            Gtk4LayerShell.set_anchor(window, Gtk4LayerShell.Edge.LEFT, True)
            Gtk4LayerShell.set_anchor(window, Gtk4LayerShell.Edge.RIGHT, False)
            Gtk4LayerShell.set_anchor(window, Gtk4LayerShell.Edge.BOTTOM, False)
            Gtk4LayerShell.set_margin(window, Gtk4LayerShell.Edge.LEFT, placement.x)
            Gtk4LayerShell.set_margin(window, Gtk4LayerShell.Edge.TOP, placement.y)
            Gtk4LayerShell.set_exclusive_zone(window, 0)
            Gtk4LayerShell.set_keyboard_mode(
                window,
                Gtk4LayerShell.KeyboardMode.ON_DEMAND,
            )

            shell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            shell.add_css_class("workstation-popup-window")
            shell.set_size_request(placement.width, placement.height)

            panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            panel.add_css_class("workstation-popup-panel")
            panel.set_size_request(
                placement.width,
                max(1, placement.height - CARET_HEIGHT),
            )

            scroller = Gtk.ScrolledWindow()
            scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scroller.set_has_frame(False)
            scroller.set_vexpand(True)
            scroller.set_child(
                view_factory(request, context, placement)
            )
            panel.append(scroller)

            caret = Gtk.DrawingArea()
            caret.set_content_width(placement.width)
            caret.set_content_height(CARET_HEIGHT)
            caret.set_draw_func(
                lambda _area, cr, _width, _height: self._draw_caret(cr, placement)
            )

            if placement.side == "below":
                shell.append(caret)
                shell.append(panel)
            else:
                shell.append(panel)
                shell.append(caret)

            window.set_child(shell)
            window.set_default_size(placement.width, placement.height)
            window.connect("close-request", self._on_close_request)
            window.connect("notify::is-active", self._on_focus_changed)

            keys = Gtk.EventControllerKey()

            def close_on_escape(_controller: Any, keyval: int, _keycode: int, _state: Any) -> bool:
                if keyval == Gdk.KEY_Escape:
                    self._dismiss_window(window)
                    return True
                return False

            keys.connect("key-pressed", close_on_escape)
            window.add_controller(keys)
            return window

        def _draw_caret(self, cr: Any, placement: Any) -> None:
            center = placement.caret_x
            if placement.side == "above":
                cr.move_to(center, CARET_HEIGHT)
                cr.line_to(center - 8, 0)
                cr.line_to(center + 8, 0)
            else:
                cr.move_to(center, 0)
                cr.line_to(center - 8, CARET_HEIGHT)
                cr.line_to(center + 8, CARET_HEIGHT)
            cr.close_path()
            cr.set_source_rgba(0.36, 0.39, 0.45, 1.0)
            cr.fill()

        def _build_diagnostic_view(
            self,
            request: dict[str, Any],
            context: AnchorContext,
            placement: Any,
        ) -> Any:
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            content.set_margin_start(14)
            content.set_margin_end(14)
            content.set_margin_top(12)
            content.set_margin_bottom(12)

            title = Gtk.Label(label="Popup Manager")
            title.set_xalign(0)
            title.add_css_class("workstation-popup-title")

            state = Gtk.Label(label="GTK4 diagnostic view is active")
            state.set_xalign(0)

            output = context.output
            module = context.module
            details_text = (
                f"Output: {context.output_name}\n"
                f"Waybar module: {context.module_name}\n"
                f"Output rectangle: ({output.x}, {output.y}) "
                f"{output.width}×{output.height}\n"
                f"Module rectangle: ({module.x}, {module.y}) "
                f"{module.width}×{module.height}\n"
                f"Popup: {placement.width}×{placement.height}, {placement.side}\n"
                f"Output-local position: ({placement.x}, {placement.y})"
            )
            details = Gtk.Label(label=details_text)
            details.set_xalign(0)
            details.set_wrap(True)
            details.set_selectable(True)

            hint = Gtk.Label(label="Press Escape or click outside this popup to close.")
            hint.set_xalign(0)
            hint.set_wrap(True)
            hint.add_css_class("workstation-popup-muted")

            content.append(title)
            content.append(state)
            content.append(details)
            content.append(hint)
            return content

        def _on_close_request(self, window: Any) -> bool:
            if self._window is window:
                self._window = None
                self._window_had_focus = False
                self._active_signature = None
            return False

        def _dismiss_window(self, window: Any) -> None:
            if self._window is window:
                self._window = None
                self._window_had_focus = False
                self._active_signature = None
            window.close()

        def _on_focus_changed(self, window: Any, _property: Any) -> None:
            if self._window is not window:
                return
            if window.get_property("is-active"):
                self._window_had_focus = True
            elif self._window_had_focus:
                GLib.timeout_add(
                    FOCUS_LOSS_DELAY_MS,
                    self._dismiss_if_unfocused,
                    window,
                )

        def _record_initial_focus(self, window: Any) -> bool:
            if self._window is window and window.get_property("is-active"):
                self._window_had_focus = True
            return GLib.SOURCE_REMOVE

        def _dismiss_if_unfocused(self, window: Any) -> bool:
            if (
                self._window is window
                and self._window_had_focus
                and not window.get_property("is-active")
            ):
                self._dismiss_window(window)
            return GLib.SOURCE_REMOVE

        def do_shutdown(self) -> None:
            self._stop_event.set()
            self._server.close()
            if self._server_thread is not None:
                self._server_thread.join(timeout=0.75)
            if self._window is not None:
                self._dismiss_window(self._window)
            if self._held:
                self._held = False
                self.release()
            Gtk.Application.do_shutdown(self)

    return PopupManager


def main() -> int:
    if not os.environ.get("WAYLAND_DISPLAY"):
        print(
            "workstation-waybar-popup-manager: WAYLAND_DISPLAY is not set",
            file=sys.stderr,
        )
        return 2

    try:
        ctypes.CDLL("libgtk4-layer-shell.so", mode=ctypes.RTLD_GLOBAL)
        import gi  # noqa: PLC0415

        gi.require_version("Gtk", "4.0")
        gi.require_version("Gdk", "4.0")
        gi.require_version("Gio", "2.0")
        gi.require_version("Gtk4LayerShell", "1.0")
        from gi.repository import Gdk, Gio, GLib, Gtk, Gtk4LayerShell  # noqa: PLC0415
    except (OSError, ImportError, ValueError) as error:
        print(
            "workstation-waybar-popup-manager: GTK4 Layer Shell bindings unavailable: "
            f"{error}",
            file=sys.stderr,
        )
        return 2

    manager_type = _create_application(Gtk, Gdk, Gio, GLib, Gtk4LayerShell)
    app = manager_type()

    def request_shutdown(_signum: int, _frame: Any) -> None:
        GLib.idle_add(app.quit)

    signal.signal(signal.SIGTERM, request_shutdown)
    signal.signal(signal.SIGINT, request_shutdown)

    app.run([])
    return 1 if app._startup_error else 0


if __name__ == "__main__":
    raise SystemExit(main())
