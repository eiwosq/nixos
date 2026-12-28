"""Tests for the GTK4 music popup's MPD parsing helpers."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "waybar"))
sys.path.insert(0, str(ROOT / "scripts" / "wayland"))

import system_views  # noqa: E402


class MusicParsingTests(unittest.TestCase):
    def test_duration_parser_accepts_minute_second_values(self):
        self.assertEqual(system_views._music_seconds("0:00"), 0)
        self.assertEqual(system_views._music_seconds("3:45"), 225)
        self.assertEqual(system_views._music_seconds("100:01"), 6001)

    def test_duration_parser_rejects_malformed_values(self):
        for value in ("", "3", "3:4", "-1:20", "bad:10", "1:2:3"):
            with self.subTest(value=value):
                self.assertEqual(system_views._music_seconds(value), 0)

    def test_state_parser_preserves_current_song_queue_and_repeat_modes(self):
        outputs = [
            "volume: 47% repeat: on random: off single: on consume: off\n"
            "[playing] #2/3  0:35/3:20 (17%)\n"
            "volume: 47% repeat: on random: off single: on consume: off\n",
            "Second song\tArtist B\t3:20\n",
            "First song\tArtist A\t2:50\n"
            "Second song\tArtist B\t3:20\n"
            "Third song\tArtist C\t4:05\n",
        ]
        with patch.object(system_views, "_music_run", side_effect=outputs) as run:
            state = system_views._read_music_state()

        self.assertTrue(state["playing"])
        self.assertFalse(state["paused"])
        self.assertEqual(state["title"], "Second song")
        self.assertEqual(state["artist"], "Artist B")
        self.assertEqual(state["elapsed"], 35)
        self.assertEqual(state["duration"], 200)
        self.assertEqual(state["position"], 2)
        self.assertEqual(state["volume"], 47)
        self.assertEqual(state["repeat"], "one")
        self.assertFalse(state["random"])
        self.assertEqual([row["position"] for row in state["queue"]], [1, 2, 3])
        self.assertEqual(run.call_count, 3)

    def test_state_parser_handles_an_empty_paused_playlist(self):
        outputs = [
            "volume: 0% repeat: off random: on single: off consume: off\n"
            "[paused]\n",
            "\n",
            "\n",
        ]
        with patch.object(system_views, "_music_run", side_effect=outputs):
            state = system_views._read_music_state()

        self.assertFalse(state["playing"])
        self.assertTrue(state["paused"])
        self.assertIsNone(state["position"])
        self.assertEqual(state["queue"], [])
        self.assertEqual(state["repeat"], "off")
        self.assertTrue(state["random"])


if __name__ == "__main__":
    unittest.main()
