"""GTK4 view for hidden StatusNotifierItems."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import threading
from typing import Any

import tray_state
from tray_sni import DBUSMENU_IFACE, StatusNotifierHost, TrayItem
from tray_menu import fetch_menu_layout, is_menu_update_signal, send_menu_event


class TrayView:
    def __init__(self, Gtk, Gdk, Gio, GLib, GdkPixbuf, GObject, notify_content_changed, output_name=""):
        self.Gtk = Gtk
        self.Gdk = Gdk
        self.Gio = Gio
        self.GLib = GLib
        self.GdkPixbuf = GdkPixbuf
        self.GObject = GObject
        self.notify_content_changed = notify_content_changed
        self.closed = False
        self.output_name = output_name
        self.menu_generation = 0
        self.popovers = []
        self.active_menu_item = None
        self.active_menu_anchor = None
        self.active_menu_popover = None
        self.menu_subscriptions = []
        self.menu_refresh_timeout = 0
        self.root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.root.set_margin_start(12)
        self.root.set_margin_end(12)
        self.root.set_margin_top(10)
        self.root.set_margin_bottom(10)
        hide_target = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.MOVE)
        hide_target.connect("drop", self.on_hide_drop)
        self.root.add_controller(hide_target)
        self.items_grid = Gtk.Grid()
        self.items_grid.set_row_spacing(7)
        self.items_grid.set_column_spacing(7)
        self.root.append(self.items_grid)
        self.message = Gtk.Label(label="")
        self.message.add_css_class("workstation-popup-muted")
        self.message.set_wrap(True)
        self.root.append(self.message)
        self.show_drop = Gtk.Button()
        image = Gtk.Image.new_from_icon_name("view-restore-symbolic")
        image.set_pixel_size(18)
        self.show_drop.set_child(image)
        self.show_drop.set_tooltip_text("Drop an icon here to return it to the visible tray")
        self.show_drop.set_halign(Gtk.Align.CENTER)
        self.show_drop.set_visible(False)
        show_target = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.MOVE)
        show_target.connect("drop", self.on_show_drop)
        self.show_drop.add_controller(show_target)
        self.root.append(self.show_drop)
        self.host = StatusNotifierHost(Gio, GLib, self.schedule_render)
        self.render()

    def schedule_render(self) -> None:
        if not self.closed:
            self.GLib.idle_add(self.render)

    def hidden_items(self) -> list[TrayItem]:
        hidden = tray_state.load_hidden() | tray_state.load_auto_hidden(self.output_name)
        order = tray_state.load_order()
        rank = {key: index for index, key in enumerate(order)}
        items = [
            item for item in self.host.items.values()
            if item.key in hidden and item.status != "Passive"
        ]
        items.sort(key=lambda item: (rank.get(item.key, len(rank)), item.title.casefold()))
        return items

    def render(self) -> bool:
        if self.closed:
            return self.GLib.SOURCE_REMOVE
        self.close_active_menu()
        while child := self.items_grid.get_first_child():
            self.items_grid.remove(child)
        all_items = list(self.host.items.values())
        hidden = self.hidden_items()
        tray_state.save_overflow_count(len(hidden))
        self.show_drop.set_visible(bool(hidden))
        self.message.set_visible(not hidden)
        self.message.set_text(
            "No tray icons are currently registered."
            if not all_items
            else ("All tray icons are already visible." if not hidden else "")
        )
        for index, item in enumerate(hidden):
            button = self.make_item_button(item)
            self.items_grid.attach(button, index % 5, index // 5, 1, 1)
        self.notify_content_changed()
        return self.GLib.SOURCE_REMOVE

    def make_item_button(self, item: TrayItem):
        button = self.Gtk.Button()
        button.add_css_class("workstation-tray-item")
        button.set_size_request(36, 36)
        button.set_tooltip_text(item.tooltip or item.title)
        button.set_child(self.make_icon(item))
        button.connect("clicked", self.on_activate, item)

        click = self.Gtk.GestureClick.new()
        click.set_button(0)
        click.connect("pressed", self.on_aux_click, item)
        button.add_controller(click)

        scroll = self.Gtk.EventControllerScroll.new(
            self.Gtk.EventControllerScrollFlags.BOTH_AXES
        )
        scroll.connect("scroll", self.on_scroll, item)
        button.add_controller(scroll)

        source = self.Gtk.DragSource.new()
        source.set_actions(self.Gdk.DragAction.MOVE)
        source.connect("prepare", self.on_drag_prepare, item)
        button.add_controller(source)

        target = self.Gtk.DropTarget.new(self.GObject.TYPE_STRING, self.Gdk.DragAction.MOVE)
        target.connect("drop", self.on_item_drop, item)
        button.add_controller(target)
        return button

    def make_icon(self, item: TrayItem):
        attention = item.status == "NeedsAttention"
        pixmaps = (
            item.properties.get("AttentionIconPixmap")
            if attention else None
        ) or item.properties.get("IconPixmap")
        if isinstance(pixmaps, (tuple, list)):
            candidates = []
            for entry in pixmaps[:32]:
                if not isinstance(entry, (tuple, list)) or len(entry) != 3:
                    continue
                width, height, raw = entry
                if (
                    isinstance(width, bool) or isinstance(height, bool)
                    or not isinstance(width, int) or not isinstance(height, int)
                    or not 1 <= width <= 512 or not 1 <= height <= 512
                ):
                    continue
                if isinstance(raw, (tuple, list)) and all(
                    isinstance(channel, int) and 0 <= channel <= 255
                    for channel in raw
                ):
                    raw = bytes(raw)
                if not isinstance(raw, (bytes, bytearray)) or len(raw) != width * height * 4:
                    continue
                if len(raw) > 4 * 1024 * 1024:
                    continue
                candidates.append((width, height, bytes(raw)))
            if candidates:
                width, height, argb = min(
                    candidates, key=lambda value: abs(max(value[0], value[1]) - 24)
                )
                rgba = bytearray(len(argb))
                for offset in range(0, len(argb), 4):
                    alpha, red, green, blue = argb[offset:offset + 4]
                    rgba[offset:offset + 4] = bytes((red, green, blue, alpha))
                try:
                    pixels = self.GLib.Bytes.new(bytes(rgba))
                    pixbuf = self.GdkPixbuf.Pixbuf.new_from_bytes(
                        pixels,
                        self.GdkPixbuf.Colorspace.RGB,
                        True,
                        8,
                        width,
                        height,
                        width * 4,
                    )
                    image = self.Gtk.Image.new_from_pixbuf(pixbuf)
                    image.set_pixel_size(24)
                    return image
                except Exception:
                    pass

        icon_name = (
            item.properties.get("AttentionIconName")
            if attention else None
        ) or item.properties.get("IconName")
        if isinstance(icon_name, str) and icon_name:
            if icon_name.startswith("/") and os.path.isfile(icon_name):
                try:
                    size = Path(icon_name).stat().st_size
                    if 0 < size <= 64 * 1024 * 1024:
                        image = self.Gtk.Image.new_from_file(icon_name)
                        image.set_pixel_size(24)
                        return image
                except OSError:
                    pass
            image = self.Gtk.Image.new_from_icon_name(icon_name)
            image.set_pixel_size(24)
            return image

        image = self.Gtk.Image.new_from_icon_name("application-x-executable")
        image.set_pixel_size(24)
        return image

    def on_activate(self, button, item: TrayItem) -> None:
        if item.item_is_menu:
            if item.menu_path:
                self.open_menu(button, item)
            else:
                self.host.call_item(
                    item, "ContextMenu", self.GLib.Variant("(ii)", (0, 0))
                )
            return
        self.host.call_item(
            item, "Activate", self.GLib.Variant("(ii)", (0, 0))
        )

    def on_aux_click(self, gesture, _presses, _x, _y, item: TrayItem) -> None:
        button = gesture.get_current_button()
        widget = gesture.get_widget()
        if button == 3:
            if item.menu_path:
                self.open_menu(widget, item)
            else:
                self.host.call_item(item, "ContextMenu", self.GLib.Variant("(ii)", (0, 0)))
        elif button == 2:
            self.host.call_item(item, "SecondaryActivate", self.GLib.Variant("(ii)", (0, 0)))

    def open_menu(self, anchor, item: TrayItem) -> None:
        if not item.menu_path:
            self.close_active_menu()
            self.host.call_item(item, "ContextMenu", self.GLib.Variant("(ii)", (0, 0)))
            return
        self.close_active_menu()
        self.active_menu_item = item
        self.active_menu_anchor = anchor
        self.menu_subscriptions = [
            self.host.connection.signal_subscribe(
                item.bus_name,
                DBUSMENU_IFACE,
                signal_name,
                item.menu_path,
                None,
                self.Gio.DBusSignalFlags.NONE,
                self.on_menu_update,
                item,
            )
            for signal_name in ("LayoutUpdated", "ItemsPropertiesUpdated")
        ]
        self.refresh_active_menu()

    def on_menu_update(
        self, _connection, _sender, _path, _interface, signal_name, _parameters,
        item: TrayItem,
    ) -> None:
        if (
            self.closed
            or not is_menu_update_signal(signal_name)
            or self.active_menu_item is not item
            or self.host.items.get(item.service) is not item
        ):
            return
        if self.menu_refresh_timeout:
            self.GLib.source_remove(self.menu_refresh_timeout)
        self.menu_refresh_timeout = self.GLib.timeout_add(
            100, self.refresh_active_menu
        )

    def refresh_active_menu(self) -> bool:
        self.menu_refresh_timeout = 0
        item = self.active_menu_item
        anchor = self.active_menu_anchor
        if (
            self.closed
            or item is None
            or anchor is None
            or self.host.items.get(item.service) is not item
        ):
            return self.GLib.SOURCE_REMOVE
        self.menu_generation += 1
        generation = self.menu_generation

        def worker() -> None:
            try:
                result = fetch_menu_layout(
                    item, self.host.connection, self.GLib, self.Gio
                )
                error = None
            except Exception as failure:
                result = None
                error = failure
            self.GLib.idle_add(
                self.finish_menu_load, generation, anchor, item, result, error
            )

        threading.Thread(
            target=worker, name="waybar-tray-menu", daemon=True
        ).start()
        return self.GLib.SOURCE_REMOVE

    def finish_menu_load(self, generation, anchor, item, result, error) -> bool:
        if (
            self.closed
            or generation != self.menu_generation
            or self.active_menu_item is not item
        ):
            return self.GLib.SOURCE_REMOVE
        if error:
            self.message.set_text(f"Could not open {item.title} menu: {error}")
            self.message.set_visible(True)
            return self.GLib.SOURCE_REMOVE
        _revision, root = result
        popover = self.Gtk.Popover()
        popover.set_parent(anchor)
        container = self.Gtk.Box(
            orientation=self.Gtk.Orientation.VERTICAL, spacing=2
        )
        container.set_margin_start(6)
        container.set_margin_end(6)
        container.set_margin_top(6)
        container.set_margin_bottom(6)
        self.populate_menu(container, item, root.children, popover)
        popover.set_child(container)
        popover.connect("closed", self.on_menu_closed, popover)
        previous = self.active_menu_popover
        self.active_menu_popover = popover
        self.popovers.append(popover)
        if previous is not None:
            previous.popdown()
            if previous.get_parent() is not None:
                previous.unparent()
        popover.popup()
        return self.GLib.SOURCE_REMOVE

    def _unsubscribe_menu(self) -> None:
        for subscription in self.menu_subscriptions:
            self.host.connection.signal_unsubscribe(subscription)
        self.menu_subscriptions.clear()

    def close_active_menu(self) -> None:
        self.menu_generation += 1
        if self.menu_refresh_timeout:
            self.GLib.source_remove(self.menu_refresh_timeout)
            self.menu_refresh_timeout = 0
        self._unsubscribe_menu()
        popover = self.active_menu_popover
        self.active_menu_item = None
        self.active_menu_anchor = None
        self.active_menu_popover = None
        if popover is not None:
            popover.popdown()
            if popover.get_parent() is not None:
                popover.unparent()
            if popover in self.popovers:
                self.popovers.remove(popover)

    def populate_menu(self, container, item: TrayItem, nodes, root_popover) -> None:
        for node in nodes:
            properties = node.properties
            if properties.get("visible") is False:
                continue
            label = properties.get("label", "")
            if not isinstance(label, str):
                label = ""
            if properties.get("type") == "separator":
                container.append(
                    self.Gtk.Separator(
                        orientation=self.Gtk.Orientation.HORIZONTAL
                    )
                )
                continue
            enabled = properties.get("enabled") is not False
            toggle_type = properties.get("toggle-type")
            if node.children or properties.get("children-display") == "submenu":
                button = self.Gtk.MenuButton()
                button.set_label(label or item.title)
                button.set_sensitive(enabled)
                submenu = self.Gtk.Popover()
                child_box = self.Gtk.Box(
                    orientation=self.Gtk.Orientation.VERTICAL, spacing=2
                )
                child_box.set_margin_start(6)
                child_box.set_margin_end(6)
                child_box.set_margin_top(6)
                child_box.set_margin_bottom(6)
                self.populate_menu(child_box, item, node.children, root_popover)
                submenu.set_child(child_box)
                button.set_popover(submenu)
                container.append(button)
                continue
            if toggle_type in {"checkmark", "radio"}:
                button = self.Gtk.CheckButton(label=label)
                button.set_active(properties.get("toggle-state") == 1)
                button.connect(
                    "toggled", self.on_menu_check_toggled,
                    item, node.ident, root_popover
                )
            else:
                button = self.Gtk.Button(label=label)
                button.connect(
                    "clicked", self.on_menu_item_clicked,
                    item, node.ident, root_popover
                )
            button.set_halign(self.Gtk.Align.FILL)
            button.set_sensitive(enabled)
            icon_name = properties.get("icon-name")
            if isinstance(icon_name, str) and icon_name:
                button.set_tooltip_text(icon_name)
            container.append(button)

    def on_menu_item_clicked(self, _button, item, node_id, popover) -> None:
        try:
            send_menu_event(
                item, node_id, self.host.connection, self.GLib, self.Gio
            )
        finally:
            popover.popdown()

    def on_menu_check_toggled(self, _button, item, node_id, popover) -> None:
        send_menu_event(
            item, node_id, self.host.connection, self.GLib, self.Gio
        )
        popover.popdown()

    def on_menu_closed(self, _popover, popover) -> None:
        if popover in self.popovers:
            self.popovers.remove(popover)
        if self.active_menu_popover is popover:
            self.menu_generation += 1
            if self.menu_refresh_timeout:
                self.GLib.source_remove(self.menu_refresh_timeout)
                self.menu_refresh_timeout = 0
            self._unsubscribe_menu()
            self.active_menu_item = None
            self.active_menu_anchor = None
            self.active_menu_popover = None
        if popover.get_parent() is not None:
            popover.unparent()

    def on_scroll(self, _controller, dx: float, dy: float, item: TrayItem) -> bool:
        if abs(dy) >= abs(dx) and dy != 0:
            value, orientation = (-1 if dy < 0 else 1), "vertical"
        elif dx != 0:
            value, orientation = (-1 if dx < 0 else 1), "horizontal"
        else:
            return False
        self.host.call_item(
            item,
            "Scroll",
            self.GLib.Variant("(is)", (value, orientation)),
        )
        return True

    def on_drag_prepare(self, _source, _x, _y, item: TrayItem):
        return self.Gdk.ContentProvider.new_for_value(item.key)

    def on_item_drop(self, _target, value, _x, _y, target_item: TrayItem) -> bool:
        if not isinstance(value, str) or not value or value == target_item.key:
            return False
        try:
            tray_state.move_in_order(value, target_item.key)
        except (OSError, ValueError):
            return False
        self.render()
        return True

    def on_hide_drop(self, _target, value, _x, _y) -> bool:
        if not isinstance(value, str) or not value:
            return False
        item = next((candidate for candidate in self.host.items.values() if candidate.key == value), None)
        if item is None or value in tray_state.load_hidden():
            return False
        try:
            tray_state.set_visibility(value, False)
        except (OSError, ValueError):
            return False
        self.message.set_text("Hiding the icon in the tray drawer…")
        self.message.set_visible(True)
        threading.Thread(
            target=self.reload_waybar,
            name="waybar-tray-reload",
            daemon=True,
        ).start()
        return True

    def on_show_drop(self, _target, value, _x, _y) -> bool:
        if not isinstance(value, str) or not value:
            return False
        if not any(item.key == value for item in self.hidden_items()):
            return False
        try:
            tray_state.set_visibility(value, True)
        except (OSError, ValueError):
            return False
        self.message.set_text("Returning the icon to the visible tray…")
        self.message.set_visible(True)
        threading.Thread(
            target=self.reload_waybar,
            name="waybar-tray-reload",
            daemon=True,
        ).start()
        return True

    @staticmethod
    def reload_waybar() -> None:
        try:
            subprocess.run(
                ["systemctl", "--user", "restart", "workstation-waybar.service"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=10,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        self.close_active_menu()
        for popover in list(self.popovers):
            popover.popdown()
            if popover.get_parent() is not None:
                popover.unparent()
        self.popovers.clear()
        self.host.close()


def build_tray_view(
    Gtk, Gdk, Gio, GLib, GdkPixbuf, GObject, notify_content_changed, output_name=""
):
    view = TrayView(
        Gtk, Gdk, Gio, GLib, GdkPixbuf, GObject, notify_content_changed, output_name
    )
    return view.root, view.close
