"""Allowlisted chezmoi operations for selected mutable application settings."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile

import tomlkit

from .config import WorkstationConfig
from .process import CommandError, require_program, run, confirm
from .safety import validate_target


def _prefix(config: WorkstationConfig) -> list[str]:
    require_program("chezmoi")
    return [
        "chezmoi",
        "--source", str(config.source_dir),
        "--working-tree", str(config.repo),
    ]


def _target_paths(config: WorkstationConfig) -> list[str]:
    paths = []
    for relative in config.managed_files:
        checked, target = validate_target(config, relative, must_exist=False)
        if checked != relative:
            raise CommandError(f"Manifest path is not canonical: {relative}")
        paths.append(str(target))
    return paths


def _managed_targets(config: WorkstationConfig) -> set[str]:
    result = run(_prefix(config) + ["managed", "--path-style", "absolute"], capture=True)
    return {str(Path(line.strip()).resolve()) for line in result.stdout.splitlines() if line.strip()}


def _assert_manifest_is_managed(config: WorkstationConfig, targets: list[str]) -> None:
    managed = _managed_targets(config)
    missing = sorted(set(targets) - managed)
    if missing:
        raise CommandError(
            "workstation.toml lists files that are not managed by chezmoi:\\n"
            + "\\n".join(f"  - {path}" for path in missing)
        )


def status(config: WorkstationConfig) -> str:
    prefix = _prefix(config)
    expected = set(_target_paths(config))
    managed = _managed_targets(config)
    missing = sorted(expected - managed)
    unlisted = sorted(managed - expected)
    result = run(prefix + ["status"], check=False, capture=True)
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()
        raise CommandError(f"chezmoi status failed: {detail}", result.returncode)

    lines = [result.stdout.strip() or "No chezmoi destination changes."]
    if missing:
        lines.append("Manifest entries missing from chezmoi source:")
        lines.extend(f"  - {path}" for path in missing)
    if unlisted:
        lines.append("Warning: chezmoi source entries are not in workstation.toml and will not be restored:")
        lines.extend(f"  - {path}" for path in unlisted)
    if not config.managed_files and not managed:
        lines.append("No application settings are managed yet (allowlist is empty).")
    return "\\n".join(lines)


def snapshot(config: WorkstationConfig) -> None:
    if not config.managed_files:
        print("No managed settings; snapshot has nothing to do.")
        return
    targets = _target_paths(config)
    _assert_manifest_is_managed(config, targets)
    for target in targets:
        if not Path(target).is_file():
            raise CommandError(f"Managed settings file is missing: {target}")
    run(_prefix(config) + ["re-add", *targets], cwd=str(config.repo))
    run(
        ["git", "-C", str(config.repo), "status", "--short", "--", "local-state/chezmoi"],
        cwd=str(config.repo),
    )
    run(["git", "-C", str(config.repo), "diff", "--", "local-state/chezmoi"], cwd=str(config.repo))


def _write_manifest(config: WorkstationConfig, relative: str) -> None:
    manifest = config.repo / "workstation.toml"
    document = tomlkit.parse(manifest.read_text(encoding="utf-8"))
    entries = document["chezmoi"]["managed_files"]
    if relative in entries:
        return
    entries.append(relative)
    old_mode = manifest.stat().st_mode & 0o777
    descriptor, temporary = tempfile.mkstemp(prefix=".workstation.toml.", dir=config.repo)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(tomlkit.dumps(document))
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, old_mode)
        os.replace(temporary, manifest)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def capture(config: WorkstationConfig, value: str) -> None:
    relative, target = validate_target(config, value, must_exist=True)
    if relative in config.managed_files:
        raise CommandError(f"Already managed: {relative}. Use workstation snapshot instead.")

    managed = run(
        _prefix(config) + ["managed", "--path-style", "absolute"],
        check=False,
        capture=True,
    )
    if managed.returncode:
        detail = (managed.stderr or managed.stdout).strip()
        raise CommandError(f"Could not inspect existing chezmoi entries: {detail}", managed.returncode)
    existing = {line.strip() for line in managed.stdout.splitlines() if line.strip()}
    if str(target) in existing:
        raise CommandError(
            f"{relative} is already managed by chezmoi but is absent from workstation.toml. "
            "Review the source state and manifest manually before continuing."
        )

    if not confirm(
        f"Capture {relative} into Git-managed application settings? "
        "Review the file for credentials and private data first."
    ):
        print("Capture cancelled.")
        return

    run(_prefix(config) + ["add", "--secrets=error", str(target)], cwd=str(config.repo))
    try:
        _write_manifest(config, relative)
    except Exception as error:
        raise CommandError(
            f"chezmoi added the source file, but workstation.toml could not be updated: {error}. "
            "Do not commit; inspect local-state/chezmoi and remove the unintended source entry."
        ) from error
    print(f"Captured {relative}. Review both workstation.toml and the Git diff before committing.")


def restore(config: WorkstationConfig) -> None:
    if not config.managed_files:
        print("No managed settings; restore has nothing to do.")
        return
    prefix = _prefix(config)
    targets = _target_paths(config)
    _assert_manifest_is_managed(config, targets)
    diffs: list[tuple[str, str]] = []
    for target in targets:
        result = run(prefix + ["diff", target], check=False, capture=True)
        if result.returncode:
            detail = (result.stderr or result.stdout).strip()
            raise CommandError(f"chezmoi diff failed for {target}: {detail}", result.returncode)
        if result.stdout.strip():
            diffs.append((target, result.stdout.rstrip()))
    if not diffs:
        print("No settings differ from the repository source.")
        return

    for target, diff in diffs:
        print(f"--- {target} ---")
        print(diff)
    if not confirm("Apply the repository versions of these settings?"):
        print("Restore cancelled.")
        return
    for target, _ in diffs:
        run(prefix + ["apply", target], cwd=str(config.repo))
    print("Allowlisted settings restored.")
