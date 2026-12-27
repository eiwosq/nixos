# Deferred plan — workstation configuration management

**Status:** Deferred. This is not part of the active desktop/application migration sequence. Resume only when the user explicitly returns to this task or the current main migration work is complete.

**Purpose:** Add a safe, convenient workflow for applying approved NixOS changes, importing selected GUI-edited application settings into Git, restoring those settings, and rolling back system generations without reinstalling NixOS.

## Design

Use three complementary mechanisms:

- **NixOS + nh** for declarative system configuration, builds, activation and generation rollback.
- **chezmoi** for a deliberate allowlist of mutable application settings that are not already owned by Nix/Home Manager.
- **Git** for the reviewable source history of Nix configuration and captured application settings.

A single Python CLI named `workstation` will provide the user-facing commands. Home Manager remains integrated as a NixOS module; do not create a second standalone Home Manager activation path.

## Phase 1 — repository audit and preparation

1. Re-read `PROJECT_STATUS.md`, `AGENTS.md`, the active import graph and the current Flake/lock state.
2. Check the pinned Nixpkgs revision for the exact `nh` and `chezmoi` package attributes and the native `programs.nh` module options.
3. Confirm the source directory, configuration paths and command layout against the current repository architecture.
4. Define explicit ownership boundaries between Nix/Home Manager and chezmoi.

**Exit condition:** a concrete implementation map that does not duplicate declarative configuration or capture secrets.

## Phase 2 — install the tools

- Add `nh` through the NixOS configuration and `chezmoi` through Home Manager.
- Configure `programs.nh.enable` and set its Flake path only when the real workstation target/path is known.
- Do not enable `programs.nh.clean`: automatic Nix GC is already configured through `nix.gc.automatic`.
- Do not add standalone `nh home switch` or a separate Home Manager Flake output while Home Manager is managed as a NixOS module.

**Exit condition:** both tools are available in the generated system configuration and there is one activation owner.

## Phase 3 — selected application-settings store

Create a dedicated source directory, initially:

```text
local-state/
└── chezmoi/
    └── .chezmoi.toml
```

Configure chezmoi to use this source directory while keeping its working tree at the repository root.

Define a reviewed allowlist of files only. Initial candidates may include mutable settings seeded on first launch for Okular and Obsidian, but the exact files must be checked against the applications' actual paths and formats on the target system.

Ownership rules:

- Nix/Home Manager owns Sway, Waybar, Kitty, Yazi, Zsh, VS Code, Nix modules and all other settings already declared declaratively.
- chezmoi owns only selected, mutable application-owned files that users are expected to edit through application GUIs.
- Never recursively import the whole home directory, `~/.config`, or `/etc`.
- Keep passwords, tokens, SSH keys, OAuth data, VPN profiles, browser profiles/sessions, Syncthing identity/certificates, databases, caches and other secrets or mutable state out of Git.
- Do not enable encryption or secret capture by default. Consider age encryption only for a separately approved, explicitly selected use case.

**Exit condition:** a small, documented allowlist and no overlap with Nix/Home Manager ownership.

## Phase 4 — unified `workstation` CLI

Implement a Python CLI that discovers the repository root through Git and provides:

| Command | Intended behavior |
|---|---|
| `workstation status` | Show Git state, managed application-setting changes and current NixOS generation information |
| `workstation snapshot` | Run `chezmoi re-add` for already-managed allowlisted files and show the resulting Git diff |
| `workstation capture PATH` | Explicitly add one new path after checking it against the allowlist and rejecting unsafe paths |
| `workstation restore` | Show `chezmoi diff`, then apply the captured settings |
| `workstation preview` | Run `nh os dry-activate` for the physical workstation target |
| `workstation test` | Run `nh os test` for a temporary activation |
| `workstation apply` | Run `nh os switch` for persistent activation |
| `workstation rollback` | Roll back the active NixOS generation |

Safety requirements:

1. Every system-changing command must verify that `nixosConfigurations.workstation` exists. The current `nixosConfigurations.audit` output is evaluation-only and must never be activated.
2. The CLI must never fall back from `workstation` to `audit`.
3. Before Flake evaluation/build/apply, detect untracked Nix source files and warn or fail with a clear instruction to add them to the Git index. Do not automatically stage arbitrary files.
4. `snapshot` must never add arbitrary new files; new files require explicit `capture PATH`.
5. Show diffs before applying captured settings. Do not auto-commit or push.
6. Run subprocesses with argument arrays (not shell interpolation), propagate exit codes and provide actionable error messages.
7. Protect allowlisted paths against traversal and symlink escapes.

**Exit condition:** commands work against a mocked/test environment, and system mutations are impossible while only the audit output exists.

## Phase 5 — automated tests

Add unit/static tests for:

- Git-based repository-root discovery.
- Missing `nh` or `chezmoi` executables.
- Refusal to apply when `nixosConfigurations.workstation` is absent.
- Explicit refusal to target `audit`.
- Allowlist enforcement for `capture`.
- Path traversal and symlink escape rejection.
- `snapshot` limited to already-managed files and no implicit commit/push.
- Detection of untracked `.nix` files.
- Correct subprocess argument construction and exit-code propagation.

Run the project's existing Python and Nix checks at the agreed final integration stage. Keep the GitHub Actions workflow manual-dispatch-only during incremental work.

**Exit condition:** the new tests pass alongside the existing test suite and the current Flake parses/evaluates.

## Phase 6 — documentation and status

Document:

- Tool responsibilities and ownership boundaries.
- GUI edit → `snapshot` → review diff → Git commit workflow.
- Repository change → `restore` workflow.
- NixOS preview/test/apply/rollback workflow.
- The distinction between Git source history, NixOS generations and user-data backups.
- Bootstrap requirements and the reason that `audit` cannot be activated.

Update `README.md`, `PROJECT_STATUS.md` and relevant project instructions. Do not describe runtime acceptance as complete before physical testing.

**Exit condition:** the feature is documented and its implementation/validation state is recorded accurately.

## Phase 7 — physical workstation acceptance

This phase is blocked until the real hardware and boot configuration are available and `nixosConfigurations.workstation` exists.

1. Generate and review the real hardware configuration on the physical computer.
2. Configure the actual repository path for `nh`.
3. Run `workstation preview`, then `workstation test`.
4. Verify that the test activation works and that reboot returns to the prior boot generation.
5. Run `workstation apply` only after successful testing.
6. Edit one allowlisted application preference through its GUI, run `workstation snapshot`, and review the Git diff.
7. Change the repository copy, run `workstation restore`, and verify the application receives the restored preference.
8. Verify `workstation rollback` and document recovery behavior.

**Exit condition:** the full bidirectional settings workflow and NixOS generation recovery have been demonstrated on the physical workstation.

## Important distinction: configuration rollback is not data backup

- Git stores declarative source and selected captured settings.
- NixOS generations preserve system closures for activation rollback.
- chezmoi applies selected mutable application settings.
- User documents, projects, media and other personal data require a separate backup strategy.

None of these mechanisms alone is a complete backup of user data.
