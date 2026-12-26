#!/usr/bin/env python3
"""Copy and paste filesystem objects through the Wayland URI-list clipboard."""
from __future__ import annotations
import os
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname


def fail(message: str, code: int = 1) -> int:
    print(message, file=sys.stderr)
    return code


def run_command(args: list[str], *, input_data: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(args, input=input_data, capture_output=True, check=False)
    except FileNotFoundError as error:
        raise RuntimeError(f"Required command was not found: {args[0]}") from error


def copy_to_clipboard(arguments: list[str]) -> int:
    if not arguments:
        return fail("Usage: cf PATH [PATH ...]", 2)
    uris: list[str] = []
    for argument in arguments:
        source = Path(argument).expanduser()
        if not source.exists() and not source.is_symlink():
            return fail(f"cf: path does not exist: {argument}", 2)
        try:
            uri = Path(os.path.abspath(source)).as_uri()
        except (OSError, ValueError) as error:
            return fail(f"cf: cannot convert path to a file URI: {argument}: {error}", 2)
        if uri not in uris:
            uris.append(uri)
    payload = ("\r\n".join(uris) + "\r\n").encode("utf-8")
    try:
        result = run_command(["wl-copy", "--type", "text/uri-list"], input_data=payload)
    except RuntimeError as error:
        return fail(f"cf: {error}", 127)
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        return fail(f"cf: wl-copy failed{': ' + detail if detail else ''}", result.returncode)
    print(f"Copied {len(uris)} file reference(s) to the Wayland clipboard.")
    return 0


def clipboard_uris() -> list[Path]:
    result = run_command(["wl-paste", "--type", "text/uri-list"])
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(
            "The clipboard does not expose text/uri-list data. "
            "Copy files in a file manager or use cf PATH first."
            + (f"\nwl-paste: {detail}" if detail else "")
        )
    text = result.stdout.decode("utf-8-sig", errors="strict")
    paths: list[Path] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parsed = urlsplit(line)
        if parsed.scheme.lower() != "file" or parsed.netloc not in ("", "localhost"):
            raise RuntimeError(f"Unsupported clipboard URI (only local files are accepted): {line}")
        path = Path(url2pathname(parsed.path))
        if not path.exists() and not path.is_symlink():
            raise RuntimeError(f"Clipboard source no longer exists: {path}")
        paths.append(path)
    if not paths:
        raise RuntimeError("The clipboard contains no local file references.")
    return paths


def paste_from_clipboard(destination: Path) -> int:
    try:
        sources = clipboard_uris()
    except (RuntimeError, UnicodeError) as error:
        return fail(f"pf: {error}")
    try:
        destination = destination.resolve(strict=True)
    except OSError as error:
        return fail(f"pf: destination directory is unavailable: {error}", 2)
    if not destination.is_dir():
        return fail(f"pf: destination is not a directory: {destination}", 2)

    targets: list[tuple[Path, Path]] = []
    seen_targets: set[str] = set()
    for source in sources:
        target = destination / source.name
        key = os.path.normcase(str(target))
        if key in seen_targets:
            return fail(f"pf: multiple clipboard items have the same name: {source.name}", 2)
        seen_targets.add(key)
        if target.exists() or target.is_symlink():
            return fail(f"pf: destination already exists; nothing was copied: {target}", 2)
        try:
            source_real = source.resolve(strict=True)
            if source.is_dir() and (destination == source_real or source_real in destination.parents):
                return fail(f"pf: cannot copy a directory into itself: {source}", 2)
        except OSError as error:
            return fail(f"pf: cannot inspect clipboard source {source}: {error}", 2)
        targets.append((source, target))

    copied = 0
    try:
        for source, target in targets:
            if source.is_symlink():
                os.symlink(os.readlink(source), target)
            elif source.is_dir():
                shutil.copytree(source, target, symlinks=True, copy_function=shutil.copy2)
            else:
                shutil.copy2(source, target)
            copied += 1
    except OSError as error:
        return fail(
            f"pf: copy failed after {copied} item(s): {error}. "
            "The clipboard was not changed.",
            1,
        )
    print(f"Pasted {copied} item(s) into the current directory.")
    return 0


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in {"copy", "paste"}:
        return fail("Usage: files.py copy PATH [PATH ...] | paste", 2)
    if sys.argv[1] == "copy":
        return copy_to_clipboard(sys.argv[2:])
    if len(sys.argv) != 2:
        return fail("Usage: pf (paste into the current directory)", 2)
    try:
        run_command(["wl-paste", "--version"])
    except RuntimeError as error:
        return fail(f"pf: {error}", 127)
    return paste_from_clipboard(Path.cwd())


if __name__ == "__main__":
    raise SystemExit(main())
