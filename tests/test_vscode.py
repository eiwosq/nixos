"""Static regression checks for VS Code integration and starter templates."""

from __future__ import annotations

import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
EDITOR = (ROOT / "home/editor.nix").read_text(encoding="utf-8")
DEVELOPMENT = (ROOT / "home/development.nix").read_text(encoding="utf-8")
WORKSTATION = (ROOT / "home/workstation.nix").read_text(encoding="utf-8")
FLAKE = (ROOT / "flake.nix").read_text(encoding="utf-8")
SETTINGS = json.loads((ROOT / "home/vscode/settings.json").read_text(encoding="utf-8"))
TASKS = json.loads((ROOT / "home/vscode/tasks.json").read_text(encoding="utf-8"))
TEMPLATES = ROOT / "templates/vscode"


class VSCodeIntegrationTests(unittest.TestCase):
    def test_editor_module_is_in_the_active_home_profile(self):
        self.assertIn("./editor.nix", WORKSTATION)
        self.assertIn("home-manager.users.ilumjin = import ./home/workstation.nix", FLAKE)

    def test_makefile_tools_and_bear_are_declared(self):
        self.assertIn("marketplace.ms-vscode.makefile-tools", EDITOR)
        self.assertRegex(DEVELOPMENT, r"\bbear\b")
        self.assertIn("nix-vscode-extensions", FLAKE)

    def test_curated_extensions_are_kept_and_rejected_extensions_stay_absent(self):
        for extension in (
            "llvm-vs-code-extensions.vscode-clangd",
            "ms-vscode.cpptools",
            "ms-vscode.cmake-tools",
            "ms-vscode.makefile-tools",
            "ms-python.python",
            "redhat.java",
            "editorconfig.editorconfig",
            "bierner.markdown-checkbox",
            "openai.chatgpt",
            "openai.codex-audio",
        ):
            with self.subTest(extension=extension):
                self.assertIn(extension, EDITOR)

        for extension in (
            "akamud.vscode-theme-onedark",
            "christian-kohler.path-intellisense",
            "davidanson.vscode-markdownlint",
            "usernamehw.errorlens",
            "yzhang.markdown-all-in-one",
            "ms-python.vscode-pylance",
            "ms-vscode.cpp-devtools",
            "ms-vscode-remote.remote-wsl",
        ):
            with self.subTest(extension=extension):
                self.assertNotIn(extension, EDITOR)

    def test_clangd_database_is_published_under_build(self):
        self.assertEqual(
            SETTINGS["clangd.arguments"],
            ["--background-index", "--header-insertion=iwyu"],
        )
        self.assertEqual(
            SETTINGS["cmake.copyCompileCommands"],
            "${workspaceFolder}/build/compile_commands.json",
        )
        self.assertEqual(
            SETTINGS["cmake.configureSettings"]["CMAKE_EXPORT_COMPILE_COMMANDS"],
            "ON",
        )
        self.assertEqual(SETTINGS["C_Cpp.intelliSenseEngine"], "disabled")

    def test_global_tasks_use_c17_cpp17_and_maven(self):
        tasks = {task["label"]: task for task in TASKS["tasks"]}
        self.assertIn("C: build active file", tasks)
        self.assertIn("C++: build active file", tasks)
        self.assertIn("Maven: verify", tasks)
        self.assertIn("Maven: test", tasks)
        self.assertIn("-std=c17", tasks["C: build active file"]["args"])
        self.assertIn("-std=c++17", tasks["C++: build active file"]["args"])
        self.assertFalse(any("Spotless" in task["label"] for task in TASKS["tasks"]))

    def test_all_template_json_files_are_valid(self):
        json_files = sorted(TEMPLATES.rglob("*.json"))
        self.assertGreaterEqual(len(json_files), 5)
        for path in json_files:
            with self.subTest(path=path.relative_to(ROOT)):
                json.loads(path.read_text(encoding="utf-8"))

    def test_standalone_templates_use_the_requested_language_standards(self):
        c_tasks = json.loads((TEMPLATES / "c17/.vscode/tasks.json").read_text())
        cpp_tasks = json.loads((TEMPLATES / "cpp17/.vscode/tasks.json").read_text())
        c_commands = [arg for task in c_tasks["tasks"] for arg in task.get("args", [])]
        cpp_commands = [arg for task in cpp_tasks["tasks"] for arg in task.get("args", [])]
        self.assertIn("-std=c17", c_commands)
        self.assertIn("-std=c++17", cpp_commands)

    def test_make_template_generates_a_root_compilation_database_with_bear(self):
        make_tasks = json.loads((TEMPLATES / "make/.vscode/tasks.json").read_text())
        makefile = (TEMPLATES / "make/Makefile").read_text(encoding="utf-8")
        ignore = (TEMPLATES / "make/.gitignore").read_text(encoding="utf-8")
        self.assertIn("bear -- make clean all", [task.get("command") for task in make_tasks["tasks"]])
        self.assertIn("-std=c++17", makefile)
        self.assertIn("/compile_commands.json", ignore)
        self.assertNotIn("compile_commands-dir=build", makefile)

    def test_cmake_template_needs_no_project_level_vscode_or_clangd_config(self):
        cmake = (TEMPLATES / "cmake/CMakeLists.txt").read_text(encoding="utf-8")
        self.assertFalse((TEMPLATES / "cmake/.clangd").exists())
        self.assertFalse((TEMPLATES / "cmake/.vscode").exists())
        self.assertIn("CMAKE_CXX_STANDARD 17", cmake)
        self.assertIn("CMAKE_EXPORT_COMPILE_COMMANDS ON", cmake)
        self.assertIn("/build/", (TEMPLATES / "cmake/.gitignore").read_text(encoding="utf-8"))
        self.assertIn("build/compile_commands.json", (TEMPLATES / "cmake/README.md").read_text(encoding="utf-8"))
        self.assertIn("add_test(", cmake)

    def test_templates_do_not_add_launch_json(self):
        self.assertFalse(list(TEMPLATES.rglob("launch.json")))


if __name__ == "__main__":
    unittest.main()
