#!/usr/bin/env python3
"""Single-process GTK4 Layer Shell host for Waybar popups.

Socket I/O and Sway IPC run outside GTK's main thread. All window creation,
measurement, positioning, updates and dismissal are marshalled to GLib.
"""

from __future__ import annotations

import ctypes
from dataclasses import dataclass, field
import fcntl
import os
from pathlib import Path
import signal
import sys
import threading
from typing import Any, Callable, Mapping

from popup_geometry import (
    AnchorContext,
    Rect,
    calculate_placement,
    rebase_context_to_output,
)
from popup_manager_core import (
    RepositionGate,
    classify_open_request,
    request_signature,
    same_view_owner,
)
from popup_sway import (
    PopupSwayError,
    query_workspace_area,
    watch_workspace_geometry,
)
from popup_transport import PopupSocketServer, PopupTransportError


PREFERRED_WIDTH = 380
MIN_WINDOW_HEIGHT = 96
CARET_HEIGHT = 10
DISPATCH_TIMEOUT = 0.9
WORKSPACE_QUERY_TIMEOUT = 0.5
FOCUS_LOSS_DELAY_MS = 220
INITIAL_FOCUS_CHECK_MS = 250


@dataclass
class PendingRequest:
    request: dict[str, Any]
    usable_area: Rect
    completed: threading.Event = field(default_factory=threading.Event)
    result: str | None = None
    error: str | None = None


@dataclass
class PopupView:
    widget: Any
    close_callback: Callable[[], None] | None = None
    _closed: bool = False

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self.close_callback is not None:
            self.close_callback()


@dataclass
class PopupSurface:
    window: Any
    shell: Any
    panel: Any
    scroller: Any
    caret: Any
    view: PopupView
    requested_size: tuple[int, int] | None = None
    resize_retries: int = 0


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


def _request_with_context(
    request: Mapping[str, Any],
    context: AnchorContext,
) -> dict[str, Any]:
    updated = dict(request)
    anchor = dict(request["anchor"])
    anchor["output"] = {
        "x": context.output.x,
        "y": context.output.y,
        "width": context.output.width,
        "height": context.output.height,
    }
    anchor["module"] = {
        "x": context.module.x,
        "y": context.module.y,
        "width": context.module.width,
        "height": context.module.height,
    }
    updated["anchor"] = anchor
    return updated


def _create_application(
    Gtk: Any,
    Gdk: Any,
    Gio: Any,
    GLib: Any,
    Gtk4LayerShell: Any,
    Pango: Any,
    GdkPixbuf: Any,
    GObject: Any,
) -> Any:
    class PopupManager(Gtk.Application):
        def __init__(self) -> None:
            super().__init__(
                application_id="dev.workstation.WaybarPopupManager",
                flags=Gio.ApplicationFlags.NON_UNIQUE,
            )
            self._server = PopupSocketServer()
            self._server_thread: threading.Thread | None = None
            self._sway_thread: threading.Thread | None = None
            self._sway_event_process: Any | None = None
            self._stop_event = threading.Event()
            self._started = False
            self._held = False
            self._startup_error = False
            self._display = None
            self._monitor_model = None
            self._connected_monitors: list[Any] = []
            self._css_provider = None
            self._window = None
            self._surface: PopupSurface | None = None
            self._allocation_watch_window = None
            self._window_had_focus = False
            self._active_content = None
            self._active_context: AnchorContext | None = None
            self._active_usable_area: Rect | None = None
            self._active_signature: tuple[Any, ...] | None = None
            self._active_request: dict[str, Any] | None = None
            self._state_generation = 0
            self._view_generation = 0
            self._reposition_gate = RepositionGate()
            self._popup_lock_fd: int | None = None
            self._view_factories = {
                "diagnostic": self._build_diagnostic_view,
                "bluetooth": self._build_bluetooth_view,
                "audio-output": lambda request, context, notify: self._build_system_view(
                    "build_audio_output_view", request, context, notify
                ),
                "microphone": lambda request, context, notify: self._build_system_view(
                    "build_microphone_view", request, context, notify
                ),
                "brightness": lambda request, context, notify: self._build_system_view(
                    "build_brightness_view", request, context, notify
                ),
                "power-profile": lambda request, context, notify: self._build_system_view(
                    "build_power_profile_view", request, context, notify
                ),
                "timer": lambda request, context, notify: self._build_system_view(
                    "build_timer_view", request, context, notify
                ),
                "calendar": lambda request, context, notify: self._build_system_view(
                    "build_calendar_view", request, context, notify
                ),
                "recording": lambda request, context, notify: self._build_system_view(
                    "build_recording_view", request, context, notify
                ),
                "music": lambda request, context, notify: self._build_system_view(
                    "build_music_view", request, context, notify
                ),
                "network": lambda request, context, notify: self._build_system_view(
                    "build_network_view", request, context, notify
                ),
                "tray": lambda request, context, notify: self._build_tray_view(
                    request, context, notify
                ),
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
                self._monitor_model = self._display.get_monitors()
                self._monitor_model.connect("items-changed", self._on_monitor_items_changed)
                self._connect_monitor_invalidations()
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
            self._sway_thread = threading.Thread(
                target=self._watch_sway,
                name="waybar-popup-sway-events",
                daemon=True,
            )
            self._sway_thread.start()

        def _fail(self, diagnostic: str) -> None:
            self._startup_error = True
            print(f"workstation-waybar-popup-manager: {diagnostic}", file=sys.stderr)
            GLib.idle_add(self.quit)

        def _connect_monitor_invalidations(self) -> None:
            if self._monitor_model is None:
                return
            self._connected_monitors = [
                monitor for monitor in self._connected_monitors if monitor.is_valid()
            ]
            for index in range(self._monitor_model.get_n_items()):
                monitor = self._monitor_model.get_item(index)
                if any(existing is monitor for existing in self._connected_monitors):
                    continue
                try:
                    monitor.connect("invalidate", self._on_monitor_invalidated)
                except (TypeError, RuntimeError):
                    continue
                self._connected_monitors.append(monitor)

        def _on_monitor_items_changed(
            self,
            _model: Any,
            _position: int,
            _removed: int,
            _added: int,
        ) -> None:
            self._connect_monitor_invalidations()
            self._schedule_reposition()

        def _on_monitor_invalidated(self, _monitor: Any, *_args: Any) -> None:
            self._schedule_reposition()

        def _watch_sway(self) -> None:
            while not self._stop_event.is_set():
                try:
                    watch_workspace_geometry(
                        self._stop_event,
                        lambda: GLib.idle_add(self._schedule_reposition),
                        on_process=self._set_sway_event_process,
                    )
                    if self._stop_event.is_set():
                        return
                    diagnostic = "Sway event stream ended"
                except PopupSwayError as error:
                    if self._stop_event.is_set():
                        return
                    diagnostic = str(error)

                print(
                    "workstation-waybar-popup-manager: Sway geometry watcher "
                    f"will retry in 2 seconds: {diagnostic}",
                    file=sys.stderr,
                )
                self._stop_event.wait(2.0)

        def _set_sway_event_process(self, process: Any) -> None:
            self._sway_event_process = process
            if self._stop_event.is_set():
                if process.poll() is None:
                    process.terminate()
                return
            # A reconnect may have missed output/workspace events while the
            # Sway IPC stream was unavailable. Refresh the active popup once
            # the new subscription is established.
            GLib.idle_add(self._schedule_reposition)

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
            context = _context_from_request(request)
            try:
                usable_area = query_workspace_area(
                    context.output_name,
                    context.output,
                    timeout=WORKSPACE_QUERY_TIMEOUT,
                )
            except PopupSwayError as error:
                raise PopupTransportError(str(error)) from error

            pending = PendingRequest(request=request, usable_area=usable_area)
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
                pending.result = self._open_request(
                    pending.request,
                    pending.usable_area,
                )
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
                "blue": os.environ.get("WORKSTATION_THEME_BLUE", "#61AFEF"),
                "green": os.environ.get("WORKSTATION_THEME_GREEN", "#98C379"),
                "red": os.environ.get("WORKSTATION_THEME_RED", "#E06C75"),
                "yellow": os.environ.get("WORKSTATION_THEME_YELLOW", "#E5C07B"),
                "inactive_border": os.environ.get("WORKSTATION_THEME_INACTIVE_BORDER", "#353535"),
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
                .workstation-popup-error {{
                    color: {palette["red"]};
                    font-size: 10px;
                }}
                .workstation-tray-item {{
                    background: transparent;
                    border: 0;
                    border-radius: 0;
                    box-shadow: none;
                    padding: 3px;
                    min-width: 36px;
                    min-height: 36px;
                }}
                .workstation-calendar-today {{
                    background-color: {palette["blue"]};
                    color: {palette["background"]};
                    font-weight: 700;
                    border-radius: 2px;
                }}
                .workstation-popup-panel scrolledwindow {{
                    background-color: transparent;
                    border: none;
                }}
                .workstation-bluetooth-view {{ padding: 8px 12px 10px 12px; }}
                .workstation-bluetooth-header {{
                    padding: 3px 0 10px 0;
                    border-bottom: 1px solid {palette["inactive_border"]};
                }}
                .workstation-bluetooth-title {{ color: {palette["yellow"]}; font-weight: 700; font-size: 14px; }}
                .workstation-bluetooth-subtitle,
                .workstation-bluetooth-section,
                .workstation-bluetooth-empty {{ color: {palette["muted"]}; font-size: 10px; }}
                .workstation-bluetooth-section {{ font-weight: 700; padding: 8px 0 4px 0; }}
                .workstation-bluetooth-row {{ padding: 5px 0; border-bottom: 1px solid {palette["inactive_border"]}; min-height: 64px; }}
                .workstation-bluetooth-icon {{ color: {palette["blue"]}; font-size: 19px; min-width: 30px; }}
                .workstation-bluetooth-name {{ font-weight: 600; }}
                .workstation-bluetooth-state.connected {{ color: {palette["green"]}; }}
                .workstation-bluetooth-state.error,
                .workstation-bluetooth-error {{ color: {palette["red"]}; }}
                .workstation-bluetooth-error {{ padding: 4px 0; font-size: 10px; }}
                .workstation-bluetooth-empty {{ padding: 18px 0; }}
                .workstation-bluetooth-footer {{ padding: 8px 0 0 0; }}
                .workstation-bluetooth-button {{ background: {palette["background"]}; color: {palette["foreground"]}; border: 1px solid {palette["border"]}; border-radius: 0; padding: 3px 8px; min-height: 26px; }}
            """
            self._css_provider = Gtk.CssProvider()
            self._css_provider.load_from_data(css.encode("utf-8"))
            Gtk.StyleContext.add_provider_for_display(
                self._display,
                self._css_provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )

        def _acquire_popup_lock(self) -> bool:
            if self._popup_lock_fd is not None:
                return True
            runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
            path = runtime / "workstation-waybar-popup.lock"
            fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(fd)
                return False
            self._popup_lock_fd = fd
            return True

        def _release_popup_lock(self) -> None:
            fd = self._popup_lock_fd
            self._popup_lock_fd = None
            if fd is None:
                return
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)

        def _find_monitor(self, output_name: str) -> tuple[Any, Rect]:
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

            monitor = matches[0]
            if not monitor.is_valid():
                raise ValueError(f"GDK monitor {output_name!r} has been invalidated")
            geometry = monitor.get_geometry()
            monitor_rect = Rect(
                geometry.x,
                geometry.y,
                geometry.width,
                geometry.height,
            )
            return monitor, monitor_rect

        def _open_request(
            self,
            request: dict[str, Any],
            usable_area: Rect,
        ) -> str:
            result, signature = classify_open_request(self._active_signature, request)
            if same_view_owner(self._active_request, request):
                if (
                    result == "already-open"
                    and self._active_usable_area == usable_area
                ):
                    return result
                try:
                    self._reposition_active_surface(request, usable_area)
                except (ValueError, RuntimeError, OSError):
                    if self._window is not None:
                        self._dismiss_window(self._window)
                    raise
                return result

            view_factory = self._view_factories.get(request["view"])
            if view_factory is None:
                raise ValueError(f"popup view {request['view']!r} is not registered")

            context = _context_from_request(request)
            monitor, monitor_rect = self._find_monitor(context.output_name)
            if monitor_rect != context.output:
                raise ValueError(
                    "Waybar and GDK geometry disagree for "
                    f"{context.output_name}: Waybar={context.output}, GDK={monitor_rect}"
                )
            if not context.output.contains(usable_area):
                raise ValueError("Sway workspace area escaped the invoking output")

            lock_was_owned = self._popup_lock_fd is not None
            if not lock_was_owned and not self._acquire_popup_lock():
                raise ValueError("another Waybar popup currently owns the shared popup lock")

            next_view_generation = self._view_generation + 1
            view: PopupView | None = None
            try:
                view = view_factory(
                    request,
                    context,
                    lambda: self._queue_content_layout(next_view_generation),
                )
                content = view.widget
                placement = self._measure_content(content, context, usable_area)
                new_surface = self._build_window(
                    view, placement, monitor, context, usable_area
                )
            except Exception:
                if view is not None:
                    self._close_view(view)
                if not lock_was_owned:
                    self._release_popup_lock()
                raise

            old_surface = self._surface
            old_window = self._window
            self._surface = new_surface
            self._window = new_surface.window
            self._window_had_focus = False
            self._last_window_size: tuple[int, int] | None = None
            self._active_content = content
            self._active_context = context
            self._active_usable_area = usable_area
            self._active_signature = signature
            self._active_request = _request_with_context(request, context)
            self._state_generation += 1
            self._view_generation = next_view_generation
            self._reposition_gate.reset()
            if old_surface is not None:
                self._close_view(old_surface.view)
            if old_window is not None:
                old_window.close()

            new_surface.window.present()
            GLib.timeout_add(
                INITIAL_FOCUS_CHECK_MS,
                self._record_initial_focus,
                new_surface.window,
            )
            return result

        def _measure_content(
            self,
            content: Any,
            context: AnchorContext,
            usable_area: Rect,
        ) -> Any:
            minimum_width, natural_width, _min_baseline, _nat_baseline = content.measure(
                Gtk.Orientation.HORIZONTAL,
                -1,
            )
            maximum_width = min(PREFERRED_WIDTH, usable_area.width - 16)
            if maximum_width <= 0 or minimum_width > maximum_width:
                raise ValueError(
                    "popup content minimum width exceeds the invoking output's usable area"
                )
            width = max(1, min(maximum_width, max(minimum_width, natural_width)))

            _minimum_height, natural_height, _min_baseline, _nat_baseline = content.measure(
                Gtk.Orientation.VERTICAL,
                width,
            )
            requested_height = max(MIN_WINDOW_HEIGHT - CARET_HEIGHT, natural_height)
            placement = calculate_placement(
                context,
                width,
                requested_height + CARET_HEIGHT,
                usable_area=usable_area,
            )
            if placement.height < MIN_WINDOW_HEIGHT:
                raise ValueError(
                    "not enough vertical space in the invoking output's usable area"
                )
            return placement

        def _reposition_active_surface(
            self,
            request: dict[str, Any],
            usable_area: Rect,
        ) -> None:
            if (
                self._surface is None
                or self._active_content is None
            ):
                raise RuntimeError("there is no active popup view to reposition")

            context = _context_from_request(request)
            monitor, monitor_rect = self._find_monitor(context.output_name)
            if monitor_rect != context.output:
                raise ValueError(
                    "Waybar and GDK geometry disagree for "
                    f"{context.output_name}: Waybar={context.output}, GDK={monitor_rect}"
                )
            if not context.output.contains(usable_area):
                raise ValueError("Sway workspace area escaped the invoking output")

            placement = self._measure_content(
                self._active_content,
                context,
                usable_area,
            )
            # Invalidate any work-area query started against the previous
            # anchor, without invalidating this view's content callback.
            self._state_generation += 1
            self._reposition_gate.reset()
            self._active_context = context
            self._active_usable_area = usable_area
            self._active_signature = request_signature(request)
            self._active_request = _request_with_context(request, context)

            # set_monitor remaps a mapped layer surface when the selected GDK
            # monitor changes. Keep the content widget and its cleanup scope.
            current_monitor = Gtk4LayerShell.get_monitor(self._surface.window)
            if (
                current_monitor is None
                or not current_monitor.is_valid()
                or current_monitor.get_connector() != context.output_name
            ):
                Gtk4LayerShell.set_monitor(self._surface.window, monitor)

            self._apply_surface_placement(self._surface, placement, resize=True)

        def _build_window(
            self,
            view: PopupView,
            placement: Any,
            monitor: Any,
            context: AnchorContext,
            usable_area: Rect,
        ) -> PopupSurface:
            window = Gtk.Window(application=self)
            try:
                return self._configure_window(
                    window,
                    view,
                    placement,
                    monitor,
                    context,
                    usable_area,
                )
            except Exception:
                window.close()
                raise

        def _configure_window(
            self,
            window: Any,
            view: PopupView,
            placement: Any,
            monitor: Any,
            context: AnchorContext,
            usable_area: Rect,
        ) -> PopupSurface:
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
            # Placement already uses Sway's usable workspace rect. A zero zone
            # would ask the compositor to move this manually positioned surface
            # away from exclusive surfaces a second time.
            Gtk4LayerShell.set_exclusive_zone(window, -1)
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
            scroller.set_min_content_height(1)
            scroller.set_max_content_height(max(1, placement.height - CARET_HEIGHT - 2))
            scroller.set_propagate_natural_height(True)
            scroller.set_hexpand(True)
            scroller.set_vexpand(True)
            scroller.set_child(view.widget)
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
            window.connect("map", self._on_window_mapped)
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
            return PopupSurface(
                window=window,
                shell=shell,
                panel=panel,
                scroller=scroller,
                caret=caret,
                view=view,
            )

        def _queue_content_layout(self, generation: int) -> None:
            """Allow a view to request remeasurement after changing its content."""

            GLib.idle_add(self._relayout_active_content, generation)

        def _apply_surface_placement(
            self,
            surface: PopupSurface,
            placement: Any,
            *,
            resize: bool,
        ) -> None:
            if resize:
                surface.requested_size = (placement.width, placement.height)
                surface.resize_retries = 0
                surface.window.set_size_request(placement.width, placement.height)
                surface.window.set_default_size(placement.width, placement.height)
                surface.shell.set_size_request(placement.width, placement.height)
                surface.panel.set_size_request(
                    placement.width,
                    max(1, placement.height - CARET_HEIGHT),
                )
                surface.scroller.set_min_content_height(1)
                surface.scroller.set_max_content_height(
                    max(1, placement.height - CARET_HEIGHT - 2)
                )

            if placement.side == "below":
                if surface.shell.get_first_child() is not surface.caret:
                    surface.shell.remove(surface.caret)
                    surface.shell.prepend(surface.caret)
            elif surface.shell.get_first_child() is surface.caret:
                surface.shell.remove(surface.caret)
                surface.shell.append(surface.caret)

            surface.caret.set_content_width(placement.width)
            surface.caret.set_draw_func(
                lambda _area, cr, _width, _height: self._draw_caret(cr, placement)
            )
            Gtk4LayerShell.set_margin(
                surface.window,
                Gtk4LayerShell.Edge.LEFT,
                placement.x,
            )
            Gtk4LayerShell.set_margin(
                surface.window,
                Gtk4LayerShell.Edge.TOP,
                placement.y,
            )
            if resize:
                surface.window.queue_resize()
                self._last_window_size = None

        def _relayout_active_content(self, generation: int) -> bool:
            if (
                generation != self._view_generation
                or self._surface is None
                or self._active_content is None
                or self._active_context is None
                or self._active_usable_area is None
            ):
                return GLib.SOURCE_REMOVE

            content = self._active_content
            area = self._active_usable_area
            context = self._active_context
            try:
                placement = self._measure_content(content, context, area)
            except (ValueError, RuntimeError) as error:
                print(
                    f"workstation-waybar-popup-manager: cannot relayout popup content: {error}",
                    file=sys.stderr,
                )
                self._dismiss_window(self._surface.window)
                return GLib.SOURCE_REMOVE

            self._apply_surface_placement(self._surface, placement, resize=True)
            return GLib.SOURCE_REMOVE

        def _on_window_mapped(self, window: Any) -> None:
            # Mapping occurs after GTK has run the initial allocation pass.
            # Defer one GLib iteration so the actual toplevel dimensions are
            # available before finalizing Layer Shell margins and caret aim.
            GLib.idle_add(self._correct_allocated_position, window)
            if self._allocation_watch_window is not window:
                self._allocation_watch_window = window
                GLib.timeout_add(100, self._watch_window_allocation, window)

        def _watch_window_allocation(self, window: Any) -> bool:
            if self._window is not window:
                return GLib.SOURCE_REMOVE
            size = (window.get_width(), window.get_height())
            if (
                size[0] > 0
                and size[1] > 0
                and (
                    size != self._last_window_size
                    or (
                        self._surface is not None
                        and self._surface.requested_size is not None
                    )
                )
            ):
                self._correct_allocated_position(window)
            return GLib.SOURCE_CONTINUE

        def _correct_allocated_position(self, window: Any) -> bool:
            if (
                self._window is not window
                or self._active_context is None
                or self._active_usable_area is None
                or self._surface is None
            ):
                return GLib.SOURCE_REMOVE
            context = self._active_context
            usable_area = self._active_usable_area
            caret = self._surface.caret
            width = window.get_width()
            height = window.get_height()
            if width <= 0 or height <= 0:
                return GLib.SOURCE_REMOVE
            try:
                minimum_width, _natural_width, _min_baseline, _nat_baseline = (
                    self._active_content.measure(Gtk.Orientation.HORIZONTAL, -1)
                )
                if width < minimum_width:
                    raise ValueError(
                        "allocated popup width is below the content's minimum width"
                    )
                placement = calculate_placement(
                    context,
                    width,
                    height,
                    usable_area=usable_area,
                )
                if placement.height < MIN_WINDOW_HEIGHT:
                    raise ValueError(
                        "allocated popup cannot satisfy the minimum shell height"
                    )
            except ValueError as error:
                print(
                    f"workstation-waybar-popup-manager: cannot finalize popup geometry: {error}",
                    file=sys.stderr,
                )
                self._dismiss_window(window)
                return GLib.SOURCE_REMOVE

            self._last_window_size = (width, height)
            if self._surface is not None and self._surface.window is window:
                actual_size = (width, height)
                target_size = (placement.width, placement.height)
                if actual_size != target_size:
                    if self._surface.requested_size == target_size:
                        self._surface.resize_retries += 1
                        if self._surface.resize_retries >= 5:
                            print(
                                "workstation-waybar-popup-manager: compositor did not "
                                "apply the constrained popup size",
                                file=sys.stderr,
                            )
                            self._dismiss_window(window)
                        return GLib.SOURCE_REMOVE
                    self._apply_surface_placement(
                        self._surface,
                        placement,
                        resize=True,
                    )
                    return GLib.SOURCE_REMOVE

                self._surface.requested_size = None
                self._surface.resize_retries = 0
                self._apply_surface_placement(
                    self._surface,
                    placement,
                    resize=False,
                )
            else:
                Gtk4LayerShell.set_margin(
                    window,
                    Gtk4LayerShell.Edge.LEFT,
                    placement.x,
                )
                Gtk4LayerShell.set_margin(
                    window,
                    Gtk4LayerShell.Edge.TOP,
                    placement.y,
                )
                caret.set_content_width(width)
                caret.set_draw_func(
                    lambda _area, cr, _width, _height: self._draw_caret(cr, placement)
                )
            return GLib.SOURCE_REMOVE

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

        def _build_bluetooth_view(
            self,
            _request: dict[str, Any],
            _context: AnchorContext,
            notify_content_changed: Any,
        ) -> PopupView:
            from bluetooth_view import build_bluetooth_view

            widget, close_callback = build_bluetooth_view(
                Gtk, GLib, Pango, notify_content_changed
            )
            return PopupView(widget=widget, close_callback=close_callback)

        def _build_system_view(
            self,
            view_name: str,
            _request: dict[str, Any],
            _context: AnchorContext,
            notify_content_changed: Any,
        ) -> PopupView:
            import system_views

            factory = getattr(system_views, view_name, None)
            if not callable(factory):
                raise ValueError(f"system popup view factory {view_name!r} is unavailable")
            widget, close_callback = factory(
                Gtk, GLib, Pango, notify_content_changed
            )
            return PopupView(widget=widget, close_callback=close_callback)

        def _build_tray_view(
            self,
            _request: dict[str, Any],
            _context: AnchorContext,
            notify_content_changed: Any,
        ) -> PopupView:
            from tray_view import build_tray_view

            widget, close_callback = build_tray_view(
                Gtk, Gdk, Gio, GLib, GdkPixbuf, GObject, notify_content_changed,
                _context.output_name,
            )
            return PopupView(widget=widget, close_callback=close_callback)

        def _build_diagnostic_view(
            self,
            request: dict[str, Any],
            context: AnchorContext,
            _notify_content_changed: Any,
        ) -> PopupView:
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
                f"{module.width}×{module.height}"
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
            return PopupView(widget=content)

        def _close_view(self, view: PopupView) -> None:
            try:
                view.close()
            except Exception as error:
                print(
                    f"workstation-waybar-popup-manager: popup view cleanup failed: {error}",
                    file=sys.stderr,
                )

        def _schedule_reposition(self) -> bool:
            if self._active_request is None or self._window is None:
                return GLib.SOURCE_REMOVE
            generation = self._state_generation
            if not self._reposition_gate.begin(generation):
                return GLib.SOURCE_REMOVE

            request = self._active_request
            try:
                context = _context_from_request(request)
                monitor, monitor_rect = self._find_monitor(context.output_name)
                del monitor
                updated_context = rebase_context_to_output(context, monitor_rect)
                updated_request = _request_with_context(request, updated_context)
            except (ValueError, RuntimeError) as error:
                print(
                    f"workstation-waybar-popup-manager: cannot rebase popup anchor: {error}",
                    file=sys.stderr,
                )
                if self._window is not None:
                    self._dismiss_window(self._window)
                return GLib.SOURCE_REMOVE

            worker = threading.Thread(
                target=self._query_reposition_area,
                args=(generation, updated_request, updated_context),
                name="waybar-popup-reposition",
                daemon=True,
            )
            try:
                worker.start()
            except RuntimeError as error:
                repeat = self._reposition_gate.finish(generation)
                print(
                    f"workstation-waybar-popup-manager: cannot start geometry worker: {error}",
                    file=sys.stderr,
                )
                if repeat:
                    GLib.idle_add(self._schedule_reposition)
                return GLib.SOURCE_REMOVE
            return GLib.SOURCE_REMOVE

        def _query_reposition_area(
            self,
            generation: int,
            request: dict[str, Any],
            context: AnchorContext,
        ) -> None:
            try:
                usable_area = query_workspace_area(
                    context.output_name,
                    context.output,
                    timeout=WORKSPACE_QUERY_TIMEOUT,
                )
                error = None
            except PopupSwayError as exception:
                usable_area = None
                error = str(exception)
            GLib.idle_add(
                self._finish_reposition,
                generation,
                request,
                usable_area,
                error,
            )

        def _finish_reposition(
            self,
            generation: int,
            request: dict[str, Any],
            usable_area: Rect | None,
            error: str | None,
        ) -> bool:
            repeat = self._reposition_gate.finish(generation)
            is_current = (
                generation == self._state_generation
                and self._active_request is not None
                and self._window is not None
            )
            if not is_current:
                if repeat:
                    GLib.idle_add(self._schedule_reposition)
                return GLib.SOURCE_REMOVE

            if error is not None or usable_area is None:
                print(
                    "workstation-waybar-popup-manager: cannot refresh popup work area: "
                    f"{error or 'unknown Sway geometry error'}",
                    file=sys.stderr,
                )
                self._dismiss_window(self._window)
                return GLib.SOURCE_REMOVE
            try:
                self._reposition_active_surface(request, usable_area)
            except (ValueError, RuntimeError, OSError) as exception:
                print(
                    f"workstation-waybar-popup-manager: cannot reposition popup: {exception}",
                    file=sys.stderr,
                )
                if self._window is not None:
                    self._dismiss_window(self._window)
                return GLib.SOURCE_REMOVE

            if repeat:
                GLib.idle_add(self._schedule_reposition)
            return GLib.SOURCE_REMOVE

        def _on_close_request(self, window: Any) -> bool:
            if self._window is window:
                surface = self._surface
                self._window = None
                self._surface = None
                self._allocation_watch_window = None
                self._window_had_focus = False
                self._active_content = None
                self._active_context = None
                self._active_usable_area = None
                self._active_signature = None
                self._active_request = None
                self._state_generation += 1
                self._view_generation += 1
                self._reposition_gate.reset()
                if surface is not None:
                    self._close_view(surface.view)
                self._release_popup_lock()
            return False

        def _dismiss_window(self, window: Any) -> None:
            if self._window is window:
                surface = self._surface
                self._window = None
                self._surface = None
                self._allocation_watch_window = None
                self._window_had_focus = False
                self._active_content = None
                self._active_context = None
                self._active_usable_area = None
                self._active_signature = None
                self._active_request = None
                self._state_generation += 1
                self._view_generation += 1
                self._reposition_gate.reset()
                if surface is not None:
                    self._close_view(surface.view)
                self._release_popup_lock()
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
            if self._sway_event_process is not None:
                try:
                    if self._sway_event_process.poll() is None:
                        self._sway_event_process.terminate()
                except OSError:
                    pass
            self._server.close()
            if self._server_thread is not None:
                self._server_thread.join(timeout=0.75)
            if self._sway_thread is not None:
                self._sway_thread.join(timeout=0.75)
            if self._window is not None:
                self._dismiss_window(self._window)
            self._release_popup_lock()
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
        gi.require_version("Pango", "1.0")
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import Gdk, GdkPixbuf, Gio, GLib, GObject, Gtk, Gtk4LayerShell, Pango  # noqa: PLC0415
    except (OSError, ImportError, ValueError) as error:
        print(
            "workstation-waybar-popup-manager: GTK4 Layer Shell bindings unavailable: "
            f"{error}",
            file=sys.stderr,
        )
        return 2

    manager_type = _create_application(
        Gtk, Gdk, Gio, GLib, Gtk4LayerShell, Pango, GdkPixbuf, GObject
    )
    app = manager_type()

    def request_shutdown(_signum: int, _frame: Any) -> None:
        GLib.idle_add(app.quit)

    signal.signal(signal.SIGTERM, request_shutdown)
    signal.signal(signal.SIGINT, request_shutdown)

    app.run([])
    return 1 if app._startup_error else 0


if __name__ == "__main__":
    raise SystemExit(main())
