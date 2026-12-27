# VS Code project templates

Copy the contents of one template directory into a new project directory. For example:

```sh
mkdir -p ~/Projects/example-c
cp -a templates/vscode/c17/. ~/Projects/example-c/
code ~/Projects/example-c
```

Available templates:

- `c17` — one-file C17 project with build/run tasks.
- `cpp17` — one-file C++17 project with build/run tasks.
- `make` — C++17 Make project, Makefile Tools integration and Bear-generated `compile_commands.json`.
- `cmake` — C++17 CMake project using Ninja and CTest; global CMake Tools settings publish `build/compile_commands.json` for clangd without project-level editor configuration.

They use the toolchain already declared by the workstation profile: GCC/G++, Make, Bear, CMake, Ninja and clangd. They intentionally contain no `launch.json`; add debugger-specific configuration only inside a project that needs it.
