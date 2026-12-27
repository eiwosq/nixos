# CMake + C++17 starter

A minimal C++17 CMake project with Ninja and CTest.

The workstation's global VS Code settings already:
- pass `CMAKE_EXPORT_COMPILE_COMMANDS=ON` to CMake Tools;
- ask CMake Tools to copy the generated database to the workspace root as `compile_commands.json`.

After opening this directory, run **CMake: Configure** once from the Command Palette. CMake Tools creates the build directory and exports the compilation database. It then copies the database to the project root, where clangd discovers it automatically. No project-level `.vscode/settings.json` or `.clangd` file is needed.

Use CMake Tools to configure/build and the VS Code Testing view to discover and run CTest tests. CMake Tools can launch or debug the selected CMake target; no custom `launch.json` is required.
