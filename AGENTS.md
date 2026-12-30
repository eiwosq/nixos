# Project instructions

## Mandatory context bootstrap for every new chat

Before planning, estimating completion, or changing files:

1. Read `PROJECT_STATUS.md` first. It is the authoritative current-state summary.
2. Check the repository, branch and current HEAD. Compare HEAD with `verified_code_revision` in `PROJECT_STATUS.md`. If newer commits exist, inspect the commit range and refresh any affected status before relying on the summary.
3. Trace the active configuration from `flake.nix` through `hosts/audit`, `modules/host.nix`, `modules/workstation.nix`, `modules/base/`, `modules/desktop/`, and `home/workstation.nix`. For the physical machine, also inspect `hosts/bootstrap/flake.nix` and its selected profile. A file existing in the repository does not mean it is imported or active.
4. Read `docs/requirements.md` for approved user intent and `docs/application-migration-plan.md` for the current work order. Read detailed implementation documents only for the component being changed.
5. For workstation configuration-management changes, read `docs/workstation-cli.md` for operator behavior and `docs/deferred-configuration-management.md` for implementation history and validation limits.
6. Treat old audit snapshots and chronological implementation notes as evidence, not as current status. In particular, `docs/windows-coverage-audit.md` is a dated inventory snapshot; `PROJECT_STATUS.md` overrides its status claims.
7. Separate these states in every answer: source reviewed, declared in an active module, evaluated, tests passed, package built, user setup completed, runtime accepted. Never collapse them into a single "implemented" label.
8. Check actual CI/workflow runs before saying tests, evaluation or builds passed. A workflow definition, a test file, or a previous assistant statement is not evidence that the current HEAD passed.
9. Do not ask the user to repeat decisions already recorded in the requirements/status files. If repository access is unavailable, say so and request the repository or relevant files rather than guessing.

After any implementation that changes project state, update `PROJECT_STATUS.md` and the affected migration/implementation document in the same work sequence. Record tests and builds as passed only when they were actually executed, and link the run/commit when available.


- Treat docs/requirements.md as the approved design, not proof of implementation. Preserve user choices and ask before materially changing them.
- When discussing requirements, avoid asking the user to decide low-impact implementation details. Choose ordinary, well-supported defaults; ask only about choices that materially affect architecture, functionality, safety, or daily workflow.
- Implement incrementally, with small coherent commits. Keep common NixOS settings in modules/, per-host boot and hardware settings in hosts/, user settings in home/, and scripts in scripts/.
- Use stable NixOS and matching Home Manager; share nixpkgs via follows. Commit flake.lock after generating it. Do not use unpinned third-party sources or invent package names/options. Verify them against the selected revision.
- Temporary implementation state (2026-12-30): Stylix is removed from the active Flake/module graph while Workstation installation is stabilized. Do not reintroduce Stylix references or targets until the user explicitly returns to the theme-integration task. Preserve the local `home/theme.nix` adapters and fonts; `docs/themes.md` describes the intended future Stylix architecture.
- Keep one central active theme profile at a time, with Atom One Dark as the initial profile. Each future named palette must be defined once and propagated through Stylix and explicit application adapters; theme variants must reuse the same workstation modules. Prefer native options and small scripts over unnecessary custom layers. Use keyboard-first, terminal-first design with Kitty and Yazi; Yazi is the sole file manager. Do not add a second file manager without approval.
- Do not introduce packages explicitly rejected in the requirements as direct dependencies. Keep Kitty and Yazi versions compatible with native bidirectional drag-and-drop. Transitive dependencies are allowed. Do not silently replace unavailable packages.
- Preserve existing generated hardware and boot settings; do not guess identifiers, credentials or storage layout. Never commit secrets. Do not enable SSH server or automatic system updates without approval.
- During incremental implementation, do not trigger CI automatically or run it after every commit. Keep `.github/workflows/check.yml` manual-dispatch-only; run the full checks at the final integration stage unless the user explicitly requests an earlier run.
- Before activation: build, check errors, test, and retain a rollback path. Do not claim successful evaluation/build/runtime tests unless actually performed. Keep README status accurate.
- Resolve keybinding conflicts between the selected compositor (currently Sway), Kitty and terminal applications. Do not globally intercept ordinary typing (e.g. Shift+E/X) without explicit testing and approval. Test both US and RU layouts.
- Hardware-dependent panel modules must degrade gracefully. Keep mutable user data outside Nix store. Custom scripts must handle failure, concurrent runs and safe cleanup.
