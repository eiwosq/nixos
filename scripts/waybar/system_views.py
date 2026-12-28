#!/usr/bin/env python3
"""GTK4 views for small system controls in the shared Waybar popup manager."""

from __future__ import annotations

import calendar as month_calendar
import os
import pty
import re
import select
import time
import json
from datetime import date
import subprocess
import threading
from typing import Any, Callable

import audio
import brightness
import panel
import recording
import microphone_meter


class _View:
    def __init__(self, Gtk: Any, GLib: Any, notify_content_changed: Callable[[], None]):
        self.Gtk = Gtk
        self.GLib = GLib
        self.notify_content_changed = notify_content_changed
        self.closed = False
        self.root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.root.set_margin_start(14)
        self.root.set_margin_end(14)
        self.root.set_margin_top(12)
        self.root.set_margin_bottom(12)
        self.error_label = Gtk.Label(label="")
        self.error_label.set_xalign(0)
        self.error_label.set_wrap(True)
        self.error_label.add_css_class("workstation-popup-error")

    def add_title(self, title: str, subtitle: str | None = None) -> None:
        title_label = self.Gtk.Label(label=title)
        title_label.set_xalign(0)
        title_label.add_css_class("workstation-popup-title")
        self.root.append(title_label)
        if subtitle:
            subtitle_label = self.Gtk.Label(label=subtitle)
            subtitle_label.set_xalign(0)
            subtitle_label.add_css_class("workstation-popup-muted")
            self.root.append(subtitle_label)

    def show_error(self, message: str) -> None:
        self.error_label.set_text(message)
        self.error_label.set_visible(bool(message))

    def append_error(self) -> None:
        self.root.append(self.error_label)

    def run_worker(self, operation: Callable[[], Any], finished: Callable[[Any, Exception | None], None]) -> None:
        def worker() -> None:
            try:
                result = operation()
                error = None
            except Exception as failure:  # worker exceptions must not cross the GTK boundary
                result = None
                error = failure
            self.GLib.idle_add(self._finish_worker, finished, result, error)

        threading.Thread(target=worker, name="waybar-popup-control", daemon=True).start()

    def _finish_worker(
        self,
        finished: Callable[[Any, Exception | None], None],
        result: Any,
        error: Exception | None,
    ) -> bool:
        if self.closed:
            return self.GLib.SOURCE_REMOVE
        finished(result, error)
        self.notify_content_changed()
        return self.GLib.SOURCE_REMOVE

    def close(self) -> None:
        self.closed = True


class AudioView(_View):
    def __init__(self, Gtk: Any, GLib: Any, notify: Callable[[], None], target: str):
        super().__init__(Gtk, GLib, notify)
        self.target = target
        self.maximum = 150 if target == "mic" else 100
        self.devices: list[audio.Device] = []
        self.current: audio.Device | None = None
        self.muted = False
        self.updating = False
        self.level_timeout = 0
        self.meter_monitor = None
        self.meter_identity = None
        self.meter_generation = 0
        self.meter = None
        self.meter_label = None

        title = "Microphone" if target == "mic" else "Output audio"
        self.add_title(title, "Changes apply immediately.")
        self.device_select = Gtk.DropDown.new_from_strings(["Loading devices…"])
        self.device_select.connect("notify::selected", self.on_device_selected)
        self.root.append(self.device_select)

        control = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.level_scale = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, 0, self.maximum, 10 if target == "mic" else 1
        )
        self.level_scale.set_hexpand(True)
        self.level_scale.set_draw_value(False)
        self.level_scale.connect("value-changed", self.on_level_changed)
        control.append(self.level_scale)
        self.level_label = Gtk.Label(label="—")
        self.level_label.set_width_chars(4)
        control.append(self.level_label)
        self.root.append(control)

        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.mute_button = Gtk.Button(label="󰖂" if target == "volume" else "󰍬")
        self.mute_button.set_tooltip_text("Mute")
        self.mute_button.connect("clicked", self.on_mute)
        actions.append(self.mute_button)
        advanced = Gtk.Button(label="Advanced controls")
        advanced.connect("clicked", self.on_advanced)
        actions.append(advanced)
        self.root.append(actions)

        if target == "mic":
            meter_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            meter_title = Gtk.Label(label="Live input level")
            meter_title.set_xalign(0)
            meter_title.set_hexpand(True)
            meter_row.append(meter_title)
            self.meter_label = Gtk.Label(label="—")
            self.meter_label.set_width_chars(4)
            meter_row.append(self.meter_label)
            self.root.append(meter_row)
            self.meter = Gtk.LevelBar.new_for_interval(0.0, 100.0)
            self.meter.set_hexpand(True)
            self.meter.set_min_value(0.0)
            self.meter.set_max_value(100.0)
            self.meter.set_value(0.0)
            self.meter.set_tooltip_text(
                "Live RMS amplitude captured from the default PipeWire microphone source."
            )
            self.root.append(self.meter)

        self.append_error()
        self.refresh()

    def read_state(self):
        choices = audio.devices(self.target)
        current = audio.current_device(self.target, choices)
        if current is None:
            return choices, None, None, False, ""
        raw = audio.run("wpctl", "get-volume", str(current.ident)).stdout
        level = audio.parse_volume(raw)
        if level is None:
            raise RuntimeError("Could not read the selected device level")
        percent, muted = level
        icon = ""
        if self.target == "volume":
            icon = audio.output_icon(audio.run("wpctl", "inspect", str(current.ident)).stdout)
        return choices, current, percent, muted, icon

    def refresh(self) -> None:
        self.run_worker(self.read_state, self.finish_refresh)

    def finish_refresh(self, result, error) -> None:
        if error:
            self.show_error(f"Audio status unavailable: {error}")
            if self.target == "mic":
                self.stop_meter("Microphone level unavailable")
            return
        choices, current, percent, muted, icon = result
        self.devices = choices
        self.current = current
        self.muted = muted
        options = [device.description for device in choices] or ["No audio device available"]
        self.updating = True
        self.device_select.set_model(self.Gtk.StringList.new(options))
        selected = next(
            (index for index, device in enumerate(choices) if current and device.identity == current.identity),
            0,
        )
        self.device_select.set_selected(selected)
        self.device_select.set_sensitive(bool(choices))
        self.level_scale.set_sensitive(current is not None)
        self.level_scale.set_value(percent or 0)
        self.level_label.set_text(f"{percent}%" if percent is not None else "—")
        self.mute_button.set_sensitive(current is not None)
        if self.target == "volume":
            self.mute_button.set_label("󰖁" if muted else "󰖂")
        else:
            self.mute_button.set_label("󰍭" if muted else "󰍬")
        self.mute_button.set_tooltip_text("Unmute" if muted else "Mute")
        if current is None:
            self.show_error("No default audio device is available.")
        else:
            self.show_error("")
            if self.target == "volume":
                self.level_label.set_tooltip_text(f"{icon}: {current.description}")
            else:
                self.level_label.set_tooltip_text(current.description)
        self.updating = False
        if self.target == "mic":
            self.start_meter()

    def start_meter(self) -> None:
        if self.current is None:
            self.stop_meter("No default microphone")
            return
        if self.muted:
            self.stop_meter("Muted")
            return
        if self.meter_monitor is not None and self.meter_identity == self.current.identity:
            if self.meter_monitor.running:
                return
        self.stop_meter("Connecting…")
        identity = self.current.identity
        self.meter_identity = identity
        self.meter_generation += 1
        generation = self.meter_generation
        monitor = microphone_meter.MicrophoneLevelMonitor(
            lambda level, error: self.on_meter_sample(generation, level, error)
        )
        self.meter_monitor = monitor
        try:
            monitor.start()
        except (OSError, RuntimeError, ValueError) as error:
            self.stop_meter(f"Microphone level unavailable: {error}")

    def on_meter_sample(self, generation: int, level: float | None, error: str | None) -> None:
        self.GLib.idle_add(self.finish_meter_sample, generation, level, error)

    def finish_meter_sample(
        self, generation: int, level: float | None, error: str | None
    ) -> bool:
        if self.closed or generation != self.meter_generation or self.meter is None:
            return self.GLib.SOURCE_REMOVE
        if error is not None or level is None:
            self.meter.set_value(0.0)
            self.meter_label.set_text("—")
            self.meter_label.set_tooltip_text(error or "Microphone signal unavailable")
        else:
            value = max(0.0, min(100.0, float(level)))
            self.meter.set_value(value)
            self.meter_label.set_text(f"{round(value)}%")
            self.meter_label.set_tooltip_text(
                f"Live microphone RMS amplitude: {value:.1f}%"
            )
        self.notify_content_changed()
        return self.GLib.SOURCE_REMOVE

    def stop_meter(self, label: str = "—") -> None:
        self.meter_generation += 1
        monitor = self.meter_monitor
        self.meter_monitor = None
        self.meter_identity = None
        if monitor is not None:
            monitor.stop()
        if self.meter is not None:
            self.meter.set_value(0.0)
        if self.meter_label is not None:
            self.meter_label.set_text("—")
            self.meter_label.set_tooltip_text(label)

    def on_device_selected(self, dropdown, _pspec) -> None:
        if self.updating:
            return
        index = dropdown.get_selected()
        if index >= len(self.devices) or self.current is None:
            return
        selected = self.devices[index]
        if selected.identity == self.current.identity:
            return
        shown = self.current
        self.run_worker(
            lambda: audio.apply(self.target, shown, selected, "switch", None, maximum=self.maximum),
            self.finish_action,
        )

    def on_level_changed(self, scale) -> None:
        if self.updating or self.current is None:
            return
        if self.level_timeout:
            self.GLib.source_remove(self.level_timeout)
        self.level_timeout = self.GLib.timeout_add(100, self.apply_level)

    def apply_level(self) -> bool:
        self.level_timeout = 0
        if self.closed or self.current is None:
            return self.GLib.SOURCE_REMOVE
        shown = self.current
        selected = self.devices[self.device_select.get_selected()]
        value = int(round(self.level_scale.get_value() / (10 if self.target == "mic" else 1))) * (
            10 if self.target == "mic" else 1
        )
        self.level_label.set_text(f"{value}%")
        self.run_worker(
            lambda: audio.apply(
                self.target, shown, selected, "gain", value, maximum=self.maximum
            ),
            self.finish_action,
        )
        return self.GLib.SOURCE_REMOVE

    def on_mute(self, _button) -> None:
        if self.current is None:
            return
        shown = self.current
        selected = self.devices[self.device_select.get_selected()]
        self.mute_button.set_sensitive(False)
        self.run_worker(
            lambda: audio.apply(self.target, shown, selected, "mute", None, maximum=self.maximum),
            self.finish_action,
        )

    def on_advanced(self, _button) -> None:
        self.run_worker(lambda: audio.advanced(self.target), self.finish_action)

    def finish_action(self, error, failure) -> None:
        self.mute_button.set_sensitive(self.current is not None)
        if failure:
            self.show_error(str(failure))
        elif error:
            self.show_error(str(error))
        else:
            self.show_error("")
            self.refresh()

    def close(self) -> None:
        if self.level_timeout:
            self.GLib.source_remove(self.level_timeout)
            self.level_timeout = 0
        if self.target == "mic":
            self.stop_meter("Popup closed")
        super().close()


class BrightnessView(_View):
    def __init__(self, Gtk: Any, GLib: Any, notify: Callable[[], None]):
        super().__init__(Gtk, GLib, notify)
        self.add_title("Display brightness", "Each slider controls one detected display.")
        self.rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.root.append(self.rows)
        self.pending_values = {}
        self.pending_timeouts = {}
        self.inflight = set()
        self.append_error()
        self.run_worker(brightness.devices, self.finish_devices)

    def finish_devices(self, devices, error) -> None:
        if error:
            self.show_error(f"Could not read display brightness: {error}")
            return
        while child := self.rows.get_first_child():
            self.rows.remove(child)
        if not devices:
            label = self.Gtk.Label(label="No accessible hardware brightness controls.")
            label.set_xalign(0)
            label.add_css_class("workstation-popup-muted")
            self.rows.append(label)
            return
        for device in devices:
            row = self.Gtk.Box(orientation=self.Gtk.Orientation.VERTICAL, spacing=3)
            header = self.Gtk.Box(orientation=self.Gtk.Orientation.HORIZONTAL, spacing=8)
            label = self.Gtk.Label(label=str(device["label"]))
            label.set_xalign(0)
            label.set_hexpand(True)
            header.append(label)
            value_label = self.Gtk.Label(label=f'{device["percent"]}%')
            value_label.set_width_chars(4)
            header.append(value_label)
            row.append(header)
            scale = self.Gtk.Scale.new_with_range(
                self.Gtk.Orientation.HORIZONTAL, 1, 100, 1
            )
            scale.set_draw_value(False)
            scale.set_hexpand(True)
            scale.set_value(max(1, int(device["percent"])))
            scale.connect("value-changed", self.on_value_changed, dict(device), value_label)
            row.append(scale)
            self.rows.append(row)
        self.show_error("")

    def on_value_changed(self, scale, device, value_label) -> None:
        value = max(1, min(100, int(round(scale.get_value()))))
        value_label.set_text(f"{value}%")
        identity = (device["kind"], device["key"])
        self.pending_values[identity] = (dict(device), value, value_label)
        if identity in self.inflight:
            return
        previous = self.pending_timeouts.pop(identity, 0)
        if previous:
            self.GLib.source_remove(previous)
        self.pending_timeouts[identity] = self.GLib.timeout_add(
            120, self.apply_pending_brightness, identity
        )

    def apply_pending_brightness(self, identity) -> bool:
        self.pending_timeouts.pop(identity, None)
        if self.closed or identity in self.inflight:
            return self.GLib.SOURCE_REMOVE
        pending = self.pending_values.pop(identity, None)
        if pending is None:
            return self.GLib.SOURCE_REMOVE
        device, value, value_label = pending
        self.inflight.add(identity)
        self.run_worker(
            lambda: brightness.apply(device, value),
            lambda result, error: self.finish_brightness(
                identity, result, error, device, value, value_label
            ),
        )
        return self.GLib.SOURCE_REMOVE

    def finish_brightness(self, identity, result, error, device, value, value_label) -> None:
        self.inflight.discard(identity)
        if error:
            self.show_error(f'Could not set {device["label"]}: {error}')
        elif not result:
            self.show_error(f'Could not set {device["label"]} to {value}%.')
        else:
            self.show_error("")
        if identity in self.pending_values and identity not in self.pending_timeouts:
            self.pending_timeouts[identity] = self.GLib.timeout_add(
                120, self.apply_pending_brightness, identity
            )

    def close(self) -> None:
        for source_id in self.pending_timeouts.values():
            self.GLib.source_remove(source_id)
        self.pending_timeouts.clear()
        self.pending_values.clear()
        super().close()


class PowerProfileView(_View):
    def __init__(self, Gtk: Any, GLib: Any, notify: Callable[[], None]):
        super().__init__(Gtk, GLib, notify)
        self.add_title("Power profile", "The selected profile is applied immediately.")
        self.options = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.root.append(self.options)
        self.append_error()
        self.run_worker(self.read_profiles, self.finish_profiles)

    @staticmethod
    def read_profiles():
        listing = subprocess.run(
            ["powerprofilesctl", "list"], capture_output=True, text=True,
            check=False, timeout=3,
        )
        current = subprocess.run(
            ["powerprofilesctl", "get"], capture_output=True, text=True,
            check=False, timeout=3,
        )
        if listing.returncode or current.returncode:
            raise RuntimeError(listing.stderr.strip() or current.stderr.strip() or "Power profiles unavailable")
        choices = [
            name for name in ("performance", "balanced", "power-saver")
            if any(line.strip().lstrip("* ").startswith(name + ":") for line in listing.stdout.splitlines())
        ]
        return choices, current.stdout.strip()

    def finish_profiles(self, result, error) -> None:
        while child := self.options.get_first_child():
            self.options.remove(child)
        if error:
            self.show_error(str(error))
            return
        choices, current = result
        self.current = current
        for profile in choices:
            button = self.Gtk.Button(label=profile.replace("-", " ").title())
            if profile == current:
                button.add_css_class("suggested-action")
            button.set_sensitive(profile != current)
            button.connect("clicked", self.select_profile, profile)
            self.options.append(button)
        if not choices:
            self.show_error("No power profiles are available.")
        else:
            self.show_error("")

    def select_profile(self, _button, profile: str) -> None:
        self.run_worker(
            lambda: self.set_profile(profile),
            self.finish_set_profile,
        )

    @staticmethod
    def set_profile(profile: str):
        result = subprocess.run(
            ["powerprofilesctl", "set", profile], capture_output=True,
            text=True, check=False, timeout=3,
        )
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or f"Could not set {profile}")
        return profile

    def finish_set_profile(self, result, error) -> None:
        if error:
            self.show_error(str(error))
        else:
            self.show_error("")
            self.run_worker(self.read_profiles, self.finish_profiles)


class TimerView(_View):
    def __init__(self, Gtk: Any, GLib: Any, notify: Callable[[], None]):
        super().__init__(Gtk, GLib, notify)
        self.add_title("Timer settings", "Save default changes future resets only.")
        state = panel.load_state("timer")
        preset = int(state.get("preset", panel.TIMER_DEFAULT))
        self.entry = Gtk.Entry()
        self.entry.set_text(f"{preset // 60:02}:{preset % 60:02}")
        self.entry.set_placeholder_text("MM:SS")
        self.root.append(self.entry)
        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        save = Gtk.Button(label="Save default")
        save.connect("clicked", self.save_default)
        actions.append(save)
        reset = Gtk.Button(label="Reset timer")
        reset.connect("clicked", self.reset_timer)
        actions.append(reset)
        self.root.append(actions)
        self.append_error()

    def save_default(self, _button) -> None:
        try:
            seconds = panel.parse_timer_duration(self.entry.get_text())
            panel.save_timer_default(seconds)
        except (OSError, ValueError) as error:
            self.show_error(str(error))
            return
        self.show_error("Default duration saved. The current countdown was not changed.")

    def reset_timer(self, _button) -> None:
        try:
            panel.update("timer", "reset")
        except (OSError, ValueError, RuntimeError) as error:
            self.show_error(str(error))
            return
        self.show_error("Timer reset to the saved default duration.")


def _music_run(*arguments: str, timeout: float = 3.0) -> str:
    result = subprocess.run(
        ["mpc", *arguments],
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "MPD is not available")
    return result.stdout


def _music_seconds(value: str) -> int:
    parts = value.strip().split(":")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        return 0
    return int(parts[0]) * 60 + int(parts[1])


def _read_music_state() -> dict[str, Any]:
    status = _music_run("status")
    lines = status.splitlines()
    state_line = lines[1] if len(lines) > 1 else ""
    # mpc prints volume/repeat/random/single flags on the third line,
    # after the title and playback position lines.
    header = lines[2] if len(lines) > 2 else ""
    metadata_raw = _music_run("--format", "%title%\t%artist%\t%time%", "current").strip()
    metadata = metadata_raw.split("\t", 2)
    title = metadata[0] if metadata else ""
    artist = metadata[1] if len(metadata) > 1 else ""
    duration = _music_seconds(metadata[2]) if len(metadata) > 2 else 0
    volume = 0
    repeat = random = single = False
    for field in header.split():
        if field.startswith("volume:"):
            try:
                volume = max(0, min(100, int(field.split(":", 1)[1].rstrip("%"))))
            except ValueError:
                pass
        elif field.startswith("repeat:"):
            repeat = field.split(":", 1)[1] == "on"
        elif field.startswith("random:"):
            random = field.split(":", 1)[1] == "on"
        elif field.startswith("single:"):
            single = field.split(":", 1)[1] == "on"

    elapsed = 0
    position = None
    playing = "[playing]" in state_line
    paused = "[paused]" in state_line
    match = __import__("re").search(r"#(\d+)/\d+\s+(\d+:\d+)/(\d+:\d+)", state_line)
    if match:
        position = int(match.group(1))
        elapsed = _music_seconds(match.group(2))
        duration = _music_seconds(match.group(3))
    queue_raw = _music_run(
        "--format", "%title%\t%artist%\t%time%", "playlist"
    )
    queue = []
    for item_position, line in enumerate(queue_raw.splitlines(), start=1):
        fields = line.split("\t", 2)
        if len(fields) != 3:
            continue
        queue.append({
            "position": item_position,
            "title": fields[0],
            "artist": fields[1],
            "duration": fields[2],
        })
    repeat_mode = "one" if repeat and single else ("all" if repeat else "off")
    return {
        "playing": playing,
        "paused": paused,
        "title": title,
        "artist": artist,
        "duration": duration,
        "elapsed": elapsed,
        "position": position,
        "volume": volume,
        "random": random,
        "repeat": repeat_mode,
        "queue": queue,
    }


def _nmcli_fields(line: str) -> list[str]:
    fields: list[str] = []
    current: list[str] = []
    escaped = False
    for character in line.rstrip("\r\n"):
        if escaped:
            current.append(character)
            escaped = False
        elif character == "\\":
            escaped = True
        elif character == ":":
            fields.append("".join(current))
            current.clear()
        else:
            current.append(character)
    if escaped:
        current.append("\\")
    fields.append("".join(current))
    return fields


def _nmcli(*arguments: str, timeout: float = 6.0) -> str:
    result = subprocess.run(
        ["nmcli", *arguments],
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "NetworkManager command failed")
    return result.stdout.strip()


def _network_signal_icon(signal: int) -> str:
    if signal >= 80:
        return "󰤨"
    if signal >= 60:
        return "󰤥"
    if signal >= 40:
        return "󰤢"
    if signal >= 20:
        return "󰤟"
    return "󰤯"


def _read_network_state() -> dict[str, Any]:
    radio = _nmcli("radio", "wifi").strip().lower() == "enabled"
    wifi_raw = ""
    if radio:
        try:
            wifi_raw = _nmcli(
                "-t", "-e", "yes", "-f", "IN-USE,SSID,SECURITY,SIGNAL,BSSID",
                "device", "wifi", "list", "--rescan", "no",
            )
        except (OSError, RuntimeError, subprocess.TimeoutExpired):
            # Missing Wi-Fi hardware must not prevent Ethernet controls from working.
            wifi_raw = ""
    wifi: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for line in wifi_raw.splitlines():
        fields = _nmcli_fields(line)
        if len(fields) < 5 or not fields[1]:
            continue
        try:
            signal = max(0, min(100, int(fields[3])))
        except ValueError:
            signal = 0
        entry = {
            "kind": "wifi",
            "ssid": fields[1],
            "security": fields[2] or "Open",
            "signal": signal,
            "bssid": fields[4],
            "connected": fields[0] == "*",
        }
        key = (entry["ssid"], entry["security"])
        if key not in seen:
            seen.add(key)
            wifi.append(entry)
        elif entry["connected"]:
            for previous in wifi:
                if (previous["ssid"], previous["security"]) == key:
                    previous.update(entry)
                    break
    wifi.sort(key=lambda item: (not item["connected"], -item["signal"], item["ssid"].casefold()))

    devices_raw = _nmcli(
        "-t", "-e", "yes", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status"
    )
    devices = []
    for line in devices_raw.splitlines():
        fields = _nmcli_fields(line)
        if len(fields) >= 4:
            devices.append({
                "device": fields[0],
                "type": fields[1],
                "state": fields[2],
                "connection": fields[3],
            })
    ethernet = next(
        (
            {
                "kind": "ethernet",
                "device": item["device"],
                "state": item["state"],
                "connection": item["connection"],
                "connected": item["state"].casefold() == "connected",
            }
            for item in devices
            if item["type"] in {"ethernet", "802-3-ethernet"}
        ),
        None,
    )
    connectivity = "unknown"
    try:
        connectivity = _nmcli("networking", "connectivity", timeout=3).strip().lower()
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        pass

    saved_raw = _nmcli(
        "-t", "-e", "yes", "-f", "UUID,NAME,TYPE,AUTOCONNECT", "connection", "show"
    )
    saved_connections = []
    for line in saved_raw.splitlines():
        fields = _nmcli_fields(line)
        if len(fields) >= 4:
            saved_connections.append({
                "uuid": fields[0],
                "name": fields[1],
                "type": fields[2],
                "autoconnect": fields[3].casefold() == "yes",
            })
    if ethernet is not None:
        try:
            ethernet["ipv4"] = _nmcli(
                "-g", "IP4.ADDRESS", "device", "show", ethernet["device"]
            ).replace("\n", ", ")
        except (OSError, RuntimeError, subprocess.TimeoutExpired):
            ethernet["ipv4"] = ""

    active_raw = _nmcli(
        "-t", "-e", "yes", "-f", "UUID,NAME,TYPE,DEVICE", "connection", "show", "--active"
    )
    active = []
    for line in active_raw.splitlines():
        fields = _nmcli_fields(line)
        if len(fields) >= 4:
            active.append({
                "uuid": fields[0],
                "name": fields[1],
                "type": fields[2],
                "device": fields[3],
            })
    return {
        "wifi_enabled": radio,
        "wifi": wifi,
        "ethernet": ethernet,
        "connectivity": connectivity,
        "saved_connections": saved_connections,
        "active": active,
    }


def _nmcli_connect_wifi(
    ssid: str,
    interface: str,
    password: str,
    autoconnect: bool,
    process_changed: Callable[[subprocess.Popen], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
    ask_password: bool = False,
) -> str:
    command = [
        "nmcli", "--wait", "30", "device", "wifi", "connect", ssid,
        "ifname", interface,
    ]
    if password or ask_password:
        command.insert(1, "--ask")
    master, slave = pty.openpty()
    terminal = termios.tcgetattr(slave)
    terminal[3] &= ~termios.ECHO
    termios.tcsetattr(slave, termios.TCSANOW, terminal)
    process = subprocess.Popen(
        command,
        stdin=slave,
        stdout=slave,
        stderr=slave,
        close_fds=True,
    )
    os.close(slave)
    if process_changed:
        process_changed(process)
    output = bytearray()
    sent = 0
    deadline = time.monotonic() + 35
    prompt = re.compile(rb"(?i)(password|passphrase)[^\r\n:]{0,100}:\s*$")
    try:
        while process.poll() is None:
            if cancelled and cancelled():
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                raise RuntimeError("Connection attempt cancelled")
            if time.monotonic() >= deadline:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                raise TimeoutError("Network did not respond before the connection timeout")
            ready, _, _ = select.select([master], [], [], 0.2)
            if not ready:
                continue
            try:
                chunk = os.read(master, 4096)
            except OSError:
                break
            if not chunk:
                break
            output.extend(chunk)
            tail = bytes(output[-512:])
            if password and sent < 2 and prompt.search(tail):
                os.write(master, password.encode("utf-8") + b"\n")
                sent += 1
        return_code = process.wait(timeout=2)
    finally:
        os.close(master)
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

    if cancelled and cancelled():
        raise RuntimeError("Connection attempt cancelled")
    message = output.decode("utf-8", errors="replace").replace(password, "[redacted]") if password else output.decode("utf-8", errors="replace")
    if return_code:
        if "secrets were required" in message.casefold() or "wrong" in message.casefold() or "password" in message.casefold():
            raise PermissionError("Authentication failed. Check the Wi-Fi password and try again.")
        raise RuntimeError(message.strip() or "Could not connect to the selected Wi-Fi network")

    active_raw = _nmcli(
        "-t", "-e", "yes", "-f", "UUID,NAME,TYPE,DEVICE", "connection", "show", "--active"
    )
    for line in active_raw.splitlines():
        fields = _nmcli_fields(line)
        if len(fields) >= 4 and fields[1] == ssid and fields[2] in {"802-11-wireless", "wifi"}:
            _nmcli("connection", "modify", fields[0], "connection.autoconnect", "yes" if autoconnect else "no")
            return fields[0]
    return "connected"


class NetworkView(_View):
    def __init__(self, Gtk: Any, GLib: Any, notify: Callable[[], None]):
        super().__init__(Gtk, GLib, notify)
        self.updating = False
        self.refresh_pending = False
        self.selected: dict[str, Any] | None = None
        self.network_state: dict[str, Any] = {}
        self.autoconnect_preferences: dict[str, bool] = {}
        self.connect_process: subprocess.Popen | None = None
        self.cancel_requested = threading.Event()
        self.connecting = False
        self.connection_cancellable = False
        self.operation_error = ""
        self.add_title("Network", "Select a connection to inspect it. Selection never connects automatically.")

        panes = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        panes.set_size_request(570, 250)
        self.root.append(panes)
        self.left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        self.left.set_size_request(245, 245)
        panes.append(self.left)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        wifi_label = Gtk.Label(label="Wi-Fi")
        wifi_label.set_xalign(0)
        wifi_label.set_hexpand(True)
        header.append(wifi_label)
        self.wifi_switch = Gtk.Switch()
        self.wifi_switch.connect("notify::active", self.on_wifi_toggle)
        header.append(self.wifi_switch)
        scan_button = Gtk.Button(label="Scan")
        scan_button.connect("clicked", self.scan_networks)
        header.append(scan_button)
        self.left.append(header)

        self.network_list = Gtk.ListBox()
        self.network_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.network_list.connect("row-selected", self.on_network_selected)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(160)
        scroll.set_max_content_height(160)
        scroll.set_child(self.network_list)
        self.left.append(scroll)
        self.ethernet_button = Gtk.Button(label="Ethernet — unavailable")
        self.ethernet_button.set_halign(Gtk.Align.FILL)
        self.ethernet_button.connect("clicked", self.select_ethernet)
        self.left.append(self.ethernet_button)

        self.right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.right.set_size_request(300, 245)
        self.right.set_hexpand(True)
        panes.append(self.right)
        self.details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.right.append(self.details)

        self.progress_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        self.spinner = Gtk.Spinner()
        self.progress_box.append(self.spinner)
        self.progress_label = Gtk.Label(label="Waiting for NetworkManager…")
        self.progress_label.set_xalign(0)
        self.progress_label.set_hexpand(True)
        self.progress_box.append(self.progress_label)
        self.cancel_button = Gtk.Button(label="Cancel")
        self.cancel_button.connect("clicked", self.cancel_connection)
        self.progress_box.append(self.cancel_button)
        self.progress_box.set_visible(True)
        self.spinner.set_visible(False)
        self.cancel_button.set_visible(False)
        self.progress_label.set_text("")
        self.right.append(self.progress_box)

        footer = Gtk.Button(label="Open Network settings")
        footer.set_halign(Gtk.Align.END)
        footer.connect("clicked", self.open_editor)
        self.right.append(footer)
        self.append_error()
        self.refresh()
        self.refresh_source = GLib.timeout_add_seconds(15, self.refresh_tick)

    def refresh_tick(self) -> bool:
        if self.closed:
            return self.GLib.SOURCE_REMOVE
        self.refresh()
        return self.GLib.SOURCE_CONTINUE

    def refresh(self) -> None:
        if self.refresh_pending or self.closed:
            return
        self.refresh_pending = True
        self.run_worker(_read_network_state, self.finish_refresh)

    def finish_refresh(self, result, error) -> None:
        self.refresh_pending = False
        if error:
            self.show_error(f"NetworkManager is unavailable: {error}")
            return
        previous = self.selected
        self.network_state = result
        self.updating = True
        self.wifi_switch.set_active(result["wifi_enabled"])
        self.wifi_switch.set_sensitive(not self.connecting or self.connection_cancellable)
        self.network_list.set_sensitive(result["wifi_enabled"] and not self.connecting)
        ethernet = result["ethernet"]
        if ethernet is None:
            self.ethernet_button.set_label("Ethernet — unavailable")
            self.ethernet_button.set_sensitive(False)
        else:
            self.ethernet_button.set_label(
                f"Ethernet · {ethernet['device']} · {ethernet['state']}"
            )
            self.ethernet_button.set_sensitive(not self.connecting)
        signature = tuple(
            (item["ssid"], item["security"], item["signal"], item["connected"], item["bssid"])
            for item in result["wifi"]
        )
        if signature != getattr(self, "wifi_signature", None):
            while child := self.network_list.get_first_child():
                self.network_list.remove(child)
            self.wifi_rows = []
            for item in result["wifi"]:
                row = self.make_wifi_row(item)
                self.network_list.append(row)
                self.wifi_rows.append((row, item))
            self.wifi_signature = signature
        self.updating = False
        if previous and previous.get("kind") == "wifi":
            match = next(
                (item for item in result["wifi"] if item["ssid"] == previous.get("ssid") and item["security"] == previous.get("security")),
                None,
            )
            if match:
                self.selected = match
        elif previous and previous.get("kind") == "ethernet" and ethernet:
            self.selected = ethernet
        if self.selected is None:
            self.selected = next(
                (item for item in result["wifi"] if item["connected"]),
                ethernet if ethernet and ethernet["connected"] else None,
            )
        self.updating = True
        selected_row = next(
            (row for row, item in getattr(self, "wifi_rows", [])
             if self.selected and self.selected.get("kind") == "wifi"
             and item["ssid"] == self.selected.get("ssid")
             and item["security"] == self.selected.get("security")),
            None,
        )
        if selected_row is not None:
            self.network_list.select_row(selected_row)
        self.updating = False
        self.render_details()
        self.show_error(self.operation_error)

    def make_wifi_row(self, item: dict[str, Any]):
        row = self.Gtk.ListBoxRow()
        row.item = item
        content = self.Gtk.Box(orientation=self.Gtk.Orientation.HORIZONTAL, spacing=7)
        icon = self.Gtk.Label(label=_network_signal_icon(item["signal"]))
        content.append(icon)
        name = self.Gtk.Label(label=item["ssid"])
        name.set_xalign(0)
        name.set_hexpand(True)
        name.set_ellipsize(3)
        content.append(name)
        if item["security"] not in {"", "Open"}:
            lock = self.Gtk.Label(label="󰌾")
            lock.set_tooltip_text(item["security"])
            content.append(lock)
        if item["connected"]:
            connected = self.Gtk.Label(label="✓")
            connected.set_tooltip_text("Connected")
            content.append(connected)
        row.set_child(content)
        return row

    def on_network_selected(self, _list, row) -> None:
        if self.updating or row is None:
            return
        self.selected = row.item
        self.operation_error = ""
        self.render_details()
        self.show_error("")

    def select_ethernet(self, _button) -> None:
        ethernet = self.network_state.get("ethernet")
        if ethernet is None:
            return
        self.selected = ethernet
        self.operation_error = ""
        self.render_details()
        self.show_error("")

    def add_detail_label(self, text: str, title: bool = False) -> None:
        label = self.Gtk.Label(label=text)
        label.set_xalign(0)
        label.set_wrap(True)
        if title:
            label.add_css_class("workstation-popup-title")
        self.details.append(label)

    def render_details(self) -> None:
        while child := self.details.get_first_child():
            self.details.remove(child)
        item = self.selected
        if item is None:
            self.add_detail_label("Select a Wi-Fi network or Ethernet connection.", True)
            return
        if item["kind"] == "ethernet":
            self.render_ethernet_details(item)
            return
        connected = item["connected"]
        connectivity = self.network_state.get("connectivity", "unknown")
        self.add_detail_label(item["ssid"], True)
        self.add_detail_label(f"Security: {item['security']}")
        self.add_detail_label(f"Signal: {_network_signal_icon(item['signal'])} {item['signal']}%")
        if connected:
            if connectivity == "full":
                state = "Connected · Internet available"
            elif connectivity in {"none", "limited", "portal"}:
                state = "Connected · No internet access"
            else:
                state = "Connected · Internet status unknown"
            self.add_detail_label(state)
        else:
            self.add_detail_label("Not connected")

        self.autoconnect = self.Gtk.CheckButton(label="Connect automatically")
        self.autoconnect.set_active(self.connection_autoconnect(item["ssid"]))
        self.autoconnect.connect("toggled", self.on_autoconnect_toggled, item)
        self.autoconnect.set_sensitive(not self.connecting)
        self.details.append(self.autoconnect)

        secure = item["security"] not in {"", "Open"}
        if secure and not connected:
            self.password_entry = self.Gtk.PasswordEntry()
            saved_profile = any(
                profile["name"] == item["ssid"]
                and profile["type"] in {"802-11-wireless", "wifi"}
                for profile in self.network_state.get("saved_connections", [])
            )
            self.password_entry.set_placeholder_text(
                "Password (or leave empty to use saved credentials)"
                if saved_profile else "Wi-Fi password"
            )
            self.password_entry.set_show_peek_icon(True)
            self.password_entry.set_sensitive(not self.connecting)
            self.details.append(self.password_entry)
        else:
            self.password_entry = None

        action = self.Gtk.Button(label="Disconnect" if connected else "Connect")
        action.set_sensitive(not self.connecting and self.network_state.get("wifi_enabled", False))
        action.connect("clicked", self.on_wifi_action, item)
        self.details.append(action)

    def render_ethernet_details(self, item: dict[str, Any]) -> None:
        connected = item["connected"]
        self.add_detail_label("Ethernet", True)
        self.add_detail_label(f"Interface: {item['device']}")
        self.add_detail_label(f"Connection: {item['connection'] or 'Not connected'}")
        self.add_detail_label(f"IPv4: {item.get('ipv4') or 'No IP address'}")
        connectivity = self.network_state.get("connectivity", "unknown")
        if connected and connectivity == "full":
            state = "Connected · Internet available"
        elif connected:
            state = "Connected · No internet access" if connectivity in {"none", "limited", "portal"} else "Connected · Internet status unknown"
        else:
            state = "Disconnected"
        self.add_detail_label(state)
        button = self.Gtk.Button(label="Disconnect" if connected else "Connect")
        button.set_sensitive(not self.connecting)
        button.connect("clicked", self.on_ethernet_action, item)
        self.details.append(button)

    def on_autoconnect_toggled(self, checkbox, item) -> None:
        if self.updating:
            return
        enabled = checkbox.get_active()
        ssid = item["ssid"]
        self.autoconnect_preferences[ssid] = enabled
        active = next(
            (
                connection for connection in self.network_state.get("active", [])
                if connection["type"] in {"802-11-wireless", "wifi"}
                and connection["name"] == ssid
            ),
            None,
        )
        saved = next(
            (
                profile for profile in self.network_state.get("saved_connections", [])
                if profile["type"] in {"802-11-wireless", "wifi"}
                and profile["name"] == ssid
            ),
            None,
        )
        profile_id = active["uuid"] if active else (saved["uuid"] if saved else None)
        if profile_id is None:
            # A brand-new network has no saved connection yet. Keep the user's
            # preference in this view and apply it immediately after connect.
            self.show_error("Automatic connection preference will be saved with this network after connecting.")
            return
        self.run_worker(
            lambda: _nmcli(
                "connection", "modify", profile_id,
                "connection.autoconnect", "yes" if enabled else "no",
            ),
            lambda _result, error: self.finish_autoconnect(error, item, enabled),
        )

    def finish_autoconnect(self, error, item, enabled: bool) -> None:
        if error:
            self.operation_error = str(error)
            self.show_error(self.operation_error)
            return
        self.operation_error = ""
        for profile in self.network_state.get("saved_connections", []):
            if profile["name"] == item["ssid"] and profile["type"] in {"802-11-wireless", "wifi"}:
                profile["autoconnect"] = enabled
        self.show_error("")

    def connection_autoconnect(self, ssid: str) -> bool:
        if ssid in self.autoconnect_preferences:
            return self.autoconnect_preferences[ssid]
        return any(
            profile["name"] == ssid
            and profile["type"] in {"802-11-wireless", "wifi"}
            and profile["autoconnect"]
            for profile in self.network_state.get("saved_connections", [])
        )

    def begin_operation(self, message: str, cancellable: bool = False) -> None:
        self.connecting = True
        self.connection_cancellable = cancellable
        self.operation_error = ""
        self.progress_label.set_text(message)
        self.progress_box.set_visible(True)
        self.spinner.set_visible(True)
        self.cancel_button.set_visible(cancellable)
        self.spinner.start()
        self.wifi_switch.set_sensitive(cancellable)
        self.network_list.set_sensitive(False)
        self.ethernet_button.set_sensitive(False)
        self.render_details()

    def finish_operation(self, result, error) -> None:
        self.connecting = False
        self.connection_cancellable = False
        self.connect_process = None
        self.cancel_requested.clear()
        self.spinner.stop()
        self.progress_label.set_text("")
        self.spinner.set_visible(False)
        self.cancel_button.set_visible(False)
        self.operation_error = str(error) if error else ""
        self.show_error(self.operation_error)
        self.refresh()

    def on_wifi_action(self, _button, item) -> None:
        if item["connected"]:
            self.begin_operation("Disconnecting…")
            def disconnect():
                devices = self._device_snapshot()
                target = next(
                    (device["device"] for device in devices
                     if device["type"] in {"wifi", "802-11-wireless"}
                     and device["state"].casefold() == "connected"),
                    None,
                )
                if target is None:
                    raise RuntimeError("The connected Wi-Fi interface could not be found")
                return _nmcli("device", "disconnect", target)
            self.run_worker(disconnect, self.finish_operation)
            return
        password = self.password_entry.get_text() if self.password_entry else ""
        secure = item["security"] not in {"", "Open"}
        saved_profile = any(
            profile["name"] == item["ssid"]
            and profile["type"] in {"802-11-wireless", "wifi"}
            for profile in self.network_state.get("saved_connections", [])
        )
        if secure and not password and not saved_profile:
            self.show_error("Enter the Wi-Fi password.")
            return
        autoconnect = self.autoconnect.get_active()
        self.begin_operation("Connecting…", cancellable=True)

        def operation():
            wifi_devices = [
                device["device"]
                for device in self._device_snapshot()
                if device["type"] in {"wifi", "802-11-wireless"}
            ]
            if not wifi_devices:
                raise RuntimeError("No Wi-Fi interface is available")
            return _nmcli_connect_wifi(
                item["ssid"], wifi_devices[0], password, autoconnect,
                self.set_connect_process, self.cancel_requested.is_set,
                ask_password=secure,
            )

        self.run_worker(operation, self.finish_operation)

    def _device_snapshot(self):
        raw = _nmcli("-t", "-e", "yes", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status")
        devices = []
        for line in raw.splitlines():
            fields = _nmcli_fields(line)
            if len(fields) >= 4:
                devices.append({"device": fields[0], "type": fields[1], "state": fields[2], "connection": fields[3]})
        return devices

    def set_connect_process(self, process: subprocess.Popen) -> None:
        self.connect_process = process

    def on_ethernet_action(self, _button, item) -> None:
        self.begin_operation("Connecting…" if not item["connected"] else "Disconnecting…")
        if item["connected"]:
            operation = lambda: _nmcli("device", "disconnect", item["device"])
        else:
            operation = lambda: _nmcli("device", "connect", item["device"])
        self.run_worker(operation, self.finish_operation)

    def on_wifi_toggle(self, switch, _pspec) -> None:
        if self.updating:
            return
        enabled = switch.get_active()
        if self.connecting:
            if enabled:
                return
            # Switching Wi-Fi off is an explicit cancellation of an in-flight
            # connection. Terminate nmcli first, then disable the radio.
            self.cancel_requested.set()
            process = self.connect_process
            if process is not None and process.poll() is None:
                process.terminate()
            self.run_worker(
                lambda: _nmcli("radio", "wifi", "off"),
                self.finish_operation,
            )
            return
        self.begin_operation("Turning Wi-Fi on…" if enabled else "Turning Wi-Fi off…")
        self.run_worker(
            lambda: _nmcli("radio", "wifi", "on" if enabled else "off"),
            self.finish_operation,
        )

    def scan_networks(self, _button) -> None:
        if self.connecting or not self.network_state.get("wifi_enabled", False):
            return
        self.begin_operation("Scanning nearby Wi-Fi networks…")
        def scan():
            _nmcli("device", "wifi", "rescan", timeout=8)
            return _read_network_state()
        def finish(result, error):
            self.connecting = False
            self.connection_cancellable = False
            self.spinner.stop()
            self.spinner.set_visible(False)
            self.progress_label.set_text("")
            self.show_error(str(error) if error else "")
            if error is None:
                self.finish_refresh(result, None)
        self.run_worker(scan, finish)

    def cancel_connection(self, _button) -> None:
        self.cancel_requested.set()
        process = self.connect_process
        if process is not None and process.poll() is None:
            process.terminate()
        self.connecting = False
        self.spinner.stop()
        self.progress_label.set_text("")
        self.spinner.set_visible(False)
        self.cancel_button.set_visible(False)
        self.show_error("Connection attempt cancelled.")
        self.refresh()

    def open_editor(self, _button) -> None:
        subprocess.Popen(
            ["nm-connection-editor"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        self.cancel_requested.set()
        process = self.connect_process
        if process is not None and process.poll() is None:
            process.terminate()
        self.GLib.source_remove(self.refresh_source)
        super().close()


class MusicView(_View):
    def __init__(self, Gtk: Any, GLib: Any, notify: Callable[[], None]):
        super().__init__(Gtk, GLib, notify)
        self.updating = False
        self.refresh_pending = False
        self.seek_timeout = 0
        self.volume_timeout = 0
        self.queue_signature = None
        self.queue_rows = {}
        self.last_state = None
        self.add_title("Music", "MPD queue and playback controls.")
        panes = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        panes.set_size_request(570, 190)
        self.root.append(panes)

        self.left_pane = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.left_pane.set_size_request(265, 180)
        panes.append(self.left_pane)
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        heading = Gtk.Label(label="Playlist")
        heading.set_xalign(0)
        heading.set_hexpand(True)
        heading.add_css_class("workstation-popup-title")
        header.append(heading)
        self.jump_button = Gtk.Button(label="Jump to current")
        self.jump_button.connect("clicked", self.jump_to_current)
        header.append(self.jump_button)
        self.left_pane.append(header)

        self.playlist_scroll = Gtk.ScrolledWindow()
        self.playlist_scroll.set_policy(
            Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC
        )
        self.playlist_scroll.set_min_content_height(150)
        self.playlist_scroll.set_max_content_height(150)
        self.playlist_scroll.set_vexpand(False)
        self.playlist = Gtk.ListBox()
        self.playlist.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.playlist.connect("row-selected", self.on_track_selected)
        self.playlist_scroll.set_child(self.playlist)
        self.left_pane.append(self.playlist_scroll)

        separator = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
        panes.append(separator)

        self.right_pane = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.right_pane.set_size_request(280, 180)
        self.right_pane.set_hexpand(True)
        panes.append(self.right_pane)
        self.title_label = Gtk.Label(label="")
        self.title_label.set_xalign(0)
        self.title_label.set_ellipsize(3)
        self.title_label.add_css_class("workstation-popup-title")
        self.right_pane.append(self.title_label)
        self.artist_label = Gtk.Label(label="")
        self.artist_label.set_xalign(0)
        self.artist_label.set_ellipsize(3)
        self.right_pane.append(self.artist_label)

        self.open_rmpc = Gtk.Button(label="Open rmpc")
        self.open_rmpc.set_halign(Gtk.Align.END)
        self.open_rmpc.connect("clicked", self.launch_rmpc)
        self.right_pane.append(self.open_rmpc)

        transport = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self._transport = transport
        self.shuffle_button = Gtk.ToggleButton(label="Shuffle")
        self.shuffle_button.connect("toggled", self.on_shuffle)
        transport.append(self.shuffle_button)
        self.repeat_button = Gtk.Button(label="Repeat: Off")
        self.repeat_button.connect("clicked", self.on_repeat)
        transport.append(self.repeat_button)
        self.previous_button = Gtk.Button(label="Previous")
        self.previous_button.connect("clicked", lambda _button: self.command("prev"))
        transport.append(self.previous_button)
        self.play_button = Gtk.Button(label="▶")
        self.play_button.set_tooltip_text("Play or pause")
        self.play_button.connect("clicked", lambda _button: self.command("toggle"))
        transport.append(self.play_button)
        self.next_button = Gtk.Button(label="Next")
        self.next_button.connect("clicked", lambda _button: self.command("next"))
        transport.append(self.next_button)
        self.right_pane.append(transport)

        progress = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self._progress = progress
        self.seek_scale = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, 0, 100, 1
        )
        self.seek_scale.set_draw_value(False)
        self.seek_scale.connect("value-changed", self.on_seek_changed)
        progress.append(self.seek_scale)
        times = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.elapsed_label = Gtk.Label(label="00:00")
        self.elapsed_label.set_xalign(0)
        self.elapsed_label.set_hexpand(True)
        self.total_label = Gtk.Label(label="00:00")
        self.total_label.set_xalign(1)
        times.append(self.elapsed_label)
        times.append(self.total_label)
        progress.append(times)
        self.right_pane.append(progress)

        volume_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        self._volume_row = volume_row
        volume_icon = Gtk.Label(label="󰕾")
        volume_row.append(volume_icon)
        self.volume_scale = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, 0, 100, 1
        )
        self.volume_scale.set_draw_value(False)
        self.volume_scale.set_hexpand(True)
        self.volume_scale.connect("value-changed", self.on_volume_changed)
        volume_row.append(self.volume_scale)
        self.volume_label = Gtk.Label(label="0%")
        self.volume_label.set_width_chars(4)
        volume_row.append(self.volume_label)
        self.right_pane.append(volume_row)

        self.append_error()
        self.refresh()
        self.refresh_source = GLib.timeout_add_seconds(1, self.refresh_tick)

    @staticmethod
    def format_time(seconds: int) -> str:
        seconds = max(0, seconds)
        return f"{seconds // 60:02}:{seconds % 60:02}"

    def refresh_tick(self) -> bool:
        if self.closed:
            return self.GLib.SOURCE_REMOVE
        self.refresh()
        return self.GLib.SOURCE_CONTINUE

    def refresh(self) -> None:
        if self.refresh_pending or self.closed:
            return
        self.refresh_pending = True
        self.run_worker(_read_music_state, self.finish_refresh)

    def finish_refresh(self, result, error) -> None:
        self.refresh_pending = False
        if error:
            self.show_error(f"MPD is unavailable: {error}")
            self.show_empty_state()
            return
        self.show_error("")
        self.last_state = result
        queue = result["queue"]
        signature = tuple(
            (item["position"], item["title"], item["artist"], item["duration"])
            for item in queue
        )
        if signature != self.queue_signature:
            selected = self.playlist.get_selected_row()
            selected_position = selected.get_index() + 1 if selected else None
            self.updating = True
            while child := self.playlist.get_first_child():
                self.playlist.remove(child)
            self.queue_rows.clear()
            for item in queue:
                self.add_queue_row(item)
            self.queue_signature = signature
            self.updating = False
            self.select_current_row(result["position"] or selected_position)
        self.update_current_pane(result)

    def add_queue_row(self, item: dict[str, Any]) -> None:
        row = self.Gtk.ListBoxRow()
        row_box = self.Gtk.Box(
            orientation=self.Gtk.Orientation.HORIZONTAL, spacing=5
        )
        labels = self.Gtk.Box(
            orientation=self.Gtk.Orientation.VERTICAL, spacing=1
        )
        labels.set_hexpand(True)
        title = self.Gtk.Label(label=item["title"] or "Untitled")
        title.set_xalign(0)
        title.set_ellipsize(3)
        labels.append(title)
        artist = self.Gtk.Label(label=item["artist"])
        artist.set_xalign(0)
        artist.set_ellipsize(3)
        artist.add_css_class("workstation-popup-muted")
        labels.append(artist)
        row_box.append(labels)
        duration = self.Gtk.Label(label=item["duration"])
        duration.set_xalign(1)
        row_box.append(duration)
        row.set_child(row_box)
        row.set_activatable(True)
        row.set_selectable(True)
        if self.last_state and item["position"] == self.last_state.get("position"):
            row.add_css_class("workstation-music-current")
        self.playlist.append(row)
        self.queue_rows[item["position"]] = row

    def select_current_row(self, position) -> None:
        if position in self.queue_rows:
            self.updating = True
            self.playlist.select_row(self.queue_rows[position])
            self.updating = False

    def on_track_selected(self, _list_box, row) -> None:
        if self.updating or row is None:
            return
        position = row.get_index() + 1
        self.command("play", str(position))

    def jump_to_current(self, _button) -> None:
        if not self.last_state:
            return
        position = self.last_state.get("position")
        row = self.queue_rows.get(position)
        if row is None:
            return
        self.updating = True
        self.playlist.select_row(row)
        self.updating = False
        adjustment = self.playlist_scroll.get_vadjustment()
        target = max(0.0, float(row.get_index()) * 40.0)
        adjustment.set_value(min(target, max(0.0, adjustment.get_upper() - adjustment.get_page_size())))

    def show_empty_state(self) -> None:
        if self.queue_signature == ():
            self.update_empty_right()
            return
        self.updating = True
        while child := self.playlist.get_first_child():
            self.playlist.remove(child)
        self.queue_rows.clear()
        self.queue_signature = ()
        self.updating = False
        self.update_empty_right()

    def update_empty_right(self) -> None:
        while child := self.right_pane.get_first_child():
            self.right_pane.remove(child)
        disabled = self.Gtk.Button(label="▶")
        disabled.set_sensitive(False)
        disabled.set_halign(self.Gtk.Align.CENTER)
        disabled.set_valign(self.Gtk.Align.CENTER)
        disabled.set_hexpand(True)
        disabled.set_vexpand(True)
        self.right_pane.append(disabled)

    def update_current_pane(self, state: dict[str, Any]) -> None:
        if not state["queue"]:
            self.update_empty_right()
            return
        if self.title_label.get_parent() is None:
            self.right_pane.remove(self.right_pane.get_first_child())
            self.right_pane.append(self.title_label)
            self.right_pane.append(self.artist_label)
            self.right_pane.append(self.open_rmpc)
            self.right_pane.append(self._transport)
            self.right_pane.append(self._progress)
            self.right_pane.append(self._volume_row)
        for position, row in self.queue_rows.items():
            if position == state.get("position"):
                row.add_css_class("workstation-music-current")
            else:
                row.remove_css_class("workstation-music-current")
        self.title_label.set_text(state["title"] or "Untitled")
        self.artist_label.set_text(state["artist"])
        self.play_button.set_label("Ⅱ" if state["playing"] else "▶")
        self.shuffle_button.set_active(state["random"])
        repeat_labels = {"off": "Repeat: Off", "all": "Repeat: All", "one": "Repeat: One"}
        self.repeat_button.set_label(repeat_labels[state["repeat"]])
        self.elapsed_label.set_text(self.format_time(state["elapsed"]))
        self.total_label.set_text(self.format_time(state["duration"]))
        percent = (
            100.0 * state["elapsed"] / state["duration"]
            if state["duration"] > 0 else 0
        )
        self.updating = True
        self.seek_scale.set_value(percent)
        self.volume_scale.set_value(state["volume"])
        self.volume_label.set_text(f'{state["volume"]}%')
        self.updating = False

    def command(self, *arguments: str) -> None:
        self.run_worker(
            lambda: _music_run(*arguments),
            lambda _result, error: self.finish_command(error),
        )

    def finish_command(self, error) -> None:
        if error:
            self.show_error(str(error))
        else:
            self.show_error("")
        self.refresh()

    def on_shuffle(self, button) -> None:
        if self.updating:
            return
        self.command("random", "on" if button.get_active() else "off")

    def on_repeat(self, _button) -> None:
        state = (self.last_state or {}).get("repeat", "off")
        if state == "off":
            self.run_worker(
                lambda: (_music_run("repeat", "on"), _music_run("single", "off")),
                lambda _result, error: self.finish_command(error),
            )
        elif state == "all":
            self.command("single", "on")
        else:
            self.run_worker(
                lambda: (_music_run("single", "off"), _music_run("repeat", "off")),
                lambda _result, error: self.finish_command(error),
            )

    def on_seek_changed(self, scale) -> None:
        if self.updating or not self.last_state or self.last_state["duration"] <= 0:
            return
        if self.seek_timeout:
            self.GLib.source_remove(self.seek_timeout)
        self.seek_timeout = self.GLib.timeout_add(160, self.apply_seek)

    def apply_seek(self) -> bool:
        self.seek_timeout = 0
        if self.closed:
            return self.GLib.SOURCE_REMOVE
        percent = int(round(self.seek_scale.get_value()))
        self.command("seek", f"{percent}%")
        return self.GLib.SOURCE_REMOVE

    def on_volume_changed(self, scale) -> None:
        if self.updating:
            return
        value = int(round(scale.get_value()))
        self.volume_label.set_text(f"{value}%")
        if self.volume_timeout:
            self.GLib.source_remove(self.volume_timeout)
        self.volume_timeout = self.GLib.timeout_add(120, self.apply_volume)

    def apply_volume(self) -> bool:
        self.volume_timeout = 0
        if self.closed:
            return self.GLib.SOURCE_REMOVE
        value = int(round(self.volume_scale.get_value()))
        self.command("volume", str(value))
        return self.GLib.SOURCE_REMOVE

    def launch_rmpc(self, _button) -> None:
        subprocess.Popen(
            ["kitty", "--title", "Music", "--", "rmpc"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        self.GLib.source_remove(self.refresh_source)
        if self.seek_timeout:
            self.GLib.source_remove(self.seek_timeout)
        if self.volume_timeout:
            self.GLib.source_remove(self.volume_timeout)
        super().close()


class RecordingView(_View):
    QUALITY_KEYS = ("720p30", "1080p30", "1080p60", "1440p30")

    def __init__(self, Gtk: Any, GLib: Any, notify: Callable[[], None]):
        super().__init__(Gtk, GLib, notify)
        self.add_title("Screen recording", "Wayland recording runs on the configured main display.")
        self.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.root.append(self.content)
        self.append_error()
        self.run_worker(self.read_initial_state, self.finish_initial_state)

    @staticmethod
    def read_initial_state():
        settings = recording.load_settings()
        active = recording.is_active()
        status = None
        if active:
            try:
                status = json.loads(recording.STAMP.read_text(encoding="utf-8"))
            except (OSError, ValueError, TypeError):
                status = {}
        return settings, active, status

    def finish_initial_state(self, result, error) -> None:
        if error:
            self.show_error(f"Could not load recording state: {error}")
            settings = recording.default_settings()
            active, status = False, None
        else:
            settings, active, status = result
            self.show_error("")
        while child := self.content.get_first_child():
            self.content.remove(child)
        if active:
            paused = bool((status or {}).get("paused"))
            countdown = (status or {}).get("countdown")
            label = self.Gtk.Label(
                label=(
                    f"Starting in {countdown} seconds"
                    if countdown else ("Recording is paused" if paused else "Recording is active")
                )
            )
            label.set_xalign(0)
            self.content.append(label)
            actions = self.Gtk.Box(orientation=self.Gtk.Orientation.HORIZONTAL, spacing=8)
            pause = self.Gtk.Button(label="Resume" if paused else "Pause")
            pause.connect("clicked", self.change_pause, not paused)
            actions.append(pause)
            stop = self.Gtk.Button(label="Stop and save")
            stop.add_css_class("destructive-action")
            stop.connect("clicked", self.stop_and_save)
            actions.append(stop)
            self.content.append(actions)
            return

        description = self.Gtk.Label(label="Settings apply to the next recording.")
        description.set_xalign(0)
        description.add_css_class("workstation-popup-muted")
        self.content.append(description)

        self.microphone = self.Gtk.CheckButton(label="Record microphone")
        self.microphone.set_active(bool(settings["record_microphone"]))
        self.content.append(self.microphone)
        self.system_audio = self.Gtk.CheckButton(label="Record system output")
        self.system_audio.set_active(bool(settings["record_system_audio"]))
        self.content.append(self.system_audio)

        quality_row = self.Gtk.Box(orientation=self.Gtk.Orientation.HORIZONTAL, spacing=8)
        quality_label = self.Gtk.Label(label="Quality")
        quality_label.set_xalign(0)
        quality_label.set_hexpand(True)
        quality_row.append(quality_label)
        self.quality = self.Gtk.DropDown.new_from_strings(
            [recording.QUALITY_PRESETS[key]["label"] for key in self.QUALITY_KEYS]
        )
        self.quality.set_selected(self.QUALITY_KEYS.index(settings["quality"]))
        quality_row.append(self.quality)
        self.content.append(quality_row)

        self.countdown = self.Gtk.CheckButton(label="Start after a 3-second countdown")
        self.countdown.set_active(bool(settings["countdown"]))
        self.content.append(self.countdown)

        output_label = self.Gtk.Label(label="Output folder")
        output_label.set_xalign(0)
        self.content.append(output_label)
        self.output_dir = self.Gtk.Entry()
        self.output_dir.set_hexpand(True)
        self.output_dir.set_text(settings["output_dir"])
        self.output_dir.set_tooltip_text("Absolute path; ~ is expanded to the home directory.")
        self.content.append(self.output_dir)

        save_row = self.Gtk.Box(orientation=self.Gtk.Orientation.HORIZONTAL, spacing=8)
        save = self.Gtk.Button(label="Save settings")
        save.connect("clicked", self.save_settings)
        save_row.append(save)
        record_region = self.Gtk.Button(label="Record region")
        record_region.add_css_class("suggested-action")
        record_region.connect("clicked", self.start_recording, "region")
        save_row.append(record_region)
        record_screen = self.Gtk.Button(label="Record main display")
        record_screen.connect("clicked", self.start_recording, "screen")
        save_row.append(record_screen)
        self.content.append(save_row)

    def current_settings(self) -> dict[str, Any]:
        selected = self.quality.get_selected()
        if selected >= len(self.QUALITY_KEYS):
            raise ValueError("Select a recording quality preset.")
        return {
            "record_microphone": self.microphone.get_active(),
            "record_system_audio": self.system_audio.get_active(),
            "quality": self.QUALITY_KEYS[selected],
            "countdown": self.countdown.get_active(),
            "output_dir": self.output_dir.get_text().strip(),
        }

    def save_settings(self, _button) -> bool:
        try:
            data = recording.save_settings(self.current_settings())
            recording.ensure_output_directory(data["output_dir"])
        except (OSError, RuntimeError, ValueError) as error:
            self.show_error(str(error))
            return False
        self.show_error("Recording settings saved.")
        return True

    def start_recording(self, _button, mode: str) -> None:
        if not self.save_settings(None):
            return
        window = self.root.get_root()
        if window is not None:
            window.close()
        threading.Thread(
            target=self.start_worker,
            args=(mode,),
            name="workstation-recording-start",
            daemon=True,
        ).start()

    @staticmethod
    def start_worker(mode: str) -> None:
        try:
            recording.start(mode)
        except (OSError, RuntimeError, ValueError, InterruptedError, subprocess.TimeoutExpired) as error:
            subprocess.run(
                ["notify-send", "Screen recording", str(error)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )

    def change_pause(self, _button, paused: bool) -> None:
        self.run_worker(
            lambda: recording.set_pause(paused),
            lambda _result, error: self.finish_operation(error, "Pause state updated."),
        )

    def stop_and_save(self, button) -> None:
        button.set_sensitive(False)
        button.set_label("Saving…")
        self.run_worker(
            recording.stop,
            lambda _result, error: self.finish_operation(error, "Recording saved."),
        )

    def finish_operation(self, error, success: str) -> None:
        if error:
            self.show_error(str(error))
        else:
            self.show_error(success)
        self.run_worker(self.read_initial_state, self.finish_initial_state)


class CalendarView(_View):
    def __init__(self, Gtk: Any, GLib: Any, notify: Callable[[], None]):
        super().__init__(Gtk, GLib, notify)
        self.current_month = date.today().replace(day=1)
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        previous = Gtk.Button(label="‹")
        previous.connect("clicked", self.change_month, -1)
        header.append(previous)
        self.month_label = Gtk.Label(label="")
        self.month_label.set_hexpand(True)
        self.month_label.add_css_class("workstation-popup-title")
        header.append(self.month_label)
        following = Gtk.Button(label="›")
        following.connect("clicked", self.change_month, 1)
        header.append(following)
        self.root.append(header)
        self.grid = Gtk.Grid()
        self.grid.set_row_spacing(5)
        self.grid.set_column_spacing(8)
        self.root.append(self.grid)
        self.render()

    def change_month(self, _button, delta: int) -> None:
        year, month = self.current_month.year, self.current_month.month + delta
        if month < 1:
            year, month = year - 1, 12
        elif month > 12:
            year, month = year + 1, 1
        self.current_month = date(year, month, 1)
        self.render()
        self.notify_content_changed()

    def render(self) -> None:
        while child := self.grid.get_first_child():
            self.grid.remove(child)
        month_names = (
            "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December",
        )
        self.month_label.set_text(
            f"{month_names[self.current_month.month - 1]} {self.current_month.year}"
        )
        for column, day_name in enumerate(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")):
            label = self.Gtk.Label(label=day_name)
            label.add_css_class("workstation-popup-muted")
            label.set_size_request(34, 26)
            self.grid.attach(label, column, 0, 1, 1)
        today = date.today()
        weeks = month_calendar.Calendar(firstweekday=0).monthdayscalendar(
            self.current_month.year, self.current_month.month
        )
        for row, week in enumerate(weeks, start=1):
            for column, day_number in enumerate(week):
                if day_number == 0:
                    label = self.Gtk.Label(label="")
                else:
                    label = self.Gtk.Label(label=str(day_number))
                    label.set_size_request(34, 30)
                    if (
                        self.current_month.year == today.year
                        and self.current_month.month == today.month
                        and day_number == today.day
                    ):
                        label.add_css_class("workstation-calendar-today")
                self.grid.attach(label, column, row, 1, 1)


def build_audio_output_view(Gtk, GLib, Pango, notify):
    view = AudioView(Gtk, GLib, notify, "volume")
    return view.root, view.close


def build_microphone_view(Gtk, GLib, Pango, notify):
    view = AudioView(Gtk, GLib, notify, "mic")
    return view.root, view.close


def build_brightness_view(Gtk, GLib, Pango, notify):
    view = BrightnessView(Gtk, GLib, notify)
    return view.root, view.close


def build_power_profile_view(Gtk, GLib, Pango, notify):
    view = PowerProfileView(Gtk, GLib, notify)
    return view.root, view.close


def build_timer_view(Gtk, GLib, Pango, notify):
    view = TimerView(Gtk, GLib, notify)
    return view.root, view.close


def build_network_view(Gtk, GLib, Pango, notify):
    view = NetworkView(Gtk, GLib, notify)
    return view.root, view.close


def build_music_view(Gtk, GLib, Pango, notify):
    view = MusicView(Gtk, GLib, notify)
    return view.root, view.close


def build_recording_view(Gtk, GLib, Pango, notify):
    view = RecordingView(Gtk, GLib, notify)
    return view.root, view.close


def build_calendar_view(Gtk, GLib, Pango, notify):
    view = CalendarView(Gtk, GLib, notify)
    return view.root, view.close
