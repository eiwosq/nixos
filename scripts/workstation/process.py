"""Subprocess helpers. Commands are always passed as argument arrays."""

from __future__ import annotations

import shutil
import subprocess
import sys
from collections.abc import Sequence


class CommandError(RuntimeError):
    def __init__(self, message: str, returncode: int = 1):
        super().__init__(message)
        self.returncode = returncode


def require_program(name: str) -> str:
    path = shutil.which(name)
    if path is None:
        raise CommandError(f"Required executable not found in PATH: {name}", 127)
    return path


def run(
    args: Sequence[str],
    *,
    cwd: str | None = None,
    check: bool = True,
    capture: bool = False,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    command = [str(part) for part in args]
    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            check=False,
            text=True,
            input=input_text,
            stdout=subprocess.PIPE if capture else None,
            stderr=subprocess.PIPE if capture else None,
        )
    except FileNotFoundError as error:
        raise CommandError(f"Executable not found: {command[0]}", 127) from error
    except OSError as error:
        raise CommandError(f"Could not execute {command[0]}: {error}") from error

    if check and result.returncode:
        detail = (result.stderr or result.stdout or "").strip()
        message = f"Command failed ({result.returncode}): {command[0]}"
        if detail:
            message += f"\n{detail}"
        raise CommandError(message, result.returncode)
    return result


def confirm(prompt: str) -> bool:
    if not sys.stdin.isatty():
        raise CommandError("Confirmation requires an interactive terminal.")
    try:
        answer = input(f"{prompt} [y/N] ").strip().lower()
    except EOFError:
        return False
    return answer in {"y", "yes"}
