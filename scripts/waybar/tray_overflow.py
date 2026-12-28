#!/usr/bin/env python3
"""GTK Layer Shell overflow for hidden StatusNotifierItems."""

from __future__ import annotations

import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from typing import Any

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell

from nwg_panel.modules.sni_system_tray.host import StatusNotifierHostInterface
from nwg_panel.modules.sni_system_tray.tray import Tray

from tray_state import item_key, load_hidden, save_hidden, save_overflow_count


SETTINGS = {
    "icon-size": 18,
    "root-css-name": "workstation-overflow-tray",
    "inner-css-name": "workstation-overflow-tray-inner",
    "smooth-scrolling-threshold": 0,
    "new-left": False,
    "sort-by-category": False,
    "show-passive-items": True,
}


def selected_output_rect() -> tuple[int, int, int, int] | None:
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    try:
        data = json.loads((runtime / "workstation-waybar/output.json").read_text(encoding="utf-8"))
        rect = data["rect"]
        return tuple(int(rect[key]) for key in ("x", "y", "width", "height"))
    except (OSError, ValueError, TypeError, KeyError):
        return None


class OverflowTray(Tray):
    def __init__(self, hidden: set[str]):
        self.hidden_ids = set(hidden)
        self.on_change = None
        super().__init__(SETTINGS, "bottom")

    def add_item(self, item: Any) -> None:
        if item_key(item.properties, item.service_name) in self.hidden_ids:
            super().add_item(item)
            if self.on_change:
                GLib.idle_add(self.on_change)

    def update_item(self, item: Any, changed_properties: list[str]) -> None:
        key = item_key(item.properties, item.service_name)
        full_name = item.service_name + item.object_path
        if key in self.hidden_ids:
            if full_name not in self.items:
                super().add_item(item)
            else:
                super().update_item(item, changed_properties)
        elif full_name in self.items:
            super().remove_item(item)
        if self.on_change:
            GLib.idle_add(self.on_change)

    def remove_item(self, item: Any) -> None:
        super().remove_item(item)
        if self.on_change:
            GLib.idle_add(self.on_change)

    def refresh_assignments(self, items: list[Any], hidden: set[str]) -> None:
        self.hidden_ids = set(hidden)
        for item in items:
            key = item_key(item.properties, item.service_name)
            full_name = item.service_name + item.object_path
            if key in self.hidden_ids and full_name not in self.items:
                super().add_item(item)
            elif key not in self.hidden_ids and full_name in self.items:
                super().remove_item(item)
        if self.on_change:
            self.on_change()


class TrayPopup:
    def __init__(self) -> None:
        self.hidden = load_hidden()
        self.popup_lock_fd: int | None = None
        self.tray = OverflowTray(self.hidden)
        self.host = StatusNotifierHostInterface(os.getpid() % 100000, [self.tray])
        self.window = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        self.window.set_title("Workstation tray overflow")
        self.window.set_decorated(False)
        self.window.set_resizable(False)
        self.window.set_keep_above(True)
        self.window.connect("focus-out-event", self.on_focus_out)
        GtkLayerShell.init_for_window(self.window)
        GtkLayerShell.set_layer(self.window, GtkLayerShell.Layer.TOP)
        GtkLayerShell.set_anchor(self.window, GtkLayerShell.Edge.BOTTOM, True)
        GtkLayerShell.set_anchor(self.window, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.set_exclusive_zone(self.window, 0)
        GtkLayerShell.set_margin(self.window, GtkLayerShell.Edge.BOTTOM, 28)
        GtkLayerShell.set_margin(self.window, GtkLayerShell.Edge.RIGHT, 8)
        GtkLayerShell.set_keyboard_mode(self.window, GtkLayerShell.KeyboardMode.ON_DEMAND)
        self.set_output_monitor()

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        outer.get_style_context().add_class("workstation-tray-popup")
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        title = Gtk.Label(label="Hidden tray icons")
        title.set_xalign(0)
        header.pack_start(title, True, True, 4)
        manage = Gtk.Button.new_with_label("Manage")
        manage.connect("clicked", self.show_manager)
        header.pack_start(manage, False, False, 0)
        close = Gtk.Button.new_with_label("×")
        close.connect("clicked", lambda *_: self.hide_popup())
        header.pack_start(close, False, False, 0)
        outer.pack_start(header, False, False, 2)
        outer.pack_start(self.tray, False, False, 2)
        self.window.add(outer)
        self.tray.on_change = self.update_visibility

        css = Gtk.CssProvider()
        css.load_from_data(b"""
            .workstation-tray-popup {
                background: #21252B;
                color: #ABB2BF;
                border: 1px solid #888888;
                padding: 6px;
            }
            .workstation-tray-popup button {
                background: #282C34;
                color: #ABB2BF;
                border: 1px solid #353B45;
                border-radius: 0;
                padding: 2px 6px;
                min-height: 18px;
            }
            #workstation-overflow-tray-inner { padding: 2px; }
        """)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self.window.show_all()
        self.window.hide()
        self.update_visibility()

        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, self.toggle_popup)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGWINCH, self.hide_popup)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR2, self.show_manager)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, self.stop)

    def acquire_popup_lock(self) -> bool:
        runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
        path = runtime / "workstation-waybar-popup.lock"
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(fd)
            return False
        self.popup_lock_fd = fd
        return True

    def release_popup_lock(self) -> None:
        fd = self.popup_lock_fd
        self.popup_lock_fd = None
        if fd is not None:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def stop(self) -> bool:
        self.hide_popup()
        Gtk.main_quit()
        return False

    def set_output_monitor(self) -> None:
        wanted = selected_output_rect()
        display = Gdk.Display.get_default()
        if wanted is None or display is None:
            return
        for index in range(display.get_n_monitors()):
            monitor = display.get_monitor(index)
            rect = monitor.get_geometry()
            actual = (rect.x, rect.y, rect.width, rect.height)
            if actual == wanted:
                GtkLayerShell.set_monitor(self.window, monitor)
                return

    def update_visibility(self) -> None:
        hidden_count = len(self.tray.items)
        self.window.set_title(
            "Workstation tray overflow" if hidden_count else "Workstation tray overflow (empty)"
        )
        try:
            save_overflow_count(hidden_count)
        except OSError as error:
            print(f"workstation tray: could not update overflow count: {error}", file=sys.stderr)
        # Keep the popup available even when empty: its Manage button is the
        # only way to move a currently visible icon into the overflow area.

    def toggle_popup(self) -> bool:
        if self.window.get_visible():
            self.hide_popup()
        else:
            if not self.acquire_popup_lock():
                return True
            self.window.show_all()
            self.window.present()
            self.update_visibility()
        return True

    def hide_popup(self) -> bool:
        if self.window.get_visible():
            self.window.hide()
        self.release_popup_lock()
        return True

    def on_focus_out(self, *_args) -> bool:
        GLib.idle_add(self.hide_popup)
        return False

    def show_manager(self, *_args) -> bool:
        items = list(getattr(self.host, "_statusNotifierItems", []))
        items.sort(key=lambda item: (
            str(item.properties.get("Title", "")).casefold(),
            item.service_name,
        ))
        dialog = Gtk.Dialog(
            title="Manage tray icons",
            parent=self.window if self.window.get_visible() else None,
            flags=Gtk.DialogFlags.MODAL,
        )
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Apply", Gtk.ResponseType.APPLY)
        dialog.set_default_size(460, 480)
        content = dialog.get_content_area()
        note = Gtk.Label(label="Checked icons are placed in the overflow popup.")
        note.set_xalign(0)
        note.set_line_wrap(True)
        content.pack_start(note, False, False, 8)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        listing = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        checks: list[tuple[str, Gtk.CheckButton]] = []
        for item in items:
            props = item.properties
            key = item_key(props, item.service_name)
            label = str(props.get("Title") or props.get("Id") or item.service_name)
            detail = str(props.get("Id") or item.service_name)
            check = Gtk.CheckButton(label=f"{label}  —  {detail}")
            check.set_active(key in self.hidden)
            listing.pack_start(check, False, False, 2)
            checks.append((key, check))
        if not checks:
            empty = Gtk.Label(label="No registered tray icons.")
            empty.set_xalign(0)
            listing.pack_start(empty, False, False, 4)
        scroll.add(listing)
        content.pack_start(scroll, True, True, 4)
        dialog.show_all()
        response = dialog.run()
        if response == Gtk.ResponseType.APPLY:
            updated = set(self.hidden)
            registered_keys = {key for key, _check in checks}
            updated.difference_update(registered_keys)
            updated.update(key for key, check in checks if check.get_active())
            self.hidden = updated
            save_hidden(updated)
            self.tray.refresh_assignments(items, updated)
            subprocess.Popen(
                ["systemctl", "--user", "restart", "workstation-waybar.service"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        dialog.destroy()
        return True


def main() -> int:
    popup = TrayPopup()
    try:
        Gtk.main()
    finally:
        try:
            save_overflow_count(0)
        except OSError as error:
            print(f"workstation tray: could not clear overflow count: {error}", file=sys.stderr)
        finally:
            popup.release_popup_lock()
        popup.window.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
