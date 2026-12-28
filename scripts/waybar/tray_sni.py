"""Minimal GTK4-side StatusNotifierItem host for the shared popup manager.

Only D-Bus/SNI data and actions are handled here. No GTK3 modules or widgets
from nwg-panel are imported into the GTK4 process.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from typing import Any, Callable

import tray_state


WATCHER = "org.kde.StatusNotifierWatcher"
WATCHER_PATH = "/StatusNotifierWatcher"
WATCHER_IFACE = "org.kde.StatusNotifierWatcher"
SNI_IFACE = "org.kde.StatusNotifierItem"
PROPERTIES_IFACE = "org.freedesktop.DBus.Properties"
DBUSMENU_IFACE = "com.canonical.dbusmenu"
HOST_PATH = "/StatusNotifierHost/1"
MAX_SERVICE_LENGTH = 1024
SNI_UPDATE_SIGNALS = frozenset({
    "NewIcon",
    "NewAttentionIcon",
    "NewOverlayIcon",
    "NewToolTip",
    "NewTitle",
    "NewStatus",
    "NewIconThemePath",
})


def is_sni_update_signal(signal_name: str) -> bool:
    """Return whether a standard SNI signal announces changed item properties."""
    return isinstance(signal_name, str) and signal_name in SNI_UPDATE_SIGNALS


def unpack(value: Any) -> Any:
    """Recursively turn GLib variants into bounded ordinary Python values."""
    if hasattr(value, "unpack"):
        return unpack(value.unpack())
    if isinstance(value, dict):
        return {str(key): unpack(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [unpack(item) for item in value]
    return value


def split_service(service: str) -> tuple[str, str]:
    if not isinstance(service, str) or not service or len(service) > MAX_SERVICE_LENGTH:
        raise ValueError("invalid or oversized StatusNotifierItem service")
    if "/" in service:
        bus_name, object_path = service.split("/", 1)
        object_path = "/" + object_path
    else:
        bus_name, object_path = service, "/StatusNotifierItem"
    if not bus_name or not bus_name.startswith(":") and "." not in bus_name:
        raise ValueError("StatusNotifierItem service has an invalid bus name")
    if not object_path.startswith("/") or "//" in object_path:
        raise ValueError("StatusNotifierItem service has an invalid object path")
    return bus_name, object_path


@dataclass
class TrayItem:
    service: str
    bus_name: str
    object_path: str
    properties: dict[str, Any] = field(default_factory=dict)
    property_subscription: int = 0
    item_subscription: int = 0

    @property
    def key(self) -> str:
        return tray_state.item_key(self.properties, self.bus_name)

    @property
    def title(self) -> str:
        for value in (self.properties.get("Title"), self.properties.get("Id"), self.bus_name):
            if isinstance(value, str) and value.strip():
                return value.strip()
        return self.bus_name

    @property
    def tooltip(self) -> str:
        value = self.properties.get("ToolTip")
        if isinstance(value, (tuple, list)) and len(value) >= 3:
            return "\n".join(str(part).strip() for part in value[-2:] if str(part).strip())
        return self.title

    @property
    def status(self) -> str:
        value = self.properties.get("Status")
        return value if isinstance(value, str) else "Active"

    @property
    def item_is_menu(self) -> bool:
        return self.properties.get("ItemIsMenu") is True

    @property
    def menu_path(self) -> str:
        value = self.properties.get("Menu")
        return value if isinstance(value, str) and value.startswith("/") else ""


class StatusNotifierHost:
    """Registers a host and tracks SNI items while the tray popup is open."""

    def __init__(self, Gio: Any, GLib: Any, on_changed: Callable[[], None]):
        self.Gio = Gio
        self.GLib = GLib
        self.on_changed = on_changed
        self.connection = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.items: dict[str, TrayItem] = {}
        self.closed = False
        self.watch_id = 0
        self.watcher_subscriptions: list[int] = []
        self.host_owner_id = 0
        self.host_name = f"org.kde.StatusNotifierHost-{os.getpid()}-1"
        self.host_owner_id = Gio.bus_own_name_on_connection(
            self.connection,
            self.host_name,
            Gio.BusNameOwnerFlags.NONE,
            None,
            None,
            None,
        )
        self.watch_id = Gio.bus_watch_name_on_connection(
            self.connection,
            WATCHER,
            Gio.BusNameWatcherFlags.NONE,
            self._watcher_appeared,
            self._watcher_vanished,
            None,
        )

    def _watcher_appeared(self, _connection, _name, _owner, _data) -> None:
        if self.closed:
            return
        try:
            self.connection.call_sync(
                WATCHER,
                WATCHER_PATH,
                WATCHER_IFACE,
                "RegisterStatusNotifierHost",
                self.GLib.Variant("(s)", (HOST_PATH,)),
                self.GLib.VariantType.new("()"),
                self.Gio.DBusCallFlags.NO_AUTO_START,
                3000,
                None,
            )
        except Exception as error:
            print(f"workstation-tray: cannot register SNI host: {error}", file=__import__("sys").stderr)
            return

        self.watcher_subscriptions = [
            self.connection.signal_subscribe(
                WATCHER,
                WATCHER_IFACE,
                "StatusNotifierItemRegistered",
                WATCHER_PATH,
                None,
                self.Gio.DBusSignalFlags.NONE,
                self._item_registered,
            ),
            self.connection.signal_subscribe(
                WATCHER,
                WATCHER_IFACE,
                "StatusNotifierItemUnregistered",
                WATCHER_PATH,
                None,
                self.Gio.DBusSignalFlags.NONE,
                self._item_unregistered,
            ),
        ]
        self._load_registered_items()

    def _watcher_vanished(self, _connection, _name, _data) -> None:
        for service in list(self.items):
            self._remove_item(service)
        for subscription in self.watcher_subscriptions:
            self.connection.signal_unsubscribe(subscription)
        self.watcher_subscriptions.clear()
        self.on_changed()

    def _load_registered_items(self) -> None:
        try:
            reply = self.connection.call_sync(
                WATCHER,
                WATCHER_PATH,
                PROPERTIES_IFACE,
                "Get",
                self.GLib.Variant("(ss)", (WATCHER_IFACE, "RegisteredStatusNotifierItems")),
                self.GLib.VariantType.new("(v)"),
                self.Gio.DBusCallFlags.NO_AUTO_START,
                3000,
                None,
            )
            registered = unpack(reply)[0]
            if isinstance(registered, (tuple, list)):
                for service in registered:
                    if isinstance(service, str):
                        self._add_item(service)
        except Exception as error:
            print(f"workstation-tray: cannot read registered SNI items: {error}", file=__import__("sys").stderr)

    def _item_registered(self, _connection, _sender, _path, _interface, _signal, parameters) -> None:
        values = unpack(parameters)
        if values and isinstance(values[0], str):
            self._add_item(values[0])

    def _item_unregistered(self, _connection, _sender, _path, _interface, _signal, parameters) -> None:
        values = unpack(parameters)
        if values and isinstance(values[0], str):
            self._remove_item(values[0])

    def _add_item(self, service: str) -> None:
        if self.closed or service in self.items:
            return
        try:
            bus_name, object_path = split_service(service)
        except ValueError:
            return
        item = TrayItem(service, bus_name, object_path)
        self.items[service] = item
        item.property_subscription = self.connection.signal_subscribe(
            bus_name,
            PROPERTIES_IFACE,
            "PropertiesChanged",
            object_path,
            SNI_IFACE,
            self.Gio.DBusSignalFlags.NONE,
            self._properties_changed,
            item,
        )
        item.item_subscription = self.connection.signal_subscribe(
            bus_name,
            SNI_IFACE,
            None,
            object_path,
            None,
            self.Gio.DBusSignalFlags.NONE,
            self._item_signal,
            item,
        )
        self._refresh_item(item)

    def _refresh_item(self, item: TrayItem) -> None:
        self.connection.call(
            item.bus_name,
            item.object_path,
            PROPERTIES_IFACE,
            "GetAll",
            self.GLib.Variant("(s)", (SNI_IFACE,)),
            self.GLib.VariantType.new("(a{sv})"),
            self.Gio.DBusCallFlags.NO_AUTO_START,
            2500,
            None,
            self._properties_ready,
            item,
        )

    def _properties_ready(self, connection, result, item: TrayItem) -> None:
        if self.closed or self.items.get(item.service) is not item:
            return
        try:
            reply = connection.call_finish(result)
            values = unpack(reply)
            properties = values[0] if values else {}
            if not isinstance(properties, dict):
                raise ValueError("SNI GetAll returned an invalid properties map")
            item.properties = properties
        except Exception:
            self._remove_item(item.service)
            return
        self.on_changed()

    def _properties_changed(
        self, _connection, _sender, _path, _interface, _signal, parameters, item: TrayItem
    ) -> None:
        if self.closed or self.items.get(item.service) is not item:
            return
        values = unpack(parameters)
        if len(values) < 3 or values[0] != SNI_IFACE:
            return
        changed, invalidated = values[1], values[2]
        if isinstance(changed, dict):
            item.properties.update(changed)
        if isinstance(invalidated, (tuple, list)) and invalidated:
            self._refresh_item(item)
        else:
            self.on_changed()

    def _item_signal(
        self, _connection, _sender, _path, _interface, signal_name, _parameters, item: TrayItem
    ) -> None:
        if self.closed or self.items.get(item.service) is not item:
            return
        if is_sni_update_signal(signal_name):
            self._refresh_item(item)

    def _remove_item(self, service: str) -> None:
        item = self.items.pop(service, None)
        if item is None:
            return
        if item.property_subscription:
            self.connection.signal_unsubscribe(item.property_subscription)
        if item.item_subscription:
            self.connection.signal_unsubscribe(item.item_subscription)
        self.on_changed()

    def call_item(self, item: TrayItem, method: str, parameters: Any = None) -> None:
        if method not in {"Activate", "ContextMenu", "SecondaryActivate", "Scroll"}:
            raise ValueError("unsupported StatusNotifierItem action")
        self.connection.call(
            item.bus_name,
            item.object_path,
            SNI_IFACE,
            method,
            parameters,
            None,
            self.Gio.DBusCallFlags.NO_AUTO_START,
            2500,
            None,
            self._action_finished,
            (item.service, method),
        )

    @staticmethod
    def _action_finished(connection, result, context) -> None:
        try:
            connection.call_finish(result)
        except Exception as error:
            service, method = context
            print(
                f"workstation-tray: SNI action {method} failed for {service}: {error}",
                file=__import__("sys").stderr,
            )

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        for service in list(self.items):
            item = self.items.pop(service)
            if item.property_subscription:
                self.connection.signal_unsubscribe(item.property_subscription)
            if item.item_subscription:
                self.connection.signal_unsubscribe(item.item_subscription)
        for subscription in self.watcher_subscriptions:
            self.connection.signal_unsubscribe(subscription)
        self.watcher_subscriptions.clear()
        if self.watch_id:
            self.Gio.bus_unwatch_name(self.watch_id)
            self.watch_id = 0
        if self.host_owner_id:
            self.Gio.bus_unown_name(self.host_owner_id)
            self.host_owner_id = 0
