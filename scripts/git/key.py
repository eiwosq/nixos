#!/usr/bin/env python3
"""Manage named global Git identities and their SSH private keys."""
from __future__ import annotations
import argparse
import contextlib
import fcntl
import json
import os
import re
import shlex
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Iterator

PROFILE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
GLOBAL_KEYS = ("user.name", "user.email", "core.sshCommand")
ACTIONS = {"add", "list", "use", "status", "remove"}


class GitKeyError(Exception):
    """Expected user-facing failure."""


def store_path() -> Path:
    config_home = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")).expanduser()
    return config_home / "git-key" / "profiles.json"


def secure_directory(path: Path) -> None:
    parent = path.parent
    if parent.is_symlink():
        raise GitKeyError(f"Refusing symlinked profile directory: {parent}")
    parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    parent.chmod(0o700)


@contextlib.contextmanager
def locked_store(path: Path) -> Iterator[None]:
    secure_directory(path)
    lock_path = path.with_suffix(path.suffix + ".lock")
    try:
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
    except OSError as exc:
        raise GitKeyError(f"Cannot safely open profile lock {lock_path}: {exc}") from exc
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise GitKeyError(f"Profile lock is not a regular file: {lock_path}")
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "r+") as lock_file:
            fd = -1
            fcntl.flock(lock_file, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock_file, fcntl.LOCK_UN)
    finally:
        if fd >= 0:
            os.close(fd)


def load_store(path: Path) -> dict:
    if path.is_symlink():
        raise GitKeyError(f"Refusing symlinked profile store: {path}")
    if not path.exists():
        return {"version": 1, "profiles": {}}
    if not path.is_file():
        raise GitKeyError(f"Profile store is not a regular file: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GitKeyError(f"Cannot read profile store {path}: {exc}") from exc
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("profiles"), dict):
        raise GitKeyError(f"Invalid profile store format: {path}")
    for name, profile in data["profiles"].items():
        if not isinstance(name, str) or not PROFILE_RE.fullmatch(name):
            raise GitKeyError(f"Invalid profile identifier in {path}: {name!r}")
        if not isinstance(profile, dict) or not all(
            isinstance(profile.get(key), str) and profile[key].strip()
            for key in ("git_name", "git_email", "ssh_key")
        ):
            raise GitKeyError(f"Invalid profile data: {name}")
    path.chmod(0o600)
    return data


def save_store(path: Path, data: dict) -> None:
    secure_directory(path)
    fd, temporary_name = tempfile.mkstemp(prefix=".profiles-", suffix=".tmp", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        path.chmod(0o600)
        directory_fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def run(argv: list[str], *, check: bool = True, capture: bool = True) -> subprocess.CompletedProcess:
    try:
        result = subprocess.run(
            argv, text=True,
            stdout=subprocess.PIPE if capture else None,
            stderr=subprocess.PIPE if capture else None,
            check=False,
        )
    except FileNotFoundError as exc:
        raise GitKeyError(f"Required command not found: {argv[0]}") from exc
    if check and result.returncode:
        detail = (result.stderr or result.stdout or "").strip() if capture else ""
        raise GitKeyError(f"Command failed ({shlex.join(argv)}): {detail or result.returncode}")
    return result


def git_get(key: str, *, local: bool = False) -> str | None:
    scope = "--local" if local else "--global"
    result = run(["git", "config", scope, "--get", key], check=False)
    if result.returncode == 1:
        return None
    if result.returncode:
        raise GitKeyError(f"Cannot read Git setting {key}: {(result.stderr or '').strip()}")
    return result.stdout.rstrip("\n")


def git_set(key: str, value: str) -> None:
    run(["git", "config", "--global", "--replace-all", key, value])


def git_unset(key: str) -> None:
    result = run(["git", "config", "--global", "--unset-all", key], check=False)
    if result.returncode not in (0, 5):
        raise GitKeyError(f"Cannot unset Git setting {key}: {(result.stderr or '').strip()}")


def ssh_command(key: str) -> str:
    return shlex.join(["ssh", "-i", key, "-o", "IdentitiesOnly=yes"])


def key_from_command(command: str | None) -> str | None:
    if not command:
        return None
    try:
        parts = shlex.split(command)
    except ValueError:
        return None
    for i, part in enumerate(parts[:-1]):
        if part == "-i":
            return str(Path(parts[i + 1]).expanduser())
        if part.startswith("-i") and len(part) > 2:
            return str(Path(part[2:]).expanduser())
    return None


def matching_profile(profiles: dict) -> str | None:
    name, email = git_get("user.name"), git_get("user.email")
    current_key = key_from_command(git_get("core.sshCommand"))
    if not name or not email or not current_key:
        return None
    current = Path(current_key).resolve(strict=False)
    for profile_id, profile in profiles.items():
        if (profile["git_name"] == name and profile["git_email"] == email
                and Path(profile["ssh_key"]).expanduser().resolve(strict=False) == current):
            return profile_id
    return None


def validate_profile(profile: str) -> None:
    if profile in ACTIONS or not PROFILE_RE.fullmatch(profile):
        raise GitKeyError("Profile ID must be 1–64 letters, digits, dots, underscores or hyphens, starting with a letter or digit.")


def validate_key(raw: str) -> str:
    key = Path(raw).expanduser()
    try:
        key = key.resolve(strict=True)
    except OSError as exc:
        raise GitKeyError(f"SSH private key does not exist: {raw}") from exc
    if not key.is_file() or not os.access(key, os.R_OK):
        raise GitKeyError(f"SSH private key is not a readable regular file: {key}")
    return str(key)


def prompt(label: str, value: str | None) -> str:
    if value is not None:
        return value.strip()
    if not sys.stdin.isatty():
        raise GitKeyError(f"Missing {label}; provide the matching command-line option.")
    try:
        return input(f"{label}: ").strip()
    except EOFError as exc:
        raise GitKeyError(f"No value supplied for {label}.") from exc


def add(args: argparse.Namespace) -> int:
    validate_profile(args.profile)
    name = prompt("Git user.name", args.name)
    email = prompt("Git user.email", args.email)
    key = validate_key(prompt("SSH private key path", args.key))
    if not name or not EMAIL_RE.fullmatch(email):
        raise GitKeyError("Enter a non-empty Git name and valid email address.")
    path = store_path()
    with locked_store(path):
        data = load_store(path)
        exists = args.profile in data["profiles"]
        if exists and not args.replace:
            raise GitKeyError(f"Profile {args.profile!r} already exists; use --replace to update it.")
        data["profiles"][args.profile] = {"git_name": name, "git_email": email, "ssh_key": key}
        save_store(path, data)
    print(f"{'Updated' if exists else 'Added'} Git profile: {args.profile}")
    print(f"  Name: {name}\n  Email: {email}\n  SSH key: {key}")
    return 0


def list_profiles(_: argparse.Namespace) -> int:
    path = store_path()
    with locked_store(path):
        profiles = load_store(path)["profiles"]
    active = matching_profile(profiles)
    if not profiles:
        print("No profiles saved. Add one with: git key add <profile>")
        return 0
    for profile_id in sorted(profiles, key=str.casefold):
        p = profiles[profile_id]
        print(f"{'*' if profile_id == active else ' '} {profile_id} — {p['git_name']} <{p['git_email']}>")
        print(f"    SSH: {p['ssh_key']}")
    return 0


def use(args: argparse.Namespace) -> int:
    path = store_path()
    with locked_store(path):
        profile = load_store(path)["profiles"].get(args.profile)
        if profile is None:
            raise GitKeyError(f"Unknown profile {args.profile!r}; use 'git key list'.")
        key = validate_key(profile["ssh_key"])
        values = {
            "user.name": profile["git_name"],
            "user.email": profile["git_email"],
            "core.sshCommand": ssh_command(key),
        }
        previous = {item: git_get(item) for item in GLOBAL_KEYS}
        changed: list[str] = []
        try:
            for item in GLOBAL_KEYS:
                git_set(item, values[item])
                changed.append(item)
        except GitKeyError:
            for item in reversed(changed):
                try:
                    git_unset(item) if previous[item] is None else git_set(item, previous[item])
                except GitKeyError:
                    pass
            raise
    if os.environ.get("SSH_AUTH_SOCK"):
        public_key = Path(key + ".pub")
        fingerprint = None
        if public_key.is_file():
            result = run(["ssh-keygen", "-lf", str(public_key), "-E", "sha256"], check=False)
            if result.returncode == 0 and len(result.stdout.split()) > 1:
                fingerprint = result.stdout.split()[1]
        loaded = run(["ssh-add", "-l", "-E", "sha256"], check=False)
        if loaded.returncode in (0, 1) and (not fingerprint or fingerprint not in loaded.stdout):
            run(["ssh-add", key], check=False, capture=False)
        elif loaded.returncode > 1:
            print("Warning: could not query SSH agent; direct SSH will still use the selected key.", file=sys.stderr)
    else:
        print("Note: SSH agent is unavailable; SSH will use the selected key directly.", file=sys.stderr)
    print(f"Active global Git profile: {args.profile}")
    print(f"  Name: {profile['git_name']}\n  Email: {profile['git_email']}\n  SSH key: {key}")
    print("Repository-local settings take precedence over global settings.")
    return 0


def status(_: argparse.Namespace) -> int:
    path = store_path()
    with locked_store(path):
        profiles = load_store(path)["profiles"]
    active = matching_profile(profiles)
    print(f"Global profile: {active or 'unmanaged / no exact match'}")
    print(f"Git name:       {git_get('user.name') or '(not set)'}")
    print(f"Git email:      {git_get('user.email') or '(not set)'}")
    print(f"SSH key:        {key_from_command(git_get('core.sshCommand')) or '(not set / custom command)'}")
    root = run(["git", "rev-parse", "--show-toplevel"], check=False)
    if root.returncode == 0:
        local = {key: git_get(key, local=True) for key in GLOBAL_KEYS}
        local = {key: value for key, value in local.items() if value}
        if local:
            print(f"\nRepository-local overrides ({root.stdout.strip()}):")
            for key, value in local.items():
                print(f"  {key}: {value}")
    return 0


def remove(args: argparse.Namespace) -> int:
    path = store_path()
    with locked_store(path):
        data = load_store(path)
        if args.profile not in data["profiles"]:
            raise GitKeyError(f"Unknown profile {args.profile!r}.")
        was_active = matching_profile(data["profiles"]) == args.profile
        del data["profiles"][args.profile]
        save_store(path, data)
    print(f"Removed Git profile: {args.profile}")
    if was_active:
        print("Global Git settings were left unchanged and are now unmanaged by this profile store.")
    return 0


def main(argv: list[str] | None = None) -> int:
    items = list(sys.argv[1:] if argv is None else argv)
    if items and items[0] not in ACTIONS and items[0] not in ("-h", "--help"):
        items.insert(0, "use")  # Preserve: git key <profile>.
    parser = argparse.ArgumentParser(prog="git key", description="Manage global Git identities and SSH keys.")
    sub = parser.add_subparsers(dest="action")
    p = sub.add_parser("add", help="register a profile")
    p.add_argument("profile")
    p.add_argument("--name")
    p.add_argument("--email")
    p.add_argument("--key")
    p.add_argument("--replace", action="store_true")
    p.set_defaults(handler=add)
    p = sub.add_parser("list", help="list profiles")
    p.set_defaults(handler=list_profiles)
    p = sub.add_parser("use", help="activate a profile globally")
    p.add_argument("profile")
    p.set_defaults(handler=use)
    p = sub.add_parser("status", help="show the current identity")
    p.set_defaults(handler=status)
    p = sub.add_parser("remove", help="remove a saved profile")
    p.add_argument("profile")
    p.set_defaults(handler=remove)
    args = parser.parse_args(items)
    try:
        return status(argparse.Namespace()) if args.action is None else args.handler(args)
    except GitKeyError as exc:
        print(f"git key: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"git key: filesystem error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
