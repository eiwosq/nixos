#!/usr/bin/env python3
"""Small, keyboard-accessible panel for system-wide input actions."""

from __future__ import annotations

import json
import subprocess
import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, Gtk  # noqa: E402


GROUPS = (
    (
        "Keyboard remapping",
        (
            ("right-alt-control", "Right Alt acts as Left Ctrl"),
            ("menu-nav", "Menu key activates navigation layer"),
            ("help-nav", "Help key activates navigation layer"),
        ),
    ),
    (
        "Held scrolling",
        (
            ("super-a", "Hold Super+A to scroll up"),
            ("super-z", "Hold Super+Z to scroll down"),
            ("speed-toggle", "Allow Super+Alt+A to change scroll speed"),
            ("xbutton2", "Hold mouse XButton2 to scroll up"),
            ("xbutton1", "Hold mouse XButton1 to scroll down"),
        ),
    ),
)


def run_scroll(command: str, action: str | None = None) -> str:
    argv = ["workstation-scroll", command]
    if action is not None:
        argv.append(action)
    result = subprocess.run(
        argv,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(message or f"workstation-scroll {command} failed")
    return result.stdout


def read_status() -> dict:
    try:
        status = json.loads(run_scroll("status"))
        enabled = status.get("enabled", {})
        if not isinstance(enabled, dict):
            raise ValueError("input action status has an invalid format")
        return {
            "enabled": {
                action: bool(enabled.get(action, True))
                for _heading, rows in GROUPS
                for action, _label in rows
            },
            "speed": status.get("speed", "slow"),
        }
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Cannot read input action state: {error}") from error


class InputControlsApplication(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(
            application_id="org.workstation.BootstrapInputControls",
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )
        self.window: Gtk.ApplicationWindow | None = None
        self.status_label: Gtk.Label | None = None
        self.error_label: Gtk.Label | None = None
        self.buttons: dict[str, Gtk.CheckButton] = {}
        self.handlers: dict[str, int] = {}
        self.state = {
            "enabled": {
                action: True
                for _heading, rows in GROUPS
                for action, _label in rows
            },
            "speed": "slow",
        }

    def do_activate(self) -> None:
        if self.window is not None:
            self.window.present()
            return

        initial_error = ""
        try:
            self.state = read_status()
        except RuntimeError as error:
            initial_error = str(error)

        self.apply_style()

        self.window = Gtk.ApplicationWindow(application=self)
        self.window.set_title("System input controls")
        self.window.set_default_size(480, 560)
        self.window.set_resizable(False)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        outer.set_margin_top(18)
        outer.set_margin_bottom(16)
        outer.set_margin_start(18)
        outer.set_margin_end(18)
        self.window.set_child(outer)

        heading = Gtk.Label()
        heading.set_markup("<span size='large' weight='bold'>System input controls</span>")
        heading.set_halign(Gtk.Align.START)
        heading.add_css_class("heading")
        outer.append(heading)

        description = Gtk.Label(
            label="Each switch is independent. Changes apply immediately and are saved.",
        )
        description.set_halign(Gtk.Align.START)
        description.set_wrap(True)
        outer.append(description)

        scroll = Gtk.ScrolledWindow()
        scroll.set_vexpand(True)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        outer.append(scroll)

        rows_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        rows_box.set_margin_top(4)
        rows_box.set_margin_bottom(8)
        scroll.set_child(rows_box)

        for group_title, rows in GROUPS:
            group = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
            group_heading = Gtk.Label()
            group_heading.set_markup(f"<b>{group_title}</b>")
            group_heading.set_halign(Gtk.Align.START)
            group.append(group_heading)

            for action, label in rows:
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
                description = Gtk.Label(label=label)
                description.set_halign(Gtk.Align.START)
                description.set_hexpand(True)

                button = Gtk.Switch()
                button.set_active(self.state["enabled"].get(action, True))
                button.set_valign(Gtk.Align.CENTER)
                handler = button.connect("notify::active", self.on_toggled, action)
                self.buttons[action] = button
                self.handlers[action] = handler

                row.append(description)
                row.append(button)
                group.append(row)

            rows_box.append(group)
            rows_box.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))

        self.status_label = Gtk.Label()
        self.status_label.set_halign(Gtk.Align.START)
        self.update_status_label()
        outer.append(self.status_label)

        self.error_label = Gtk.Label()
        self.error_label.set_halign(Gtk.Align.START)
        self.error_label.set_wrap(True)
        self.error_label.add_css_class("error")
        outer.append(self.error_label)
        if initial_error:
            self.error_label.set_text(initial_error)

        close_button = Gtk.Button(label="Close")
        close_button.set_halign(Gtk.Align.END)
        close_button.connect("clicked", lambda _button: self.window.close())
        outer.append(close_button)
        self.window.set_default_widget(close_button)

        self.window.present()

    def apply_style(self) -> None:
        display = Gdk.Display.get_default()
        if display is None:
            return
        provider = Gtk.CssProvider()
        provider.load_from_data(
            b"""
            window {
                background-color: #282c34;
                color: #abb2bf;
            }
            label.heading {
                color: #61afef;
            }
            checkbutton {
                color: #abb2bf;
                padding: 3px 0;
            }
            separator {
                background-color: #3e4451;
            }
            label.error {
                color: #e06c75;
            }
            button {
                color: #abb2bf;
            }
            """
        )
        Gtk.StyleContext.add_provider_for_display(
            display,
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    def update_status_label(self) -> None:
        if self.status_label is None:
            return
        speed = str(self.state.get("speed", "slow")).capitalize()
        self.status_label.set_text(f"Current scroll speed: {speed}")

    def on_toggled(self, button: Gtk.Switch, _property: object, action: str) -> None:
        previous = self.state["enabled"].get(action, True)
        desired = button.get_active()
        if desired == previous:
            return

        command = "enable" if desired else "disable"
        try:
            run_scroll(command, action)
            self.state["enabled"][action] = desired
            try:
                self.state["speed"] = read_status().get("speed", self.state["speed"])
            except RuntimeError:
                pass
            self.update_status_label()
            if self.error_label is not None:
                self.error_label.set_text("")
        except (OSError, RuntimeError) as error:
            handler = self.handlers[action]
            button.handler_block(handler)
            button.set_active(previous)
            button.handler_unblock(handler)
            if self.error_label is not None:
                self.error_label.set_text(str(error))


def main() -> int:
    app = InputControlsApplication()
    return app.run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
