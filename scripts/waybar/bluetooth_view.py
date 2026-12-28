#!/usr/bin/env python3
"""GTK4 content view for paired Bluetooth devices inside Popup Manager."""

from __future__ import annotations

import subprocess
import threading
from typing import Any, Callable

import bluetooth_control as bluetooth

ROW_HEIGHT = 66
VISIBLE_ROWS = 5
DEVICE_GLYPHS = {
    "computer": "󰍹", "phone": "󰄜", "input-keyboard": "󰌌",
    "input-mouse": "󰍽", "audio-headset": "󰋋", "audio-card": "󰓃",
    "audio-speaker": "󰓃", "audio-headphones": "󰋋", "video-display": "󰍹",
}
GENERIC_DEVICE_GLYPH = "󰂯"


def device_glyph(device_icon: str) -> str:
    return DEVICE_GLYPHS.get((device_icon or "").strip().lower(), GENERIC_DEVICE_GLYPH)


def friendly_error(action: str, error: Exception) -> str:
    message = str(error).lower()
    if "no bluetooth controller" in message or "no default controller" in message:
        return "Bluetooth controller not found"
    if action == "refresh":
        return "Could not read Bluetooth state"
    if action == "connect":
        return "Device is not responding"
    if action == "disconnect":
        return "Could not disconnect device"
    return "Could not change Bluetooth power"


class BluetoothView:
    """GTK content only; the Popup Manager owns its toplevel and geometry."""

    def __init__(self, Gtk: Any, GLib: Any, Pango: Any, notify_content_changed: Callable[[], None]) -> None:
        self.Gtk, self.GLib, self.Pango = Gtk, GLib, Pango
        self.notify_content_changed = notify_content_changed
        self.closed = self.refreshing = self.power_busy = self.updating_switch = False
        self.busy_devices: dict[str, str] = {}
        self.failures: dict[str, str] = {}
        self.state: dict[str, Any] = {"available": False, "powered": False, "devices": []}
        self.refresh_source: int | None = None
        self._build()
        self.refresh_async()
        self.refresh_source = GLib.timeout_add_seconds(5, self._periodic_refresh)

    def _build(self) -> None:
        Gtk = self.Gtk
        self.widget = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.widget.add_css_class("workstation-bluetooth-view")
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        header.add_css_class("workstation-bluetooth-header")
        title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        title = Gtk.Label(label="Bluetooth")
        title.set_xalign(0)
        title.add_css_class("workstation-bluetooth-title")
        self.power_state_label = Gtk.Label(label="Loading…")
        self.power_state_label.set_xalign(0)
        self.power_state_label.add_css_class("workstation-bluetooth-subtitle")
        title_box.append(title)
        title_box.append(self.power_state_label)
        title_box.set_hexpand(True)
        self.power_switch = Gtk.Switch()
        self.power_switch.set_valign(Gtk.Align.CENTER)
        self.power_switch.set_sensitive(False)
        self.power_switch.connect("notify::active", self._on_power_switch)
        header.append(title_box)
        header.append(self.power_switch)
        self.widget.append(header)

        self.error_label = Gtk.Label(label="")
        self.error_label.set_xalign(0)
        self.error_label.set_wrap(True)
        self.error_label.add_css_class("workstation-bluetooth-error")
        self.error_label.set_margin_start(2)
        self.error_label.set_margin_end(2)
        self.error_label.set_visible(False)
        self.widget.append(self.error_label)
        section = Gtk.Label(label="PAIRED DEVICES")
        section.set_xalign(0)
        section.add_css_class("workstation-bluetooth-section")
        self.widget.append(section)

        self.device_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.device_scroller = Gtk.ScrolledWindow()
        self.device_scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.device_scroller.set_has_frame(False)
        self.device_scroller.set_overlay_scrolling(False)
        self.device_scroller.set_min_content_height(ROW_HEIGHT)
        self.device_scroller.set_max_content_height(VISIBLE_ROWS * ROW_HEIGHT)
        self.device_scroller.set_propagate_natural_height(True)
        self.device_scroller.set_child(self.device_list)
        self.widget.append(self.device_scroller)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        footer.add_css_class("workstation-bluetooth-footer")
        manager_button = Gtk.Button(label="Open Bluetooth Manager")
        manager_button.add_css_class("workstation-bluetooth-button")
        manager_button.set_halign(Gtk.Align.END)
        manager_button.connect("clicked", self._open_manager)
        footer.append(manager_button)
        self.widget.append(footer)

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        if self.refresh_source is not None:
            try:
                self.GLib.source_remove(self.refresh_source)
            except (TypeError, RuntimeError):
                pass
            self.refresh_source = None

    def _notify_layout(self) -> None:
        if not self.closed:
            self.notify_content_changed()

    def _deliver_worker_result(self, callback, result, error) -> bool:
        if not self.closed:
            callback(result, error)
        return self.GLib.SOURCE_REMOVE

    def _start_worker(self, name: str, operation: Callable[[], Any], callback) -> None:
        def work() -> None:
            try:
                result, error = operation(), None
            except Exception as exc:
                result, error = None, exc
            if not self.closed:
                self.GLib.idle_add(self._deliver_worker_result, callback, result, error)
        try:
            threading.Thread(target=work, name=name, daemon=True).start()
        except RuntimeError as error:
            callback(None, error)

    def _periodic_refresh(self) -> bool:
        if self.closed:
            return self.GLib.SOURCE_REMOVE
        self.refresh_async()
        return True

    def refresh_async(self) -> None:
        if self.closed or self.refreshing or self.power_busy or self.busy_devices:
            return
        self.refreshing = True
        self._start_worker("bluetooth-view-refresh", bluetooth.safe_snapshot, self._finish_refresh)

    def _finish_refresh(self, result, error) -> None:
        self.refreshing = False
        self._show_error(friendly_error("refresh", error)) if error else self._set_state(result)

    def _set_state(self, state: dict[str, Any]) -> None:
        if self.closed:
            return
        self.state = state
        available = bool(state.get("available"))
        powered = bool(available and state.get("powered"))
        self.updating_switch = True
        self.power_switch.set_active(powered)
        self.power_switch.set_sensitive(available and not self.power_busy)
        self.updating_switch = False
        if not available:
            self.power_state_label.set_text("Unavailable")
            self._show_error(
                state.get("error") or "Bluetooth controller not found",
                notify=False,
            )
        else:
            self.power_state_label.set_text("On" if powered else "Off")
            self._show_error("", notify=False)
            for device in state.get("devices", []):
                if device.get("connected"):
                    self.failures.pop(device["address"], None)
        self._render_devices()
        self._notify_layout()

    def _show_error(self, message: str, *, notify: bool = True) -> None:
        if self.closed:
            return
        self.error_label.set_text(message)
        self.error_label.set_visible(bool(message))
        if notify:
            self._notify_layout()

    def _on_power_switch(self, switch: Any, _property: Any) -> None:
        if self.closed or self.updating_switch or self.power_busy or not self.state.get("available"):
            return
        desired = "on" if switch.get_active() else "off"
        self.power_busy = True
        self.power_state_label.set_text("Turning on…" if desired == "on" else "Turning off…")
        self.power_switch.set_sensitive(False)
        self._notify_layout()
        self._start_worker("bluetooth-view-power", lambda: bluetooth.set_power(desired), self._finish_power_action)

    def _finish_power_action(self, result, error) -> None:
        self.power_busy = False
        if error:
            self.updating_switch = True
            self.power_switch.set_active(bool(self.state.get("available") and self.state.get("powered")))
            self.power_switch.set_sensitive(bool(self.state.get("available")))
            self.updating_switch = False
            self.power_state_label.set_text("On" if self.state.get("powered") else "Off")
            self._show_error(friendly_error("power", error))
        else:
            self._set_state(result)

    def _start_device_action(self, address: str) -> None:
        if self.closed:
            return
        device = next((item for item in self.state.get("devices", []) if item["address"] == address), None)
        if device is None or not self.state.get("available") or not self.state.get("powered") or address in self.busy_devices:
            return
        action = "disconnect" if device.get("connected") else "connect"
        self.busy_devices[address] = action
        self.failures.pop(address, None)
        self._render_devices()
        self._notify_layout()
        self._start_worker(
            f"bluetooth-view-{action}-{address[-5:]}",
            lambda: bluetooth.set_connection(action, address),
            lambda result, error: self._finish_device_action(address, action, result, error),
        )

    def _finish_device_action(self, address: str, action: str, result, error) -> None:
        self.busy_devices.pop(address, None)
        if error:
            self.failures[address] = friendly_error(action, error)
            self._render_devices()
            self._notify_layout()
            self.refresh_async()
        else:
            self.failures.pop(address, None)
            self._set_state(result)

    def _render_devices(self) -> None:
        child = self.device_list.get_first_child()
        while child is not None:
            following = child.get_next_sibling()
            self.device_list.remove(child)
            child = following
        devices = self.state.get("devices", [])
        if not self.state.get("available"):
            self._add_empty_row("Bluetooth controller not found")
        elif not devices:
            self._add_empty_row("No paired devices")
        else:
            for device in devices:
                self._add_device_row(device)

    def _add_empty_row(self, message: str) -> None:
        label = self.Gtk.Label(label=message)
        label.set_xalign(0)
        label.add_css_class("workstation-bluetooth-empty")
        label.set_size_request(-1, ROW_HEIGHT)
        self.device_list.append(label)

    def _add_device_row(self, device: dict[str, Any]) -> None:
        Gtk = self.Gtk
        address = device["address"]
        busy = self.busy_devices.get(address)
        connected = bool(device.get("connected"))
        powered = bool(self.state.get("powered"))
        failure = self.failures.get(address)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        row.add_css_class("workstation-bluetooth-row")
        glyph = Gtk.Label(label=device_glyph(device.get("icon", "")))
        glyph.add_css_class("workstation-bluetooth-icon")
        glyph.set_valign(Gtk.Align.CENTER)
        row.append(glyph)

        details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        details.set_hexpand(True)
        details.set_valign(Gtk.Align.CENTER)
        name = Gtk.Label(label=device.get("name") or address)
        name.set_xalign(0)
        name.set_ellipsize(self.Pango.EllipsizeMode.END)
        name.set_single_line_mode(True)
        name.add_css_class("workstation-bluetooth-name")
        battery = device.get("battery_percent")
        tooltip = address + (f"\nBattery: {battery}%" if isinstance(battery, int) and 0 <= battery <= 100 else "")
        name.set_tooltip_text(tooltip)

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
        state_label.add_css_class("workstation-bluetooth-state")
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
        button.add_css_class("workstation-bluetooth-button")
        button.set_size_request(90, 30)
        button.set_valign(Gtk.Align.CENTER)
        button.set_sensitive(not busy and powered and bool(self.state.get("available")))
        button.connect("clicked", lambda _button, mac=address: self._start_device_action(mac))
        row.append(button)
        row.set_size_request(-1, ROW_HEIGHT)
        self.device_list.append(row)

    def _open_manager(self, *_args: Any) -> None:
        if self.closed:
            return
        try:
            subprocess.Popen(
                ["blueman-manager"], stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError:
            self._show_error("Could not launch Bluetooth Manager")


def build_bluetooth_view(Gtk: Any, GLib: Any, Pango: Any, notify_content_changed: Callable[[], None]):
    view = BluetoothView(Gtk, GLib, Pango, notify_content_changed)
    return view.widget, view.close
