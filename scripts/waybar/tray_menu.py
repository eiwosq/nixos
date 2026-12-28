"""GTK4 client for the com.canonical.dbusmenu interface used by SNI applications."""

from __future__ import annotations

from dataclasses import dataclass, field
import time
from typing import Any

from tray_sni import DBUSMENU_IFACE, TrayItem, unpack


MENU_UPDATE_SIGNALS = frozenset({"LayoutUpdated", "ItemsPropertiesUpdated"})


def is_menu_update_signal(signal_name: str) -> bool:
    """Return whether a D-BusMenu signal invalidates the cached menu layout."""
    return isinstance(signal_name, str) and signal_name in MENU_UPDATE_SIGNALS


@dataclass(frozen=True)
class MenuNode:
    ident: int
    properties: dict[str, Any] = field(default_factory=dict)
    children: tuple["MenuNode", ...] = ()


def parse_menu_node(value: Any, depth: int = 0, budget: list[int] | None = None) -> MenuNode:
    """Validate and bound a recursive D-BusMenu layout before constructing widgets."""
    if budget is None:
        budget = [1000]
    if depth > 12 or budget[0] <= 0:
        raise ValueError("D-BusMenu layout exceeds the supported depth or item count")
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ValueError("D-BusMenu node has an invalid shape")
    ident, properties, raw_children = value
    if isinstance(ident, bool) or not isinstance(ident, int):
        raise ValueError("D-BusMenu item ID must be an integer")
    if not isinstance(properties, dict) or not isinstance(raw_children, (tuple, list)):
        raise ValueError("D-BusMenu node properties or children are invalid")
    budget[0] -= 1
    safe_properties = {
        str(key): val
        for key, val in properties.items()
        if isinstance(key, str) and key in {
            "label", "enabled", "visible", "type", "toggle-type",
            "toggle-state", "icon-name", "children-display",
        }
    }
    children = tuple(parse_menu_node(child, depth + 1, budget) for child in raw_children)
    return MenuNode(ident, safe_properties, children)


def parse_menu_layout(reply: Any) -> tuple[int, MenuNode]:
    values = unpack(reply)
    if not isinstance(values, (tuple, list)) or len(values) != 2:
        raise ValueError("D-BusMenu GetLayout returned an invalid response")
    revision, raw_root = values
    if isinstance(revision, bool) or not isinstance(revision, int):
        raise ValueError("D-BusMenu revision must be an integer")
    return revision, parse_menu_node(raw_root)


def fetch_menu_layout(item: TrayItem, connection: Any, GLib: Any, Gio: Any) -> tuple[int, MenuNode]:
    if not item.menu_path:
        raise ValueError("tray item does not expose a D-BusMenu path")
    connection.call_sync(
        item.bus_name,
        item.menu_path,
        DBUSMENU_IFACE,
        "AboutToShow",
        GLib.Variant("(i)", (0,)),
        GLib.VariantType.new("(b)"),
        Gio.DBusCallFlags.NO_AUTO_START,
        2500,
        None,
    )
    reply = connection.call_sync(
        item.bus_name,
        item.menu_path,
        DBUSMENU_IFACE,
        "GetLayout",
        GLib.Variant("(iias)", (0, -1, [])),
        GLib.VariantType.new("(u(ia{sv}av))"),
        Gio.DBusCallFlags.NO_AUTO_START,
        2500,
        None,
    )
    return parse_menu_layout(reply)


def send_menu_event(item: TrayItem, node_id: int, connection: Any, GLib: Any, Gio: Any) -> None:
    if not item.menu_path:
        return
    timestamp = int(time.time() * 1000) & 0xFFFFFFFF
    connection.call(
        item.bus_name,
        item.menu_path,
        DBUSMENU_IFACE,
        "Event",
        GLib.Variant("(isvu)", (node_id, "clicked", GLib.Variant("i", 0), timestamp)),
        None,
        Gio.DBusCallFlags.NO_AUTO_START,
        2500,
        None,
        None,
        None,
    )
