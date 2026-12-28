#!/usr/bin/env python3
"""GTK4 views for small system controls in the shared Waybar popup manager."""

from __future__ import annotations

import calendar as month_calendar
import json
from datetime import date
import subprocess
import threading
from typing import Any, Callable

import audio
import brightness
import panel
import recording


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
            note = Gtk.Label(label="Live input level: unavailable")
            note.set_xalign(0)
            note.add_css_class("workstation-popup-muted")
            note.set_tooltip_text(
                "The current PipeWire backend does not expose a real-time input amplitude meter. "
                "No simulated activity is shown."
            )
            self.root.append(note)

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
    header = lines[0] if lines else ""
    state_line = lines[1] if len(lines) > 1 else ""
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


def build_music_view(Gtk, GLib, Pango, notify):
    view = MusicView(Gtk, GLib, notify)
    return view.root, view.close


def build_recording_view(Gtk, GLib, Pango, notify):
    view = RecordingView(Gtk, GLib, notify)
    return view.root, view.close


def build_calendar_view(Gtk, GLib, Pango, notify):
    view = CalendarView(Gtk, GLib, notify)
    return view.root, view.close
