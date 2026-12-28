#!/usr/bin/env python3
"""Secure per-session Unix-socket transport for the Waybar popup manager."""

from __future__ import annotations

import errno
import os
from pathlib import Path
import socket
import stat
import struct
from typing import Any, Callable

from popup_protocol import (
    MAX_MESSAGE_BYTES,
    PopupProtocolError,
    decode_request,
    decode_response,
    encode_response,
)

SOCKET_DIRECTORY = "workstation-waybar-popup"
SOCKET_FILENAME = "control.sock"
DEFAULT_TIMEOUT = 1.5
ACCEPT_TIMEOUT = 0.25
_READ_CHUNK_SIZE = 4096
_STALE_SOCKET_ERRNOS = {errno.ECONNREFUSED, errno.ENOENT}


class PopupTransportError(RuntimeError):
    """Base exception for local popup-manager transport errors."""


class PopupManagerUnavailable(PopupTransportError):
    """Raised when no manager is listening at the per-session socket."""


class PopupManagerAlreadyRunning(PopupTransportError):
    """Raised when another manager owns the socket."""


class PopupPeerRejected(PopupTransportError):
    """Raised when a local client is not owned by the current user."""


class PopupRemoteError(PopupTransportError):
    """Raised when the manager returns a protocol-level error."""


def _current_uid() -> int:
    if not hasattr(os, "getuid"):
        raise PopupTransportError("popup manager transport requires a Unix platform")
    return os.getuid()


def _secure_directory(path: Path, *, create: bool) -> None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        if not create:
            raise PopupManagerUnavailable(f"popup runtime directory does not exist: {path}") from None
        try:
            path.mkdir(mode=0o700)
        except FileExistsError:
            pass
        except OSError as error:
            raise PopupTransportError(f"cannot create popup runtime directory: {error}") from error
        info = path.lstat()

    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise PopupTransportError(f"popup runtime path is not a real directory: {path}")
    if info.st_uid != _current_uid():
        raise PopupTransportError(f"popup runtime directory is not owned by the current user: {path}")

    permissions = stat.S_IMODE(info.st_mode)
    if permissions & 0o077:
        try:
            path.chmod(0o700)
        except OSError as error:
            raise PopupTransportError(f"cannot secure popup runtime directory: {error}") from error
        refreshed = path.lstat()
        if (
            stat.S_ISLNK(refreshed.st_mode)
            or not stat.S_ISDIR(refreshed.st_mode)
            or refreshed.st_uid != _current_uid()
            or stat.S_IMODE(refreshed.st_mode) != 0o700
        ):
            raise PopupTransportError(f"popup runtime directory could not be secured: {path}")


def socket_path(runtime_dir: str | os.PathLike[str] | None = None, *, create: bool = False) -> Path:
    """Return the verified socket path below XDG_RUNTIME_DIR."""

    raw = os.fspath(runtime_dir) if runtime_dir is not None else os.environ.get("XDG_RUNTIME_DIR")
    if not raw:
        raise PopupTransportError("XDG_RUNTIME_DIR is not set")
    runtime = Path(raw)
    if not runtime.is_absolute():
        raise PopupTransportError("XDG_RUNTIME_DIR must be an absolute path")
    try:
        canonical_runtime = runtime.resolve(strict=True)
    except OSError as error:
        raise PopupTransportError(f"cannot resolve XDG_RUNTIME_DIR: {error}") from error
    if canonical_runtime != runtime:
        raise PopupTransportError("XDG_RUNTIME_DIR must not contain symlink components")

    _secure_directory(runtime, create=False)
    directory = runtime / SOCKET_DIRECTORY
    _secure_directory(directory, create=create)
    return directory / SOCKET_FILENAME


def _verify_socket_file(path: Path) -> os.stat_result:
    try:
        info = path.lstat()
    except FileNotFoundError:
        raise PopupManagerUnavailable(f"popup manager socket does not exist: {path}") from None
    except OSError as error:
        raise PopupTransportError(f"cannot inspect popup manager socket: {error}") from error
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISSOCK(info.st_mode):
        raise PopupTransportError(f"popup control path is not a Unix socket: {path}")
    if info.st_uid != _current_uid():
        raise PopupTransportError("popup control socket is not owned by the current user")
    if stat.S_IMODE(info.st_mode) != 0o600:
        raise PopupTransportError("popup control socket permissions must be 0600")
    return info


def _remove_stale_socket(path: Path) -> None:
    try:
        before = path.lstat()
    except FileNotFoundError:
        return
    if stat.S_ISLNK(before.st_mode) or not stat.S_ISSOCK(before.st_mode):
        raise PopupTransportError(f"refusing to replace a non-socket popup path: {path}")
    if before.st_uid != _current_uid():
        raise PopupTransportError("refusing to replace a socket owned by another user")

    probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        probe.settimeout(0.15)
        try:
            probe.connect(os.fspath(path))
        except OSError as error:
            if error.errno not in _STALE_SOCKET_ERRNOS:
                raise PopupTransportError(f"cannot determine whether popup socket is stale: {error}") from error
        else:
            raise PopupManagerAlreadyRunning("a popup manager is already listening")
    finally:
        probe.close()

    try:
        after = path.lstat()
    except FileNotFoundError:
        return
    if (
        not stat.S_ISSOCK(after.st_mode)
        or after.st_uid != _current_uid()
        or (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino)
    ):
        raise PopupTransportError("popup socket changed while checking for a stale endpoint")
    try:
        path.unlink()
    except FileNotFoundError:
        return
    except OSError as error:
        raise PopupTransportError(f"cannot remove stale popup socket: {error}") from error


def _read_frame(connection: socket.socket, *, timeout: float) -> bytes:
    connection.settimeout(timeout)
    data = bytearray()
    while len(data) <= MAX_MESSAGE_BYTES:
        try:
            chunk = connection.recv(min(_READ_CHUNK_SIZE, MAX_MESSAGE_BYTES + 1 - len(data)))
        except socket.timeout:
            raise PopupTransportError("popup socket response timed out") from None
        except OSError as error:
            raise PopupTransportError(f"popup socket read failed: {error}") from error
        if not chunk:
            raise PopupTransportError("popup socket closed before sending a complete message")
        data.extend(chunk)
        if b"\n" in chunk:
            return bytes(data)
    raise PopupProtocolError("popup socket message exceeds the maximum size")


def _peer_uid(connection: socket.socket) -> int:
    if not hasattr(socket, "SO_PEERCRED"):
        raise PopupTransportError("this platform does not support Unix peer credentials")
    try:
        credentials = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
    except OSError as error:
        raise PopupTransportError(f"cannot verify popup client credentials: {error}") from error
    _pid, uid, _gid = struct.unpack("3i", credentials)
    return uid


def request_manager(
    message: bytes,
    *,
    runtime_dir: str | os.PathLike[str] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> dict[str, Any]:
    """Send one validated request and return the validated manager response."""

    if timeout <= 0:
        raise ValueError("timeout must be positive")
    decode_request(message)
    path = socket_path(runtime_dir, create=False)
    info = _verify_socket_file(path)
    _secure_directory(path.parent, create=False)
    current = _verify_socket_file(path)
    if (info.st_dev, info.st_ino) != (current.st_dev, current.st_ino):
        raise PopupTransportError("popup control socket changed during validation")

    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        client.settimeout(timeout)
        try:
            client.connect(os.fspath(path))
        except (FileNotFoundError, ConnectionRefusedError, socket.timeout) as error:
            raise PopupManagerUnavailable("Popup Manager is not running") from error
        except OSError as error:
            if error.errno in _STALE_SOCKET_ERRNOS:
                raise PopupManagerUnavailable("Popup Manager is not running") from error
            raise PopupTransportError(f"cannot connect to Popup Manager: {error}") from error

        client.sendall(message)
        client.shutdown(socket.SHUT_WR)
        response = _read_frame(client, timeout=timeout)
        return decode_response(response)
    except socket.timeout:
        raise PopupManagerUnavailable("Popup Manager did not respond in time") from None
    except OSError as error:
        raise PopupTransportError(f"popup socket exchange failed: {error}") from error
    finally:
        client.close()


class PopupSocketServer:
    """Single-process Unix-socket listener with per-connection request validation."""

    def __init__(
        self,
        runtime_dir: str | os.PathLike[str] | None = None,
        *,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self.runtime_dir = runtime_dir
        self.timeout = timeout
        self.path: Path | None = None
        self.listener: socket.socket | None = None
        self._socket_identity: tuple[int, int] | None = None

    def open(self) -> Path:
        if self.listener is not None:
            raise PopupTransportError("popup socket server is already open")
        path = socket_path(self.runtime_dir, create=True)
        _remove_stale_socket(path)

        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        bound_identity: tuple[int, int] | None = None
        try:
            old_umask = os.umask(0o177)
            try:
                listener.bind(os.fspath(path))
            finally:
                os.umask(old_umask)
            bound = path.lstat()
            if not stat.S_ISSOCK(bound.st_mode) or bound.st_uid != _current_uid():
                raise PopupTransportError("bound popup socket path changed unexpectedly")
            bound_identity = (bound.st_dev, bound.st_ino)
            path.chmod(0o600)
            listener.listen(8)
            listener.settimeout(ACCEPT_TIMEOUT)
            info = _verify_socket_file(path)
        except Exception:
            listener.close()
            if bound_identity is not None:
                try:
                    current = path.lstat()
                    if (
                        stat.S_ISSOCK(current.st_mode)
                        and current.st_uid == _current_uid()
                        and (current.st_dev, current.st_ino) == bound_identity
                    ):
                        path.unlink()
                except OSError:
                    pass
            raise

        self.path = path
        self.listener = listener
        self._socket_identity = (info.st_dev, info.st_ino)
        return path

    def _respond(self, connection: socket.socket, handler: Callable[[dict[str, Any]], str]) -> None:
        connection.settimeout(self.timeout)
        try:
            if _peer_uid(connection) != _current_uid():
                raise PopupPeerRejected("popup client is not owned by the current user")
            request = decode_request(_read_frame(connection, timeout=self.timeout))
            result = handler(request)
            response = encode_response(ok=True, result=result)
        except (PopupProtocolError, PopupTransportError, ValueError) as error:
            diagnostic = str(error).replace("\n", " ").replace("\r", " ")[:512] or "Invalid popup request"
            response = encode_response(ok=False, error=diagnostic)
        except Exception:
            response = encode_response(ok=False, error="Popup Manager could not process the request")

        try:
            connection.sendall(response)
        except (BrokenPipeError, ConnectionResetError, socket.timeout, OSError):
            return

    def serve_once(self, handler: Callable[[dict[str, Any]], str]) -> bool:
        """Accept and process one connection. Return False on an accept timeout."""

        if self.listener is None:
            raise PopupTransportError("popup socket server is not open")
        try:
            connection, _address = self.listener.accept()
        except socket.timeout:
            return False
        except OSError as error:
            if self.listener is None:
                return False
            raise PopupTransportError(f"popup socket accept failed: {error}") from error
        with connection:
            self._respond(connection, handler)
        return True

    def serve_forever(
        self,
        handler: Callable[[dict[str, Any]], str],
        *,
        stop_event: Any | None = None,
    ) -> None:
        if self.listener is None:
            self.open()
        while stop_event is None or not stop_event.is_set():
            try:
                self.serve_once(handler)
            except PopupTransportError:
                if self.listener is None:
                    break
                raise

    def close(self) -> None:
        listener, self.listener = self.listener, None
        if listener is not None:
            listener.close()
        path, self.path = self.path, None
        identity, self._socket_identity = self._socket_identity, None
        if path is None or identity is None:
            return
        try:
            current = path.lstat()
        except FileNotFoundError:
            return
        if (
            stat.S_ISSOCK(current.st_mode)
            and current.st_uid == _current_uid()
            and (current.st_dev, current.st_ino) == identity
        ):
            try:
                path.unlink()
            except FileNotFoundError:
                pass

    def __enter__(self) -> "PopupSocketServer":
        self.open()
        return self

    def __exit__(self, _exc_type, _exc, _traceback) -> None:
        self.close()
