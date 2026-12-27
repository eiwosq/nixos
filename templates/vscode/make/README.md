# Make + C++17 starter

This project uses Makefile Tools to discover the Makefile and Bear to generate the compilation database used by clangd.

- `Make: Build and refresh compile database` runs `bear -- make clean all`.
- `Make: Run` builds first, then runs `build/app`.
- `Make: Clean` removes generated output.

Bear writes `compile_commands.json` to the project root. clangd discovers it from files under `src/`; the global VS Code configuration deliberately does not hard-code a `build/` directory. Generated build output and the compilation database are ignored by Git.
