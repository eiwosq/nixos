"""Repository discovery and validation of workstation.toml."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path, PurePosixPath
import tomllib

from .process import CommandError, run


@dataclass(frozen=True)
class WorkstationConfig:
    repo: Path
    home: Path
    hostname: str
    flake_output: str
    source_dir: Path
    managed_files: tuple[str, ...]


def _git_root(path: Path) -> Path:
    result = run(
        ["git", "-C", str(path), "rev-parse", "--show-toplevel"],
        capture=True,
    )
    return Path(result.stdout.strip()).resolve()


def discover_repo(explicit: str | None = None) -> Path:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    elif os.environ.get("WORKSTATION_REPO"):
        candidates.append(Path(os.environ["WORKSTATION_REPO"]).expanduser())
    else:
        candidates.extend([Path.cwd(), *Path.cwd().parents])

    errors: list[str] = []
    for candidate in candidates:
        try:
            root = _git_root(candidate.resolve())
        except (CommandError, OSError) as error:
            errors.append(str(error))
            continue
        if (root / "flake.nix").is_file() and (root / "workstation.toml").is_file():
            return root
        errors.append(f"{root} is not a workstation repository (flake.nix/workstation.toml missing)")
    detail = "\n".join(errors[-3:])
    raise CommandError("Could not discover the NixOS workstation repository." + (f"\n{detail}" if detail else ""))


def _safe_relative_file(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise CommandError("Each managed_files entry must be a non-empty relative path.")
    if "\\" in value:
        raise CommandError(f"Use POSIX separators in managed path: {value}")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or any(part in {"", ".", ".."} for part in path.parts)
        or path.as_posix() != value
    ):
        raise CommandError(f"Managed path must be canonical, relative and cannot traverse directories: {value}")
    return value


def load_config(repo: Path) -> WorkstationConfig:
    manifest = repo / "workstation.toml"
    try:
        data = tomllib.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise CommandError(f"Cannot read {manifest}: {error}") from error

    system = data.get("system")
    chezmoi = data.get("chezmoi")
    if not isinstance(system, dict) or not isinstance(chezmoi, dict):
        raise CommandError("workstation.toml must contain [system] and [chezmoi] tables.")

    hostname = system.get("hostname")
    output = system.get("flake_output")
    if hostname != "workstation" or output != "nixosConfigurations.workstation":
        raise CommandError("Only hostname=workstation and nixosConfigurations.workstation are permitted.")

    source_value = chezmoi.get("source_dir")
    if source_value != "local-state/chezmoi":
        raise CommandError("chezmoi.source_dir must be exactly local-state/chezmoi.")
    source_dir = repo / "local-state" / "chezmoi"
    if (repo / "local-state").is_symlink() or source_dir.is_symlink():
        raise CommandError("The repository-local chezmoi source path cannot contain symlinks.")
    source_dir = source_dir.resolve()
    if not source_dir.is_relative_to(repo.resolve()) or source_dir == repo.resolve():
        raise CommandError("chezmoi source directory must remain a dedicated directory inside the repository.")

    managed = chezmoi.get("managed_files", [])
    if not isinstance(managed, list):
        raise CommandError("chezmoi.managed_files must be an array.")
    files = tuple(_safe_relative_file(item) for item in managed)
    if len(set(files)) != len(files):
        raise CommandError("chezmoi.managed_files contains duplicate paths.")

    return WorkstationConfig(
        repo=repo.resolve(),
        home=Path.home().resolve(),
        hostname=hostname,
        flake_output=output,
        source_dir=source_dir,
        managed_files=files,
    )
