"""NixOS output checks and nh orchestration."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import socket

from .config import WorkstationConfig
from .process import CommandError, require_program, run


def available_outputs(config: WorkstationConfig) -> list[str]:
    reject_untracked_nix(config.repo)
    require_program("nix")
    flake = f"{config.repo}#nixosConfigurations"
    result = run(
        ["nix", "eval", "--json", flake, "--apply", "builtins.attrNames"],
        cwd=str(config.repo),
        capture=True,
    )
    try:
        names = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise CommandError(f"Nix returned invalid output metadata: {error}") from error
    if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
        raise CommandError("NixOS Flake outputs have an unexpected structure.")
    return names


def require_runtime_host(config: WorkstationConfig) -> None:
    current = socket.gethostname()
    if current != config.hostname:
        raise CommandError(
            f"Refusing a system-changing operation on host {current!r}; "
            f"this repository targets {config.hostname!r}."
        )


def require_workstation_output(config: WorkstationConfig) -> None:
    names = available_outputs(config)
    if config.hostname in names:
        return
    if "audit" in names:
        raise CommandError(
            "nixosConfigurations.workstation does not exist. The available audit output is evaluation-only "
            "and is deliberately forbidden as an activation target."
        )
    raise CommandError("nixosConfigurations.workstation does not exist in this Flake.")


def reject_untracked_nix(repo: Path) -> None:
    result = run(
        ["git", "-C", str(repo), "ls-files", "--others", "--exclude-standard", "--", "*.nix"],
        capture=True,
    )
    paths = [line for line in result.stdout.splitlines() if line.strip()]
    if paths:
        rendered = "\n".join(f"  - {path}" for path in paths)
        raise CommandError(
            "Untracked Nix source files exist. Review and explicitly add them to Git before building:\n"
            + rendered
        )


def nh_command(config: WorkstationConfig, action: str) -> list[str]:
    if action not in {"dry-activate", "test", "switch"}:
        raise CommandError(f"Unsupported nh action: {action}")
    return [
        "nh", "os", action, str(config.repo),
        "--hostname", config.hostname,
    ]


def preview(config: WorkstationConfig) -> None:
    require_workstation_output(config)
    run(nh_command(config, "dry-activate"), cwd=str(config.repo))


def test(config: WorkstationConfig) -> None:
    require_runtime_host(config)
    require_workstation_output(config)
    run(nh_command(config, "test"), cwd=str(config.repo))


def apply(config: WorkstationConfig) -> None:
    require_runtime_host(config)
    require_workstation_output(config)
    run(nh_command(config, "dry-activate"), cwd=str(config.repo))
    from .process import confirm
    if not confirm("Preview succeeded. Activate this workstation configuration permanently?"):
        print("Activation cancelled.")
        return
    run(nh_command(config, "switch"), cwd=str(config.repo))


def rollback(config: WorkstationConfig) -> None:
    require_runtime_host(config)
    require_workstation_output(config)
    from .process import confirm
    if not confirm("Roll back the active NixOS system to the previous generation?"):
        print("Rollback cancelled.")
        return
    run(["nh", "os", "rollback"], cwd=str(config.repo))


def generation_info() -> str:
    if not shutil.which("nh"):
        return "nh: unavailable"
    result = run(["nh", "os", "info", "--json"], check=False, capture=True)
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()
        return f"nh os info unavailable (exit {result.returncode})" + (f": {detail}" if detail else "")
    return result.stdout.strip() or "nh returned no generation information."
