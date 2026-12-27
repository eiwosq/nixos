# VS Code migration

**Reviewed:** 2026-12-28  
**Active module:** `home/editor.nix`, imported from `home/workstation.nix`.  
**Profile files:** `home/vscode/settings.json`, `keybindings.json`, `tasks.json`.

## Current implementation

VS Code is the only graphical code editor in the workstation profile. Home Manager declares its extensions, portable user settings and keybindings. Settings use the Stylix-generated theme; C/C++ Microsoft IntelliSense is disabled in favor of clangd, and the Nix-managed clangd executable is selected explicitly.

The profile includes:
- C/C++: clangd, cpptools for GDB integration (Microsoft IntelliSense disabled), GCC/G++, CMake Tools, Makefile Tools.
- Python: Python, Python Environments and debugpy.
- Java: Red Hat Java, Java Extension Pack, Java debugger/test/dependency support, Maven and Gradle.
- General workflow: EditorConfig, Markdown Checkboxes, JetBrains icons, Project Manager, Git Graph, YAML/XML/TOML, CSV, PDF/Markdown PDF, English/Russian spell checking, SQLTools and its PostgreSQL driver, ChatGPT and Codex Audio.

The extension set is declarative. Packages from Nixpkgs follow the repository's locked Nixpkgs revision; Marketplace packages use the locked `nix-vscode-extensions` input. Makefile Tools is available in that pinned Marketplace cache as stable release **0.12.17**, with a declared VS Code engine range of **^1.74.0**. The newer **0.13.37** cache entry is a pre-release and is not selected by the release-only set used here. Bear is already declared in the active `home/development.nix`; it is not duplicated in the editor module.

Intentionally excluded from the active profile: the separate One Dark theme extension (Stylix owns the theme), Path IntelliSense, Markdown All in One, Markdownlint, Error Lens, Pylance, C++ DevTools and Remote WSL. clangd remains the C/C++ language server; cpptools is retained for GDB integration.

## Tasks and templates

The global task file provides:
- C17 active-file build.
- C++17 active-file build.
- Maven verify and test.

Reusable project starters live in [`templates/vscode`](../templates/vscode/README.md):
- `c17` — one-file C17 starter.
- `cpp17` — one-file C++17 starter.
- `make` — Make + C++17 starter using Bear to regenerate a root-level `compile_commands.json`.
- `cmake` — CMake + C++17 starter using Ninja and CTest; global CMake Tools settings publish the compilation database under `build/` for clangd.

The global clangd arguments do not force a fixed `--compile-commands-dir`. CMake Tools receives `CMAKE_EXPORT_COMPILE_COMMANDS=ON` globally and publishes the generated database at `${workspaceFolder}/build/compile_commands.json` after every successful configure. clangd discovers the `build/` database automatically. Consequently, ordinary CMake projects do not need a project-level `.vscode/settings.json`, `.clangd` file or manual compile-database path. The global `cmake.configureOnOpen` remains disabled; when opening a new CMake project, run `CMake: Configure` once. The copy is then refreshed on subsequent successful configurations. Make projects continue to generate a root-level database using Bear.

## Deliberate omissions

- No Spotless task or Spotless keybinding.
- No C/C++ `launch.json`; the reusable templates focus on build/run/test tasks and do not impose a debugger configuration on every project.
- No Windows terminal profile, Windows executable paths or Windows-specific launch configuration.
- No separate One Dark theme extension; Stylix provides the theme.

## Validation state

Source-level checks cover the active Home Manager import, managed/excluded extensions, task definitions, template JSON and compile-database ownership. In the available validation environment, the C17 and C++17 starters compiled and ran, the Make starter built and ran, and the CMake starter configured with Ninja, built, generated its compile database and passed CTest.

The validation environment did not include Bear, so the Bear capture invocation has not been executed there. The Nix evaluation/build and full repository test workflow have not been run for the resulting revision. Makefile Tools discovery, VS Code tasks, extensions and debugger integration still require acceptance in a live VS Code session on the physical workstation.
