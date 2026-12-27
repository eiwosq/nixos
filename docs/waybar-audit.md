## Waybar refinement and package-scope audit — 2026-12-27

The latest review inspected `home/waybar.nix`, `scripts/waybar/status.py`, `scripts/waybar/music.py`, the corresponding tests, active Home Manager imports and legacy `home/media.nix`.

Completed in the repository:
- Waybar layout and module order were refined; a dedicated MPRIS renderer keeps a visible "No track" state, prefers a playing player, shows paused tracks and handles double-width Unicode.
- Music click toggles playback, middle-click stops, right-click opens rmpc and the wheel adjusts player volume.
- Microphone controls toggle mute, open the source menu and expose advanced controls; phone, calendar and power-profile actions are connected.
- Waybar tray overflow and recording status are connected to the active configuration.

Not implemented in the current source:
- CPU and memory still use stock Waybar modules with plain formats; no custom threshold/color indicator exists.
- Docker status still displays the number of running containers. It is hidden when zero, opens Lazydocker on click.
- Network throughput still uses stock `bandwidthDownBytesCompact` / `bandwidthUpBytesCompact` placeholders; no custom formatter is present.
- No additional standalone multimedia package module has been added. `home/media.nix` remains excluded from active imports.

Tests currently present:
- `tests/test_waybar.py` covers panel timer/stopwatch and recorder/runner behavior.
- `tests/test_waybar_music.py` covers no-track, player choice, paused tracks and Unicode width.
- No `tests/test_waybar_resources.py` is present.

Validation note: source contents and imports were inspected. No tests or Nix evaluation were executed in this audit.

Legacy `home/media.nix` package entries (not active): rmpc mpd-mpris parabolic yt-dlp handbrake ffmpeg flameshot maim shotcut gimp nsxiv capture.
