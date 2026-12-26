# Project instructions

- Treat docs/requirements.md as the approved design, not proof of implementation. Preserve user choices and ask before materially changing them.
- When discussing requirements, avoid asking the user to decide low-impact implementation details. Choose ordinary, well-supported defaults; ask only about choices that materially affect architecture, functionality, safety, or daily workflow.
- Implement incrementally, with small coherent commits. Keep common NixOS settings in modules/, per-host boot and hardware settings in hosts/, user settings in home/, and scripts in scripts/.
- Use stable NixOS and matching Home Manager; share nixpkgs via follows. Commit flake.lock after generating it. Do not use unpinned third-party sources or invent package names/options. Verify them against the selected revision.
- Keep one central active theme profile at a time, with Atom One Dark as the initial profile. Each future named palette must be defined once and propagated through Stylix and explicit application adapters; theme variants must reuse the same workstation modules. Prefer native options and small scripts over unnecessary custom layers. Use keyboard-first, terminal-first design with Kitty and Yazi; Yazi is the sole file manager. Do not add a second file manager without approval.
- Do not introduce packages explicitly rejected in the requirements as direct dependencies. Keep Kitty and Yazi versions compatible with native bidirectional drag-and-drop. Transitive dependencies are allowed. Do not silently replace unavailable packages.
- Preserve existing generated hardware and boot settings; do not guess identifiers, credentials or storage layout. Never commit secrets. Do not enable SSH server or automatic system updates without approval.
- Before activation: build, check errors, test, and retain a rollback path. Do not claim successful evaluation/build/runtime tests unless actually performed. Keep README status accurate.
- Resolve keybinding conflicts between the selected compositor (currently Sway), Kitty and terminal applications. Do not globally intercept ordinary typing (e.g. Shift+E/X) without explicit testing and approval. Test both US and RU layouts.
- Hardware-dependent panel modules must degrade gracefully. Keep mutable user data outside Nix store. Custom scripts must handle failure, concurrent runs and safe cleanup.
