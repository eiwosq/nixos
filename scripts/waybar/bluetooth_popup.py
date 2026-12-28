#!/usr/bin/env python3
"""GTK4 Layer Shell quick panel for previously paired Bluetooth devices."""

from __future__ import annotations

import ctypes
import fcntl
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
from typing import Any

from popup_geometry import calculate_placement, context_from_env

LOCK_NAME = "workstation-waybar-popup.lock"
POPUP_WIDTH = 370
CARET_HEIGHT = 10
FIXED_HEIGHT = 154
ROW_HEIGHT = 66
VISIBLE_ROWS = 5
DEVICE_GLYPHS = {
    "computer": "󰍹",
    "phone": "󰄜",
    "input-keyboard": "󰌌",
    "input-mouse": "󰍽",
    "audio-headset": "󰋋",
    "audio-card": "󰓃",
    "audio-speaker": "󰓃",
    "audio-headphones": "󰋋",
    "video-display": "󰍹",
}
GENERIC_DEVICE_GLYPH = "󰂯"


def color(name: str, fallback: str) -> str:
    value = os.environ.get(f"WORKSTATION_THEME_{name.upper()}", fallback)
    return value if re.fullmatch(r"#[0-9A-Fa-f]{6}", value) else fallback


def acquire_popup_lock() -> int | None:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime:
        raise RuntimeError("XDG_RUNTIME_DIR is not set")
    path = Path(runtime) / LOCK_NAME
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
    for attempt in range(20):
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            if attempt == 19:
                os.close(fd)
                return None
            time.sleep(0.05)
    os.ftruncate(fd, 0)
    os.write(fd, f"{os.getpid()}\n".encode())
    os.fsync(fd)
    return fd


def device_glyph(device_icon: str) -> str:
    return DEVICE_GLYPHS.get((device_icon or "").strip().lower(), GENERIC_DEVICE_GLYPH)


def friendly_error(action: str, error: Exception) -> str:
    message = str(error).lower()
    if "no bluetooth controller" in message or "no default controller" in message:
        return "Bluetooth controller not found"
    if action == "connect":
        return "Device is not responding"
    if action == "disconnect":
        return "Could not disconnect device"
    return "Could not change Bluetooth power"


def load_gtk():
    # The Layer Shell typelib expects its shared library to be loaded first.
    ctypes.CDLL("libgtk4-layer-shell.so", mode=ctypes.RTLD_GLOBAL)
    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    gi.require_version("Pango", "1.0")
    gi.require_version("Gtk4LayerShell", "1.0")
    from gi.repository import Gdk, Gio, GLib, Gtk, Pango, Gtk4LayerShell

    return Gdk, Gio, GLib, Gtk, Pango, Gtk4LayerShell


def main() -> int:
    try:
        context = context_from_env()
    except (ValueError, AssertionError) as error:
        print(f"workstation-bluetooth-popup: {error}", file=sys.stderr)
        return 2
    if not os.environ.get("WAYLAND_DISPLAY"):
        print("workstation-bluetooth-popup: run inside a Wayland session", file=sys.stderr)
        return 2

    try:
        lock_fd = acquire_popup_lock()
    except OSError as error:
        print(f"workstation-bluetooth-popup: cannot acquire popup lock: {error}", file=sys.stderr)
        return 2
    if lock_fd is None:
        # The panel is already open; do not create a duplicate layer surface.
        return 0

    try:
        Gdk, Gio, GLib, Gtk, Pango, Gtk4LayerShell = load_gtk()
    except (OSError, ImportError, ValueError) as error:
        os.close(lock_fd)
        print(f"workstation-bluetooth-popup: GTK4 Layer Shell unavailable: {error}", file=sys.stderr)
        return 2

    import bluetooth_control as bluetooth

    class BluetoothPopup(Gtk.Application):
        def __init__(self) -> None:
            super().__init__(
                application_id="org.workstation.BluetoothPopup",
                flags=Gio.ApplicationFlags.NON_UNIQUE,
            )
            self.window = None
            self.context = context
            self.state: dict[str, Any] = {
                "available": False, "powered": False, "devices": [],
                "error": "Loading Bluetooth state…",
            }
            self.failures: dict[str, str] = {}
            self.busy_devices: dict[str, str] = {}
            self.power_busy = False
            self.refreshing = False
            self.updating_switch = False
            self.had_focus = False
            self.error_label = None
            self.power_switch = None
            self.power_state_label = None
            self.device_list = None
            self.scroller = None
            self.card = None
            self.root = None
            self.caret = None
            self.placement = None

        def do_activate(self) -> None:
            display = Gdk.Display.get_default()
            if display is None:
                print("workstation-bluetooth-popup: no GDK display", file=sys.stderr)
                self.quit()
                return
            monitors = display.get_monitors()
            matches, connectors = [], []
            for index in range(monitors.get_n_items()):
                monitor = monitors.get_item(index)
                connector = monitor.get_connector()
                connectors.append(connector)
                if connector == self.context.output_name:
                    matches.append(monitor)
            if len(matches) != 1:
                print(
                    "workstation-bluetooth-popup: expected exactly one monitor matching "
                    f"{self.context.output_name!r}; found {len(matches)}, connectors={connectors!r}",
                    file=sys.stderr,
                )
                self.quit()
                return
            if not Gtk4LayerShell.is_supported():
                print("workstation-bluetooth-popup: compositor does not support wlr-layer-shell", file=sys.stderr)
                self.quit()
                return
            self.install_css(display)
            self.build_window(matches[0])
            self.refresh_async()
            GLib.timeout_add_seconds(5, self.periodic_refresh)

        def install_css(self, display) -> None:
            css = Gtk.CssProvider()
            css_text = f"""
                window.bluetooth-popup-window {{ background: transparent; }}
                .bluetooth-popup-card {{
                    background: {color("panel", "#21252B")};
                    color: {color("foreground", "#ABB2BF")};
                    border: 1px solid {color("muted", "#5C6370")};
                }}
                .bluetooth-popup-header {{
                    background: {color("background", "#282C34")};
                    padding: 10px 12px;
                    border-bottom: 1px solid {color("inactive_border", "#353535")};
                }}
                .bluetooth-popup-title {{
                    color: {color("foreground", "#ABB2BF")};
                    font-weight: 700;
                    font-size: 13px;
                }}
                .bluetooth-popup-subtitle, .bluetooth-popup-section {{
                    color: {color("muted", "#5C6370")};
                    font-size: 10px;
                }}
                .bluetooth-popup-section {{
                    font-weight: 700;
                    padding: 8px 12px 4px 12px;
                }}
                .bluetooth-device-row {{
                    padding: 5px 10px;
                    border-bottom: 1px solid {color("inactive_border", "#353535")};
                    min-height: 64px;
                }}
                .bluetooth-device-icon {{
                    color: {color("blue", "#61AFEF")};
                    font-size: 19px;
                    min-width: 30px;
                }}
                .bluetooth-device-name {{
                    color: {color("foreground", "#ABB2BF")};
                    font-weight: 600;
                }}
                .bluetooth-device-state, .bluetooth-popup-empty {{
                    color: {color("muted", "#5C6370")};
                    font-size: 10px;
                }}
                .bluetooth-device-state.connected {{ color: {color("green", "#98C379")}; }}
                .bluetooth-device-state.error, .bluetooth-popup-error {{
                    color: {color("red", "#E06C75")};
                }}
                .bluetooth-popup-card button {{
                    background: {color("background", "#282C34")};
                    color: {color("foreground", "#ABB2BF")};
                    border: 1px solid {color("muted", "#5C6370")};
                    border-radius: 0;
                    padding: 3px 8px;
                    min-height: 26px;
                }}
                .bluetooth-popup-footer {{
                    padding: 8px 12px 10px 12px;
                    border-top: 1px solid {color("inactive_border", "#353535")};
                }}
                .bluetooth-popup-empty {{ padding: 18px 12px; }}
            """
            css.load_from_data(css_text.encode("utf-8"))
            Gtk.StyleContext.add_provider_for_display(
                display, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

        def build_window(self, monitor) -> None:
            self.window = Gtk.Window(application=self)
            self.window.set_title("Bluetooth")
            self.window.set_decorated(False)
            self.window.set_resizable(False)
            self.window.add_css_class("bluetooth-popup-window")

            Gtk4LayerShell.init_for_window(self.window)
            Gtk4LayerShell.set_namespace(self.window, "workstation-bluetooth-popup")
            Gtk4LayerShell.set_layer(self.window, Gtk4LayerShell.Layer.TOP)
            Gtk4LayerShell.set_monitor(self.window, monitor)
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.TOP, True)
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.LEFT, True)
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.RIGHT, False)
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.BOTTOM, False)
            Gtk4LayerShell.set_exclusive_zone(self.window, 0)
            Gtk4LayerShell.set_keyboard_mode(
                self.window, Gtk4LayerShell.KeyboardMode.ON_DEMAND
            )

            self.root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            self.card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            self.card.add_css_class("bluetooth-popup-card")

            header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            header.add_css_class("bluetooth-popup-header")
            title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            title = Gtk.Label(label="Bluetooth")
            title.set_xalign(0)
            title.add_css_class("bluetooth-popup-title")
            self.power_state_label = Gtk.Label(label="Loading…")
            self.power_state_label.set_xalign(0)
            self.power_state_label.add_css_class("bluetooth-popup-subtitle")
            title_box.append(title)
            title_box.append(self.power_state_label)
            title_box.set_hexpand(True)
            self.power_switch = Gtk.Switch()
            self.power_switch.set_valign(Gtk.Align.CENTER)
            self.power_switch.set_sensitive(False)
            self.power_switch.connect("notify::active", self.on_power_switch)
            header.append(title_box)
            header.append(self.power_switch)
            self.card.append(header)

            self.error_label = Gtk.Label(label="")
            self.error_label.set_xalign(0)
            self.error_label.set_wrap(True)
            self.error_label.set_size_request(-1, 30)
            self.error_label.add_css_class("bluetooth-popup-error")
            self.error_label.set_margin_start(12)
            self.error_label.set_margin_end(12)
            self.error_label.set_visible(False)
            self.card.append(self.error_label)

            section = Gtk.Label(label="PAIRED DEVICES")
            section.set_xalign(0)
            section.add_css_class("bluetooth-popup-section")
            self.card.append(section)

            self.device_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            self.scroller = Gtk.ScrolledWindow()
            self.scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            self.scroller.set_has_frame(False)
            self.scroller.set_overlay_scrolling(False)
            self.scroller.set_child(self.device_list)
            self.card.append(self.scroller)

            footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
            footer.add_css_class("bluetooth-popup-footer")
            manager = Gtk.Button(label="Open Bluetooth Manager")
            manager.set_halign(Gtk.Align.END)
            manager.connect("clicked", self.open_manager)
            footer.append(manager)
            self.card.append(footer)

            self.caret = Gtk.DrawingArea()
            self.caret.set_content_width(POPUP_WIDTH)
            self.caret.set_content_height(CARET_HEIGHT)
            self.caret.set_draw_func(self.draw_caret)
            self.root.append(self.card)
            self.root.append(self.caret)
            self.window.set_child(self.root)
            self.window.set_default_size(POPUP_WIDTH, 230)
            self.window.connect("notify::is-active", self.on_active_changed)
            self.window.connect("close-request", self.on_close_request)

            keys = Gtk.EventControllerKey()
            keys.connect("key-pressed", self.on_key_pressed)
            self.window.add_controller(keys)
            self.apply_layout()
            self.window.present()
            GLib.timeout_add(250, self.check_initial_focus)

        def desired_list_height(self) -> int:
            count = len(self.state.get("devices", []))
            return min(max(count, 1), VISIBLE_ROWS) * ROW_HEIGHT

        def apply_layout(self) -> None:
            error_height = 30 if self.error_label.get_visible() else 0
            fixed_height = FIXED_HEIGHT + error_height
            try:
                self.placement = calculate_placement(
                    self.context, POPUP_WIDTH,
                    fixed_height + CARET_HEIGHT + self.desired_list_height(),
                    gap=6, margin=8,
                )
            except (ValueError, AssertionError) as error:
                self.show_error(str(error))
                return
            if self.placement.side == "below":
                self.root.remove(self.caret)
                self.root.prepend(self.caret)
            else:
                self.root.remove(self.caret)
                self.root.append(self.caret)
            list_height = max(
                48,
                min(self.desired_list_height(), self.placement.height - fixed_height - CARET_HEIGHT),
            )
            self.scroller.set_min_content_height(list_height)
            self.scroller.set_max_content_height(list_height)
            self.window.set_size_request(self.placement.width, self.placement.height)
            self.window.set_default_size(self.placement.width, self.placement.height)
            Gtk4LayerShell.set_margin(self.window, Gtk4LayerShell.Edge.LEFT, self.placement.x)
            Gtk4LayerShell.set_margin(self.window, Gtk4LayerShell.Edge.TOP, self.placement.y)
            self.window.queue_resize()

        def draw_caret(self, _area, cr, _width, _height) -> None:
            if self.placement is None:
                return
            center = self.placement.caret_x
            if self.placement.side == "above":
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

        def on_power_switch(self, switch, _property) -> None:
            if self.updating_switch or self.power_busy or not self.state.get("available"):
                return
            desired = "on" if switch.get_active() else "off"
            self.power_busy = True
            self.error_label.set_visible(False)
            self.power_state_label.set_text("Turning on…" if desired == "on" else "Turning off…")
            self.power_switch.set_sensitive(False)
            def work():
                try:
                    result, error = bluetooth.set_power(desired), None
                except Exception as exc:
                    result, error = None, exc
                GLib.idle_add(self.finish_power_action, result, error)
            threading.Thread(target=work, name="bluetooth-power", daemon=True).start()

        def finish_power_action(self, result, error) -> bool:
            self.power_busy = False
            if error is not None:
                self.updating_switch = True
                self.power_switch.set_active(
                    bool(self.state.get("available") and self.state.get("powered"))
                )
                self.power_switch.set_sensitive(bool(self.state.get("available")))
                self.updating_switch = False
                self.power_state_label.set_text(
                    "On" if self.state.get("powered") else "Off"
                )
                self.show_error(friendly_error("power", error))
                self.apply_layout()
                return False
            self.error_label.set_visible(False)
            self.set_state(result)
            return False

        def start_device_action(self, address: str) -> None:
            device = next(
                (item for item in self.state.get("devices", []) if item["address"] == address),
                None,
            )
            if device is None or not self.state.get("available") or not self.state.get("powered"):
                return
            if address in self.busy_devices:
                return
            action = "disconnect" if device.get("connected") else "connect"
            self.busy_devices[address] = action
            self.failures.pop(address, None)
            self.render_devices()
            self.apply_layout()
            def work():
                try:
                    result, error = bluetooth.set_connection(action, address), None
                except Exception as exc:
                    result, error = None, exc
                GLib.idle_add(self.finish_device_action, address, action, result, error)
            threading.Thread(
                target=work, name=f"bluetooth-{action}-{address[-5:]}", daemon=True
            ).start()

        def finish_device_action(self, address, action, result, error) -> bool:
            self.busy_devices.pop(address, None)
            if error is not None:
                self.failures[address] = friendly_error(action, error)
                self.render_devices()
                self.apply_layout()
                self.refresh_async()
                return False
            self.failures.pop(address, None)
            self.set_state(result)
            return False

        def refresh_async(self) -> None:
            if self.refreshing or self.power_busy or self.busy_devices:
                return
            self.refreshing = True
            def work():
                result = bluetooth.safe_snapshot()
                GLib.idle_add(self.finish_refresh, result)
            threading.Thread(target=work, name="bluetooth-refresh", daemon=True).start()

        def finish_refresh(self, result) -> bool:
            self.refreshing = False
            self.set_state(result)
            return False

        def set_state(self, state: dict[str, Any]) -> None:
            self.state = state
            self.updating_switch = True
            self.power_switch.set_active(bool(state.get("available") and state.get("powered")))
            self.power_switch.set_sensitive(bool(state.get("available")) and not self.power_busy)
            self.updating_switch = False
            if not state.get("available"):
                self.power_state_label.set_text("Unavailable")
                self.show_error("Bluetooth controller not found")
            else:
                self.power_state_label.set_text("On" if state.get("powered") else "Off")
                self.error_label.set_visible(False)
                for device in state.get("devices", []):
                    if device.get("connected"):
                        self.failures.pop(device["address"], None)
            self.render_devices()
            self.apply_layout()

        def render_devices(self) -> None:
            child = self.device_list.get_first_child()
            while child is not None:
                next_child = child.get_next_sibling()
                self.device_list.remove(child)
                child = next_child
            devices = self.state.get("devices", [])
            if not self.state.get("available"):
                self.add_empty_row("Bluetooth controller not found")
                return
            if not devices:
                self.add_empty_row("No paired devices")
                return
            for device in devices:
                self.add_device_row(device)

        def add_empty_row(self, message: str) -> None:
            label = Gtk.Label(label=message)
            label.set_xalign(0)
            label.add_css_class("bluetooth-popup-empty")
            self.device_list.append(label)

        def add_device_row(self, device: dict[str, Any]) -> None:
            address = device["address"]
            busy = self.busy_devices.get(address)
            connected = bool(device.get("connected"))
            powered = bool(self.state.get("powered"))
            failure = self.failures.get(address)
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row.add_css_class("bluetooth-device-row")

            glyph = Gtk.Label(label=device_glyph(device.get("icon", "")))
            glyph.add_css_class("bluetooth-device-icon")
            glyph.set_valign(Gtk.Align.CENTER)
            row.append(glyph)

            details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            details.set_hexpand(True)
            details.set_valign(Gtk.Align.CENTER)
            name = Gtk.Label(label=device.get("name") or address)
            name.set_xalign(0)
            name.set_ellipsize(Pango.EllipsizeMode.END)
            name.set_single_line_mode(True)
            name.add_css_class("bluetooth-device-name")
            name.set_tooltip_text(address)

            if busy == "connect":
                state_text = "Connecting…"
            elif busy == "disconnect":
                state_text = "Disconnecting…"
            elif failure:
                state_text = failure
            elif connected:
                state_text = "Connected"
            elif not powered:
                state_text = "Bluetooth is off"
            else:
                state_text = "Paired"

            state_label = Gtk.Label(label=state_text)
            state_label.set_xalign(0)
            state_label.set_wrap(True)
            state_label.set_size_request(-1, 32)
            state_label.add_css_class("bluetooth-device-state")
            if connected:
                state_label.add_css_class("connected")
            if failure:
                state_label.add_css_class("error")
            details.append(name)
            details.append(state_label)
            row.append(details)

            if busy:
                spinner = Gtk.Spinner()
                spinner.start()
                spinner.set_size_request(18, 18)
                spinner.set_valign(Gtk.Align.CENTER)
                row.append(spinner)
            button = Gtk.Button(label="Disconnect" if connected else "Connect")
            button.set_size_request(90, 30)
            button.set_valign(Gtk.Align.CENTER)
            button.set_sensitive(
                not busy and powered and bool(self.state.get("available"))
            )
            button.connect("clicked", lambda _button, mac=address: self.start_device_action(mac))
            row.append(button)
            row.set_size_request(-1, ROW_HEIGHT)
            self.device_list.append(row)

        def show_error(self, message: str) -> None:
            if self.error_label is None:
                return
            self.error_label.set_text(message)
            self.error_label.set_visible(bool(message))
            self.error_label.add_css_class("bluetooth-popup-error")

        def open_manager(self, *_args) -> None:
            try:
                subprocess.Popen(
                    ["blueman-manager"], stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
            except OSError:
                self.show_error("Could not launch Bluetooth Manager")
                self.apply_layout()
                return
            self.close_popup()

        def periodic_refresh(self) -> bool:
            if self.window is None:
                return False
            if self.window.get_visible():
                self.refresh_async()
            return True

        def on_key_pressed(self, _controller, keyval, _keycode, _state) -> bool:
            if keyval == Gdk.KEY_Escape:
                self.close_popup()
                return True
            return False

        def on_active_changed(self, *_args) -> None:
            try:
                active = bool(self.window.get_property("is-active"))
            except (TypeError, AttributeError):
                return
            if active:
                self.had_focus = True
            elif self.had_focus:
                GLib.timeout_add(180, self.close_if_unfocused)

        def check_initial_focus(self) -> bool:
            if self.window is not None and self.window.get_property("is-active"):
                self.had_focus = True
            return False

        def close_if_unfocused(self) -> bool:
            if self.window is not None and self.had_focus and not self.window.get_property("is-active"):
                self.close_popup()
            return False

        def on_close_request(self, *_args) -> bool:
            self.quit()
            return False

        def close_popup(self) -> None:
            if self.window is not None:
                self.window.close()
            self.quit()

    app = BluetoothPopup()
    try:
        return app.run([])
    finally:
        os.close(lock_fd)


if __name__ == "__main__":
    raise SystemExit(main())
