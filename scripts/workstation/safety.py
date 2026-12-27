"""Path validation and cross-process locking."""

from __future__ import annotations

import fcntl
import hashlib
import os
from pathlib import Path
from contextlib import contextmanager
from collections.abc import Iterator

from .config import WorkstationConfig
from .process import CommandError


# Never capture identity stores, browser profiles, caches or application state.
BLOCKED_PARTS = {
    ".ssh", ".gnupg", ".pki", ".mozilla", ".cache",
}
BLOCKED_PREFIXES = (
    ".config/sway", ".config/waybar", ".config/kitty", ".config/yazi",
    ".config/zsh", ".config/Code", ".config/gtk-3.0", ".config/gtk-4.0",
    ".config/qt5ct", ".config/qt6ct", ".config/obsidian",
    ".config/google-chrome", ".config/chromium", ".config/microsoft-edge",
    ".config/BraveSoftware", ".config/syncthing", ".config/AmneziaVPN",
    ".config/Nextcloud", ".config/TelegramDesktop", ".vscode",
    ".local/share",
)
BLOCKED_NAMES = {
    "cookies", "cookies-journal", "login data", "login data for account",
    "web data", "logins.json", "key4.db", "cert9.db", "places.sqlite",
    "syncthing", "identity", "id_ed25519", "id_rsa",
}


def _reject_symlink_components(path: Path, boundary: Path) -> None:
    current = boundary
    for part in path.relative_to(boundary).parts:
        current = current / part
        if current.is_symlink():
            raise CommandError(f"Symlinks are not allowed in managed paths: {current}")


def validate_target(config: WorkstationConfig, value: str, *, must_exist: bool = True) -> tuple[str, Path]:
    raw = Path(value).expanduser()
    candidate = raw if raw.is_absolute() else config.home / raw

    try:
        lexical = Path(os.path.abspath(candidate))
        lexical.relative_to(config.home)
    except ValueError as error:
        raise CommandError("Managed application settings must be inside the user's home directory.") from error

    _reject_symlink_components(lexical, config.home)
    resolved = lexical.resolve(strict=False)
    if not resolved.is_relative_to(config.home):
        raise CommandError("Managed target resolves outside the user's home directory.")
    if resolved.is_relative_to(config.repo):
        raise CommandError("Repository files cannot be captured as application settings.")

    relative = resolved.relative_to(config.home).as_posix()
    if not relative or relative == ".":
        raise CommandError("The home directory itself cannot be captured.")
    if not relative.startswith(".config/"):
        raise CommandError("Only individual application configuration files under ~/.config may be captured.")
    parts = set(Path(relative).parts)
    lowered = relative.lower()
    blocked_prefixes = tuple(item.lower() for item in BLOCKED_PREFIXES)
    if parts & BLOCKED_PARTS or any(
        lowered == item or lowered.startswith(item + "/") for item in blocked_prefixes
    ):
        raise CommandError(f"This path is reserved for system-managed or sensitive state: {relative}")
    if Path(relative).name.lower() in BLOCKED_NAMES:
        raise CommandError(f"This filename is not eligible for capture: {relative}")
    if must_exist:
        if not lexical.exists() or not lexical.is_file():
            raise CommandError("Capture requires an existing regular file.")
        metadata = lexical.stat()
        if metadata.st_nlink > 1:
            raise CommandError("Hard-linked files are not eligible for capture.")
        if metadata.st_size > 5 * 1024 * 1024:
            raise CommandError("Files larger than 5 MiB are not eligible for capture.")
        if b"\\0" in lexical.read_bytes():
            raise CommandError("Binary files are not eligible for application-settings capture.")
    return relative, lexical


@contextmanager
def operation_lock(repo: Path) -> Iterator[None]:
    identity = hashlib.sha256(str(repo.resolve()).encode("utf-8")).hexdigest()[:20]
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp"))
    lock_dir = runtime / f"workstation-{os.getuid()}"
    lock_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock_path = lock_dir / f"{identity}.lock"
    descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise CommandError("Another workstation command is already running.") from error
        yield
    finally:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
        finally:
            os.close(descriptor)
