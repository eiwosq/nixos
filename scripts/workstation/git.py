"""Git status and strictly fast-forward repository updates."""

from __future__ import annotations

from pathlib import Path

from .process import CommandError, run


def status(repo: Path) -> str:
    result = run(["git", "-C", str(repo), "status", "--short", "--branch"], capture=True)
    return result.stdout.strip() or "Git worktree is clean."


def ensure_clean(repo: Path) -> None:
    result = run(["git", "-C", str(repo), "status", "--porcelain"], capture=True)
    if result.stdout.strip():
        raise CommandError(
            "Repository has local changes. Commit or otherwise resolve them before this operation; "
            "workstation will not stash, reset or discard changes."
        )


def update(repo: Path) -> None:
    ensure_clean(repo)
    run(["git", "-C", str(repo), "fetch", "--prune"])
    upstream = run(
        ["git", "-C", str(repo), "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"],
        capture=True,
    ).stdout.strip()
    if not upstream:
        raise CommandError("Current branch has no upstream; configure one before workstation update.")
    run(["git", "-C", str(repo), "merge", "--ff-only", "@{u}"])
