"""Tests for Sway lock and display-power command wiring."""

import importlib.util
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/sway/lock_session.py"
SPEC = importlib.util.spec_from_file_location("lock_session", SCRIPT)
lock_session = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(lock_session)


class LockSessionTests(unittest.TestCase):
    def test_swaylock_waits_for_compositor_lock_readiness(self):
        self.assertEqual(
            lock_session.swaylock_arguments(7, "282C34"),
            ["swaylock", "--ready-fd", "7", "--color", "282C34"],
        )

    def test_display_timeout_starts_at_sixty_seconds(self):
        self.assertEqual(
            lock_session.display_idle_arguments(),
            [
                "swayidle", "-w",
                "timeout", "60", 'swaymsg "output * power off"',
                "resume", 'swaymsg "output * power on"',
                "after-resume", 'swaymsg "output * power on"',
            ],
        )

    def test_non_positive_display_timeout_is_rejected(self):
        for timeout in (0, -1):
            with self.subTest(timeout=timeout):
                with self.assertRaises(ValueError):
                    lock_session.display_idle_arguments(timeout)

    def test_logind_readiness_notification_is_sent(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "notify.sock")
            server = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
            try:
                server.bind(path)
                server.settimeout(1)
                with patch.dict("os.environ", {"NOTIFY_SOCKET": path}):
                    lock_session.notify_systemd_ready()
                self.assertEqual(
                    server.recv(256),
                    b"READY=1\nSTATUS=Sway session is locked",
                )
            finally:
                server.close()

    def test_display_power_command_uses_sway_output_power(self):
        with patch.object(lock_session.subprocess, "run") as command:
            command.return_value.returncode = 0
            self.assertTrue(lock_session.set_displays_power("off"))
            command.assert_called_once_with(
                ["swaymsg", "output * power off"],
                check=False,
                capture_output=True,
                text=True,
                timeout=5,
            )

    def test_invalid_display_power_state_is_rejected(self):
        with self.assertRaises(ValueError):
            lock_session.set_displays_power("toggle")


if __name__ == "__main__":
    unittest.main()
