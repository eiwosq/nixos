"""Tests for the per-session Waybar popup Unix-socket transport."""

from __future__ import annotations

import os
from pathlib import Path
import socket
import stat
import sys
import tempfile
import threading
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "waybar"))

from popup_protocol import MAX_MESSAGE_BYTES, PopupProtocolError, decode_response, encode_request  # noqa: E402
from popup_transport import (  # noqa: E402
    PopupManagerAlreadyRunning,
    PopupManagerUnavailable,
    PopupSocketServer,
    PopupTransportError,
    request_manager,
    socket_path,
)


VALID_ENV = {
    "WAYBAR_OUTPUT_NAME": "DP-1",
    "WAYBAR_MODULE_NAME": "custom/bluetooth",
    "WAYBAR_OUTPUT_X": "-1920",
    "WAYBAR_OUTPUT_Y": "0",
    "WAYBAR_OUTPUT_WIDTH": "1920",
    "WAYBAR_OUTPUT_HEIGHT": "1080",
    "WAYBAR_MODULE_X": "-1840",
    "WAYBAR_MODULE_Y": "1048",
    "WAYBAR_MODULE_WIDTH": "64",
    "WAYBAR_MODULE_HEIGHT": "25",
}


@unittest.skipUnless(hasattr(socket, "SO_PEERCRED"), "Linux Unix peer credentials are required")
class PopupSocketTransportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.runtime_dir = Path(self.temp.name)
        self.runtime_dir.chmod(0o700)

    def tearDown(self):
        self.temp.cleanup()

    def request(self):
        return encode_request("diagnostic", VALID_ENV)

    def test_server_creates_private_socket_and_runtime_directory(self):
        server = PopupSocketServer(self.runtime_dir)
        try:
            path = server.open()
            info = path.lstat()
            self.assertTrue(stat.S_ISSOCK(info.st_mode))
            self.assertEqual(info.st_uid, os.getuid())
            self.assertEqual(stat.S_IMODE(info.st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)
        finally:
            server.close()

    def test_request_round_trip_reaches_handler(self):
        received = []
        server = PopupSocketServer(self.runtime_dir)
        path = server.open()
        worker = threading.Thread(
            target=server.serve_once,
            args=(lambda request: received.append(request) or "opened",),
            daemon=True,
        )
        worker.start()
        try:
            response = request_manager(self.request(), runtime_dir=self.runtime_dir)
            worker.join(timeout=2)
            self.assertFalse(worker.is_alive())
            self.assertEqual(response, {"version": 1, "ok": True, "result": "opened"})
            self.assertEqual(len(received), 1)
            self.assertEqual(received[0]["view"], "diagnostic")
            self.assertEqual(received[0]["anchor"]["output_name"], "DP-1")
        finally:
            server.close()

    def test_second_server_refuses_active_socket(self):
        first = PopupSocketServer(self.runtime_dir)
        first.open()
        second = PopupSocketServer(self.runtime_dir)
        try:
            with self.assertRaises(PopupManagerAlreadyRunning):
                second.open()
        finally:
            second.close()
            first.close()

    def test_stale_socket_is_removed_and_replaced(self):
        path = socket_path(self.runtime_dir, create=True)
        stale = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        stale.bind(os.fspath(path))
        stale.close()

        server = PopupSocketServer(self.runtime_dir)
        try:
            server.open()
            self.assertTrue(stat.S_ISSOCK(path.lstat().st_mode))
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        finally:
            server.close()

    def test_regular_file_at_socket_path_is_never_removed(self):
        path = socket_path(self.runtime_dir, create=True)
        path.write_text("keep me", encoding="utf-8")
        server = PopupSocketServer(self.runtime_dir)
        with self.assertRaisesRegex(PopupTransportError, "non-socket"):
            server.open()
        self.assertEqual(path.read_text(encoding="utf-8"), "keep me")

    def test_runtime_directory_symlink_is_rejected(self):
        target = self.runtime_dir / "target"
        target.mkdir(mode=0o700)
        link = self.runtime_dir / "linked-runtime"
        link.symlink_to(target, target_is_directory=True)
        with self.assertRaisesRegex(PopupTransportError, "symlink"):
            socket_path(link, create=True)

    def test_malformed_request_gets_protocol_error_response(self):
        server = PopupSocketServer(self.runtime_dir)
        path = server.open()
        worker = threading.Thread(
            target=server.serve_once,
            args=(lambda _request: "opened",),
            daemon=True,
        )
        worker.start()
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            client.connect(os.fspath(path))
            client.sendall(b"{not-json}\n")
            client.shutdown(socket.SHUT_WR)
            data = bytearray()
            client.settimeout(2)
            while b"\n" not in data:
                chunk = client.recv(1024)
                if not chunk:
                    break
                data.extend(chunk)
            response = decode_response(bytes(data))
            worker.join(timeout=2)
            self.assertFalse(response["ok"])
            self.assertIn("valid UTF-8 JSON", response["error"])
        finally:
            client.close()
            server.close()


    def test_handler_error_is_returned_without_control_characters(self):
        server = PopupSocketServer(self.runtime_dir)
        path = server.open()
        worker = threading.Thread(
            target=server.serve_once,
            args=(lambda _request: (_ for _ in ()).throw(ValueError("bad\\ninput\\tvalue")),),
            daemon=True,
        )
        worker.start()
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            client.connect(os.fspath(path))
            client.sendall(self.request())
            client.shutdown(socket.SHUT_WR)
            data = bytearray()
            client.settimeout(2)
            while b"\\n" not in data:
                chunk = client.recv(1024)
                if not chunk:
                    break
                data.extend(chunk)
            response = decode_response(bytes(data))
            worker.join(timeout=2)
            self.assertFalse(response["ok"])
            self.assertEqual(response["error"], "bad input value")
        finally:
            client.close()
            server.close()


    def test_oversized_request_is_rejected_before_connecting(self):
        with self.assertRaisesRegex(PopupProtocolError, "maximum message size"):
            request_manager(b"x" * (MAX_MESSAGE_BYTES + 1), runtime_dir=self.runtime_dir)

    def test_client_times_out_if_manager_does_not_reply(self):
        server = PopupSocketServer(self.runtime_dir, timeout=1.0)
        server.open()
        worker = threading.Thread(
            target=server.serve_once,
            args=(lambda _request: (time.sleep(0.25) or "opened"),),
            daemon=True,
        )
        worker.start()
        try:
            with self.assertRaisesRegex(PopupTransportError, "timed out"):
                request_manager(self.request(), runtime_dir=self.runtime_dir, timeout=0.05)
        finally:
            server.close()
            worker.join(timeout=2)

    def test_client_reports_missing_manager(self):
        with self.assertRaises(PopupManagerUnavailable):
            request_manager(self.request(), runtime_dir=self.runtime_dir)

    def test_close_removes_only_the_socket_owned_by_this_instance(self):
        server = PopupSocketServer(self.runtime_dir)
        path = server.open()
        # Replace the owned socket path with an unrelated regular file. close()
        # must not remove a path it no longer owns.
        path.unlink()
        path.write_text("not the manager socket", encoding="utf-8")
        server.close()

        self.assertTrue(path.is_file())
        self.assertEqual(path.read_text(encoding="utf-8"), "not the manager socket")


if __name__ == "__main__":
    unittest.main()
