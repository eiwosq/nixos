from __future__ import annotations
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "git" / "key.py"
SPEC = importlib.util.spec_from_file_location("git_key", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
git_key = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(git_key)


class GitKeyTests(unittest.TestCase):
    def test_missing_store_is_empty(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "git-key" / "profiles.json"
            self.assertEqual(git_key.load_store(path), {"version": 1, "profiles": {}})

    def test_store_round_trip_and_private_permissions(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "git-key" / "profiles.json"
            data = {"version": 1, "profiles": {"work": {
                "git_name": "Ada Lovelace", "git_email": "ada@example.org",
                "ssh_key": "/home/test/.ssh/work key",
            }}}
            with git_key.locked_store(path):
                git_key.save_store(path, data)
            self.assertEqual(git_key.load_store(path), data)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)

    def test_rejects_symlinked_store(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "target.json"
            target.write_text('{"version":1,"profiles":{}}', encoding="utf-8")
            link = root / "profiles.json"
            link.symlink_to(target)
            with self.assertRaises(git_key.GitKeyError):
                git_key.load_store(link)

    def test_rejects_symlinked_lock(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "git-key" / "profiles.json"
            path.parent.mkdir()
            path.with_suffix(path.suffix + ".lock").symlink_to(root / "target.lock")
            with self.assertRaises(git_key.GitKeyError):
                with git_key.locked_store(path):
                    self.fail("Symlinked lock must be rejected")

    def test_ssh_command_quotes_paths_with_spaces(self):
        key = "/home/test/.ssh/personal key"
        self.assertEqual(git_key.key_from_command(git_key.ssh_command(key)), key)

    def test_profile_validation(self):
        git_key.validate_profile("work-2026")
        with self.assertRaises(git_key.GitKeyError):
            git_key.validate_profile("bad profile")
        with self.assertRaises(git_key.GitKeyError):
            git_key.validate_profile("status")

    def test_add_and_use_updates_global_git_config(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            key = root / "ssh" / "key with spaces"
            key.parent.mkdir()
            key.write_text("not a real key; no ssh operation is performed", encoding="utf-8")
            env = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "GIT_CONFIG_GLOBAL": str(root / "gitconfig"),
                "SSH_AUTH_SOCK": "",
            }
            with patch.dict(os.environ, env, clear=False):
                self.assertEqual(git_key.main([
                    "add", "work", "--name", "Ada Lovelace",
                    "--email", "ada@example.org", "--key", str(key),
                ]), 0)
                self.assertEqual(git_key.main(["use", "work"]), 0)
            def get(name):
                return subprocess.run(
                    ["git", "config", "--file", env["GIT_CONFIG_GLOBAL"], "--get", name],
                    check=True, capture_output=True, text=True,
                ).stdout.strip()
            self.assertEqual(get("user.name"), "Ada Lovelace")
            self.assertEqual(get("user.email"), "ada@example.org")
            self.assertEqual(git_key.key_from_command(get("core.sshCommand")), str(key.resolve()))
            saved = json.loads((Path(env["XDG_CONFIG_HOME"]) / "git-key/profiles.json").read_text())
            self.assertEqual(saved["profiles"]["work"]["ssh_key"], str(key.resolve()))

    def test_legacy_profile_argument_means_use(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            key = root / "key"
            key.write_text("placeholder", encoding="utf-8")
            env = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "GIT_CONFIG_GLOBAL": str(root / "gitconfig"),
                "SSH_AUTH_SOCK": "",
            }
            with patch.dict(os.environ, env, clear=False):
                git_key.main(["add", "legacy", "--name", "Legacy User",
                              "--email", "legacy@example.org", "--key", str(key)])
                self.assertEqual(git_key.main(["legacy"]), 0)

    def test_git_alias_forwards_arguments_to_manager(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            wrapper = bin_dir / "git-key"
            wrapper.write_text(
                f"#!/bin/sh\nexec {sys.executable!r} {str(SCRIPT)!r} \"$@\"\n",
                encoding="utf-8",
            )
            wrapper.chmod(0o755)
            key = root / "ssh" / "test-key"
            key.parent.mkdir()
            key.write_text("placeholder", encoding="utf-8")
            env = os.environ.copy()
            env.update({
                "PATH": str(bin_dir) + os.pathsep + env.get("PATH", ""),
                "GIT_CONFIG_GLOBAL": str(root / "gitconfig"),
                "XDG_CONFIG_HOME": str(root / "config"),
                "SSH_AUTH_SOCK": "",
            })
            subprocess.run(["git", "config", "--global", "alias.key", "!git-key"],
                           env=env, check=True, capture_output=True, text=True)
            added = subprocess.run([
                "git", "key", "add", "demo", "--name", "Test User",
                "--email", "test@example.org", "--key", str(key),
            ], env=env, check=True, capture_output=True, text=True)
            self.assertIn("Added Git profile: demo", added.stdout)
            listed = subprocess.run(["git", "key", "list"], env=env,
                                     check=True, capture_output=True, text=True)
            self.assertIn("demo", listed.stdout)
            used = subprocess.run(["git", "key", "demo"], env=env,
                                  check=True, capture_output=True, text=True)
            self.assertIn("Active global Git profile: demo", used.stdout)


if __name__ == "__main__":
    unittest.main()
