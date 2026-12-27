"""Tests for the Waybar music status formatter."""

import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("waybar_music", ROOT / "scripts/waybar/music.py")
music = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(music)


class MusicDisplayTests(unittest.TestCase):
    def test_no_player_or_stopped_player_keeps_no_track_widget_visible(self):
        self.assertEqual(music.payload([])["text"], "󰝚 No track")
        self.assertEqual(
            music.payload([{"player": "mpd", "status": "stopped", "title": "", "artist": "", "album": ""}])["text"],
            "󰝚 No track",
        )

    def test_playing_player_is_preferred_over_paused_player(self):
        records = [
            {"player": "mpd", "status": "paused", "title": "Paused", "artist": "A", "album": ""},
            {"player": "mpv", "status": "playing", "title": "Playing", "artist": "B", "album": ""},
        ]
        self.assertEqual(music.choose_player(records)["player"], "mpv")

    def test_paused_track_remains_visible(self):
        result = music.payload([
            {"player": "mpd", "status": "paused", "title": "Track", "artist": "Artist", "album": "Album"}
        ])
        self.assertEqual(result["text"], "Ⅱ Track")
        self.assertIn("Artist", result["tooltip"])
        self.assertEqual(result["class"], "paused")

    def test_unicode_truncation_uses_display_cell_width(self):
        self.assertEqual(music.truncate_cells("1234567890123", 12), "12345678901…")
        self.assertEqual(music.truncate_cells("漢字漢字漢字漢字", 12), "漢字漢字漢…")
        self.assertLessEqual(
            sum(music.cell_width(character) for character in music.truncate_cells("漢字漢字漢字漢字", 12)),
            12,
        )


if __name__ == "__main__":
    unittest.main()
