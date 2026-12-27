# CMake + C++17 starter

A minimal C++17 CMake project with Ninja and CTest.

The workstation's global VS Code settings already:
- pass `CMAKE_EXPORT_COMPILE_COMMANDS=ON` to CMake Tools;
- publish the database at `build/compile_commands.json` inside the workspace.

After opening this directory, run **CMake: Configure** once from the Command Palette. CMake Tools creates the build directory and exports the compilation database. The global CMake Tools setting keeps the database in the workspace `build/` directory (or copies it there when CMake uses another build directory), where clangd discovers it automatically. No project-level `.vscode/settings.json` or `.clangd` file is needed.

Use CMake Tools to configure/build and the VS Code Testing view to discover and run CTest tests. CMake Tools can launch or debug the selected CMake target; no custom `launch.json` is required.
