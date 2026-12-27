"""Unit tests for the workstation configuration-management CLI."""

from __future__ import annotations

import argparse
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
from unittest.mock import call, patch

from scripts.workstation import git, safety, settings, system
from scripts.workstation.config import (
    WorkstationConfig,
    _safe_relative_file,
    discover_repo,
    load_config,
)
from scripts.workstation.process import CommandError
from scripts.workstation import process
from scripts.workstation.cli import build_parser, dispatch


def completed(stdout: str = "", returncode: int = 0, stderr: str = ""):
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


class WorkstationFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.home = self.root / "home"
        self.repo.mkdir()
        self.home.mkdir()
        (self.repo / "local-state" / "chezmoi").mkdir(parents=True)
        (self.home / ".config").mkdir()
        (self.repo / "flake.nix").write_text("{}\n", encoding="utf-8")
        self.manifest = self.repo / "workstation.toml"
        self.write_manifest()
        self.config = WorkstationConfig(
            repo=self.repo,
            home=self.home,
            hostname="workstation",
            flake_output="nixosConfigurations.workstation",
            source_dir=self.repo / "local-state" / "chezmoi",
            managed_files=(),
        )

    def tearDown(self):
        self.temp.cleanup()

    def write_manifest(self, managed: str = ""):
        self.manifest.write_text(
            '[system]\nhostname = "workstation"\n'
            'flake_output = "nixosConfigurations.workstation"\n\n'
            '[chezmoi]\nsource_dir = "local-state/chezmoi"\n'
            f"managed_files = [{managed}]\n",
            encoding="utf-8",
        )


    def create_config_file(self, relative=".config/okularpartrc", data=b"fontSize=10\\n"):
        path = self.home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path


class ConfigTests(WorkstationFixture):
    def test_discovers_repository_from_explicit_subdirectory(self):
        subprocess.run(["git", "-C", str(self.repo), "init", "-q"], check=True)
        nested = self.repo / "a" / "b"
        nested.mkdir(parents=True)
        self.assertEqual(discover_repo(str(nested)), self.repo.resolve())

    def test_rejects_directory_without_git_repository(self):
        with self.assertRaises(CommandError):
            discover_repo(str(self.root))

    def test_loads_only_workstation_output(self):
        config = load_config(self.repo)
        self.assertEqual(config.hostname, "workstation")
        self.assertEqual(config.flake_output, "nixosConfigurations.workstation")
        self.assertEqual(config.managed_files, ())

    def test_rejects_audit_as_configured_output(self):
        self.manifest.write_text(
            '[system]\nhostname = "audit"\nflake_output = "nixosConfigurations.audit"\n'
            '[chezmoi]\nsource_dir = "local-state/chezmoi"\nmanaged_files = []\n',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(CommandError, "Only hostname=workstation"):
            load_config(self.repo)

    def test_rejects_noncanonical_or_traversing_manifest_paths(self):
        for value in ("../secret", "/etc/passwd", ".config//app/file", ".config/./file"):
            with self.subTest(value=value), self.assertRaises(CommandError):
                _safe_relative_file(value)

    def test_rejects_symlinked_chezmoi_source_parent(self):
        real = self.root / "real-state"
        real.mkdir()
        import shutil
        shutil.rmtree(self.repo / "local-state")
        (self.repo / "local-state").symlink_to(real, target_is_directory=True)
        with self.assertRaisesRegex(CommandError, "cannot contain symlinks"):
            load_config(self.repo)


class SafetyTests(WorkstationFixture):
    def create_config_file(self, relative=".config/okularpartrc", data=b"fontSize=10\n"):
        path = self.home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_accepts_regular_text_config_file(self):
        path = self.create_config_file()
        relative, target = safety.validate_target(self.config, str(path))
        self.assertEqual(relative, ".config/okularpartrc")
        self.assertEqual(target, path)

    def test_rejects_path_outside_home(self):
        outside = self.root / "outside"
        outside.write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(CommandError, "inside the user's home"):
            safety.validate_target(self.config, str(outside))

    def test_rejects_symlink_component(self):
        outside = self.root / "external"
        outside.mkdir()
        link = self.home / ".config" / "external"
        link.symlink_to(outside, target_is_directory=True)
        (outside / "settings.ini").write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(CommandError, "Symlinks are not allowed"):
            safety.validate_target(self.config, ".config/external/settings.ini")

    def test_rejects_system_managed_sway_configuration(self):
        path = self.create_config_file(".config/sway/config")
        with self.assertRaisesRegex(CommandError, "reserved"):
            safety.validate_target(self.config, str(path))

    def test_rejects_non_config_home_file(self):
        path = self.home / "notes.txt"
        path.write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(CommandError, "Only individual application"):
            safety.validate_target(self.config, str(path))

    def test_rejects_binary_file(self):
        path = self.create_config_file(data=b"\x00\x01")
        with self.assertRaisesRegex(CommandError, "Binary files"):
            safety.validate_target(self.config, str(path))

    def test_rejects_file_larger_than_five_mib(self):
        path = self.create_config_file(data=b"x" * (5 * 1024 * 1024 + 1))
        with self.assertRaisesRegex(CommandError, "larger than 5 MiB"):
            safety.validate_target(self.config, str(path))

    def test_rejects_hard_linked_file(self):
        path = self.create_config_file()
        other = self.root / "hardlink"
        try:
            os.link(path, other)
        except OSError:
            self.skipTest("Hard links are unavailable on this filesystem")
        with self.assertRaisesRegex(CommandError, "Hard-linked"):
            safety.validate_target(self.config, str(path))

    def test_operation_lock_rejects_nested_operation(self):
        with safety.operation_lock(self.repo):
            with self.assertRaisesRegex(CommandError, "already running"):
                with safety.operation_lock(self.repo):
                    pass

    def test_operation_lock_is_released_after_exception(self):
        with self.assertRaisesRegex(RuntimeError, "simulated"):
            with safety.operation_lock(self.repo):
                raise RuntimeError("simulated failure")
        with safety.operation_lock(self.repo):
            pass


class SystemTests(WorkstationFixture):
    def test_nh_command_uses_explicit_flake_and_hostname(self):
        self.assertEqual(
            system.nh_command(self.config, "dry-activate"),
            ["nh", "os", "dry-activate", str(self.repo), "--hostname", "workstation"],
        )

    def test_nh_command_rejects_unsupported_action(self):
        with self.assertRaises(CommandError):
            system.nh_command(self.config, "rollback")

    def test_missing_workstation_output_refuses_audit_fallback(self):
        with patch.object(system, "available_outputs", return_value=["audit"]):
            with self.assertRaisesRegex(CommandError, "audit output is evaluation-only"):
                system.require_workstation_output(self.config)

    def test_workstation_output_is_accepted(self):
        with patch.object(system, "available_outputs", return_value=["audit", "workstation"]):
            system.require_workstation_output(self.config)

    def test_system_change_refuses_wrong_runtime_host(self):
        with patch.object(system.socket, "gethostname", return_value="nixos"):
            with self.assertRaisesRegex(CommandError, "Refusing a system-changing operation"):
                system.require_runtime_host(self.config)

    def test_system_change_accepts_target_runtime_host(self):
        with patch.object(system.socket, "gethostname", return_value="workstation"):
            system.require_runtime_host(self.config)

    def test_test_command_refuses_wrong_host_before_flake_evaluation(self):
        with patch.object(system.socket, "gethostname", return_value="nixos"), \
             patch.object(system, "available_outputs") as outputs:
            with self.assertRaises(CommandError):
                system.test(self.config)
        outputs.assert_not_called()

    def test_apply_refuses_wrong_host_before_any_nh_command(self):
        with patch.object(system.socket, "gethostname", return_value="nixos"), \
             patch.object(system, "available_outputs") as outputs, \
             patch.object(system, "run") as run:
            with self.assertRaises(CommandError):
                system.apply(self.config)
        outputs.assert_not_called()
        run.assert_not_called()

    def test_test_refuses_audit_output_before_running_nh(self):
        with patch.object(system.socket, "gethostname", return_value="workstation"), \
             patch.object(system, "available_outputs", return_value=["audit"]), \
             patch.object(system, "run") as run:
            with self.assertRaisesRegex(CommandError, "audit output is evaluation-only"):
                system.test(self.config)
        run.assert_not_called()

    def test_untracked_nix_sources_are_rejected(self):
        with patch.object(system, "run", return_value=completed("modules/new.nix\n")) as run:
            with self.assertRaisesRegex(CommandError, "Untracked Nix source files"):
                system.reject_untracked_nix(self.repo)
        self.assertIn("ls-files", run.call_args.args[0])

    def test_tracked_tree_without_untracked_nix_is_accepted(self):
        with patch.object(system, "run", return_value=completed()):
            system.reject_untracked_nix(self.repo)


class GitTests(WorkstationFixture):
    def test_dirty_worktree_stops_update_before_fetch(self):
        with patch.object(git, "run", return_value=completed(" M README.md\n")) as run:
            with self.assertRaisesRegex(CommandError, "local changes"):
                git.update(self.repo)
        self.assertEqual(run.call_count, 1)
        self.assertNotIn("fetch", run.call_args.args[0])

    def test_update_uses_fast_forward_only(self):
        with patch.object(
            git, "run",
            side_effect=[completed(), completed(), completed("origin/main\n"), completed()],
        ) as run:
            git.update(self.repo)
        commands = [item.args[0] for item in run.call_args_list]
        self.assertEqual(commands[1][3], "fetch")
        self.assertEqual(commands[-1][-2:], ["--ff-only", "@{u}"])
        self.assertFalse(any("reset" in command or "stash" in command for command in commands))


class SettingsTests(WorkstationFixture):
    def test_empty_snapshot_does_not_call_chezmoi(self):
        with patch.object(settings, "run") as run:
            settings.snapshot(self.config)
        run.assert_not_called()

    def test_snapshot_readds_only_allowlisted_targets(self):
        target = self.create_config_file()
        self.config = WorkstationConfig(
            repo=self.repo, home=self.home, hostname="workstation",
            flake_output="nixosConfigurations.workstation",
            source_dir=self.config.source_dir,
            managed_files=(".config/okularpartrc",),
        )
        with patch.object(settings, "_target_paths", return_value=[str(target)]), \
             patch.object(settings, "_assert_manifest_is_managed"), \
             patch.object(settings, "_prefix", return_value=["chezmoi"]), \
             patch.object(settings, "run", return_value=completed()) as run:
            settings.snapshot(self.config)
        self.assertEqual(
            run.call_args_list[0].args[0],
            ["chezmoi", "re-add", str(target)],
        )
        self.assertEqual(run.call_count, 3)

    def test_capture_adds_secret_error_flag_and_updates_manifest(self):
        target = self.create_config_file()
        with patch.object(settings, "require_program"), \
             patch.object(settings, "confirm", return_value=True), \
             patch.object(settings, "run", side_effect=[completed(), completed()]) as run:
            settings.capture(self.config, str(target))
        add_command = run.call_args_list[-1].args[0]
        self.assertIn("--secrets=error", add_command)
        self.assertIn(".config/okularpartrc", self.manifest.read_text(encoding="utf-8"))

    def test_capture_does_not_update_manifest_if_chezmoi_add_fails(self):
        target = self.create_config_file()
        original = self.manifest.read_text(encoding="utf-8")
        def fail_add(*args, **kwargs):
            if "add" in args[0]:
                raise CommandError("Command failed (1): chezmoi\\nsecret detected", 1)
            return completed()

        with patch.object(settings, "require_program"), \
             patch.object(settings, "confirm", return_value=True), \
             patch.object(settings, "run", side_effect=fail_add):
            with self.assertRaisesRegex(CommandError, "secret detected"):
                settings.capture(self.config, str(target))
        self.assertEqual(self.manifest.read_text(encoding="utf-8"), original)

    def test_capture_rejects_path_already_managed_outside_manifest(self):
        target = self.create_config_file()
        with patch.object(settings, "require_program"), \
             patch.object(settings, "run", return_value=completed(str(target) + "\n")):
            with self.assertRaisesRegex(CommandError, "already managed by chezmoi"):
                settings.capture(self.config, str(target))

    def test_restore_cancellation_never_runs_apply(self):
        self.config = WorkstationConfig(
            repo=self.repo, home=self.home, hostname="workstation",
            flake_output="nixosConfigurations.workstation",
            source_dir=self.config.source_dir,
            managed_files=(".config/okularpartrc",),
        )
        with patch.object(settings, "_prefix", return_value=["chezmoi"]), \
             patch.object(settings, "_target_paths", return_value=[str(self.home / ".config/okularpartrc")]), \
             patch.object(settings, "_assert_manifest_is_managed"), \
             patch.object(settings, "confirm", return_value=False), \
             patch.object(settings, "run", return_value=completed("settings diff\\n")) as run:
            settings.restore(self.config)
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.args[0][1], "diff")

    def test_restore_applies_only_after_diff_and_confirmation(self):
        self.config = WorkstationConfig(
            repo=self.repo, home=self.home, hostname="workstation",
            flake_output="nixosConfigurations.workstation",
            source_dir=self.config.source_dir,
            managed_files=(".config/okularpartrc",),
        )
        with patch.object(settings, "_prefix", return_value=["chezmoi"]), \
             patch.object(settings, "_target_paths", return_value=[str(self.home / ".config/okularpartrc")]), \
             patch.object(settings, "_assert_manifest_is_managed"), \
             patch.object(settings, "confirm", return_value=True), \
             patch.object(settings, "run", return_value=completed("settings diff\n")) as run:
            settings.restore(self.config)
        commands = [item.args[0] for item in run.call_args_list]
        self.assertEqual(commands[0], ["chezmoi", "diff", str(self.home / ".config/okularpartrc")])
        self.assertEqual(commands[1], ["chezmoi", "apply", str(self.home / ".config/okularpartrc")])


class CliTests(WorkstationFixture):
    def test_parser_exposes_all_ten_commands(self):
        parser = build_parser()
        for command in (
            "status", "doctor", "update", "snapshot", "capture", "restore",
            "preview", "test", "apply", "rollback",
        ):
            with self.subTest(command=command):
                args = parser.parse_args([command, *([ "x" ] if command == "capture" else [])])
                self.assertEqual(args.command, command)


class DispatchTests(WorkstationFixture):
    def test_each_command_routes_to_its_handler(self):
        cases = [
            ("update", "git_update", "repo"),
            ("snapshot", "settings.snapshot", None),
            ("capture", "settings.capture", "settings.capture"),
            ("restore", "settings.restore", None),
            ("preview", "system.preview", None),
            ("test", "system.test", None),
            ("apply", "system.apply", None),
            ("rollback", "system.rollback", None),
        ]
        for command, target, marker in cases:
            with self.subTest(command=command):
                namespace = argparse.Namespace(command=command, path="settings.ini")
                if target.startswith("settings."):
                    owner = settings
                    attribute = target.split(".", 1)[1]
                elif target.startswith("system."):
                    owner = system
                    attribute = target.split(".", 1)[1]
                else:
                    owner = __import__("scripts.workstation.cli", fromlist=["git_update"])
                    attribute = target
                with patch.object(owner, attribute) as handler:
                    self.assertEqual(dispatch(namespace, self.config), 0)
                if marker == "settings.capture":
                    handler.assert_called_once_with(self.config, "settings.ini")
                elif marker == "repo":
                    handler.assert_called_once_with(self.config.repo)
                else:
                    handler.assert_called_once_with(self.config)

    def test_status_collects_all_three_status_sections(self):
        namespace = argparse.Namespace(command="status")
        with patch("scripts.workstation.cli.git_status", return_value="git clean"), \
             patch.object(settings, "status", return_value="settings clean"), \
             patch.object(system, "generation_info", return_value="generation 1"), \
             patch("scripts.workstation.cli.shutil.which", return_value="/bin/chezmoi"):
            self.assertEqual(dispatch(namespace, self.config), 0)

    def test_doctor_routes_to_doctor_handler(self):
        with patch("scripts.workstation.cli._doctor", return_value=7) as doctor:
            self.assertEqual(dispatch(argparse.Namespace(command="doctor"), self.config), 7)
        doctor.assert_called_once_with(self.config)

    def test_unknown_command_is_rejected(self):
        with self.assertRaises(CommandError):
            dispatch(argparse.Namespace(command="unknown"), self.config)


class ProcessTests(unittest.TestCase):
    def test_run_propagates_nonzero_exit_code(self):
        with patch.object(process.subprocess, "run", return_value=completed(returncode=42, stderr="failure")):
            with self.assertRaises(CommandError) as raised:
                process.run(["example", "--flag"])
        self.assertEqual(raised.exception.returncode, 42)
        self.assertIn("failure", str(raised.exception))

    def test_run_can_return_nonzero_result_when_check_is_disabled(self):
        with patch.object(process.subprocess, "run", return_value=completed(returncode=42)):
            result = process.run(["example"], check=False)
        self.assertEqual(result.returncode, 42)

    def test_missing_program_is_reported(self):
        with patch.object(process.shutil, "which", return_value=None):
            with self.assertRaisesRegex(CommandError, "not found in PATH"):
                process.require_program("nh")


if __name__ == "__main__":
    unittest.main()
