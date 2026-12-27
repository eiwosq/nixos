# CMake + C++17 starter

This project uses CMake Tools, Ninja and CTest. The workspace settings select Ninja, configure into `build/` and enable compile database generation. The accompanying `.clangd` file points clangd at that project-local database.

CMake Tools can configure the project when it opens. The included tasks also provide explicit CLI equivalents:

- `CMake: Configure` — configure with Ninja and export `compile_commands.json`.
- `CMake: Build` — build the configured project.
- `CMake: Test` — build, then run CTest.
- `CMake: Run` — build, then run the example.

Generated build output is ignored by Git. No global clangd compilation-database path is needed.
