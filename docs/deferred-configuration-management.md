# Workstation configuration management

**Status:** Phases 1–4 source implementation and Phase 6 documentation are complete. Phase 5 regression tests are added; repository-level validation is still pending. Phase 7 physical acceptance is blocked until the real workstation host exists. This is separate from the desktop/application migration sequence.

**Purpose:** Provide one safe interface for applying approved NixOS changes, importing selected GUI-edited application settings into Git, restoring those settings, and rolling back system generations.

## Phase 1 — audit results (completed)

### Repository and active configuration

- Repository: `eiwosq/nixos`, branch `main`.
- Audited HEAD: `a22c73205a66c2358556c9b24256d63b4ab0e946`.
- `PROJECT_STATUS.md` had verified source revision `71fea9919f60173466fc45ab72e8bd18539126a4`; the only newer commit at audit time updated status/documentation and did not change implementation code.
- The only Flake output is `nixosConfigurations.audit`. There is no `nixosConfigurations.workstation` yet. The audit output is evaluation-only and must never be activated.
- Active import path: `flake.nix` → `hosts/audit/configuration.nix` → `modules/workstation.nix` → `home/workstation.nix`.
- Home Manager is already integrated as a NixOS module. Do not add a separate Home Manager Flake output or standalone `home-manager switch` path.
- Home Manager currently declares user `ilumjin`, home `/home/ilumjin`; `xdg.configHome` is not overridden, so the normal configuration root is `~/.config`.
- The local clone's absolute path is not recorded in the repository and must not be guessed. The CLI will discover it from the current Git worktree or accept an explicit path.

### Exact pinned package and module support

The repository's locked Nixpkgs revision is:

```text
d33083e70a19ddc785e800fe616d5458c4651efb
```

At that exact revision:

| Package / module | Verified result | Integration decision |
|---|---|---|
| `pkgs.nh` | `nh` 4.5.2 | Install through the native NixOS module `programs.nh` |
| `pkgs.chezmoi` | `chezmoi` 2.74.2 | Install through Home Manager `home.packages`; no dedicated chezmoi module exists in the pinned Home Manager tree |
| `pkgs.python3Packages.tomlkit` | `tomlkit` 0.15.2 | Use for safe, style-preserving updates to the workstation TOML manifest |

The pinned NixOS module `programs.nh` exposes `enable`, `package`, `flake`, and `clean.enable/dates/extraArgs`. Enabling it installs nh system-wide. Its `flake` option exports `NH_FLAKE`. Leave this unset until the real workstation host and repository path are known.

Home Manager also contains a `programs.nh` module, but do not enable it: using the native NixOS module gives nh one system-wide owner and avoids duplicate package/environment configuration.

Do not enable `programs.nh.clean`. The project already configures automatic Nix garbage collection through `nix.gc.automatic`; enabling nh cleanup as well would duplicate cleanup ownership and produce a warning.

### Verified nh command interface

The pinned nh 4.5.2 source supports:

- `nh os dry-activate FLAKE --hostname workstation`
- `nh os test FLAKE --hostname workstation`
- `nh os switch FLAKE --hostname workstation`
- `nh os rollback`
- `nh os info --json`

The Flake installable can be passed positionally and `--hostname` explicitly selects the `nixosConfigurations` entry. The CLI must always pass the repository Flake path and `--hostname workstation`; it must not rely on the machine's current hostname (the shared profile currently declares `nixos`).

Even though rollback does not need a Flake installable, `workstation rollback` must first verify that the repository contains `nixosConfigurations.workstation`. No system-changing command may use `audit` as a fallback.

### Verified chezmoi interface and source layout

The pinned chezmoi 2.74.2 supports the global flags:

- `--source DIR` — choose the source-state directory.
- `--working-tree DIR` — explicitly choose the Git worktree.
- `--config FILE` — optional separate user configuration file.

Use these flags on every invocation:

```bash
chezmoi --source "$REPO/local-state/chezmoi" --working-tree "$REPO" ...
```

This is preferable to storing an absolute repository path in a committed chezmoi config file. The normal chezmoi configuration/state database remains in the user's XDG configuration area. The source state is a subdirectory of the existing NixOS repository; Git history remains at the repository root.

Verified command behavior:

- `chezmoi re-add TARGET...` updates only already-managed targets; with explicit target arguments it does not need to recurse through the home directory.
- `chezmoi add TARGET...` can add a new target or replace an existing source entry. Its `--secrets=error` option is available for the explicit capture path.
- `chezmoi diff TARGET...` previews differences.
- `chezmoi apply TARGET...` applies selected targets and prompts on modified destination files unless forced.

Never use chezmoi's `--exact` on a broad home or `.config` directory. All operations must use explicit allowlisted files, not recursive home-directory synchronization.

### Existing application-settings ownership

The active Home Manager profile already owns Sway, Waybar, Kitty, Yazi, Zsh, VS Code, and the other declared Nix/Home Manager configuration. These must not be captured by chezmoi.

Two existing first-launch seeds were inspected in `home/documents.nix`:

| Application | Destination | Current behavior | chezmoi decision |
|---|---|---|---|
| Okular | `~/.config/okularpartrc` | Home Manager copies the seed only if the file does not exist; Okular then owns and can modify the file | Initial candidate, but inspect the actual target file before adding it to the allowlist |
| Obsidian | `~/.config/obsidian/Preferences` | Home Manager copies the seed only if the file does not exist | Exclude initially: global preferences may contain vault registrations, paths or other mutable state. Reconsider only after inspecting and sanitizing the actual file |

No whole application profile, vault, browser profile, database, cache, identity, token or credential is eligible for capture. Obsidian vault contents remain user data under `~/Data/Notes`, not configuration.

### Implementation map established by the audit

- NixOS module: add a focused `modules/configuration-management.nix` and import it from `modules/workstation.nix`; enable native `programs.nh`, but do not set `programs.nh.flake` until the real path/host exists.
- Home Manager module: add `home/configuration-management.nix`, import it from `home/workstation.nix`, install `pkgs.chezmoi`, `tomlkit` and the `workstation` launcher.
- CLI source: `scripts/workstation/`, split into CLI, config, Git, NixOS/nh, chezmoi/settings, safety and output modules.
- Repository manifest: `workstation.toml` at the repository root. It will define the explicit host name, source-state directory and exact managed-file allowlist. Use `tomlkit` to update it when `capture` approves a new entry.
- Chezmoi source state: `local-state/chezmoi/`. Do not put a machine-specific absolute path or credentials in this directory.
- Repository discovery: accept `--repo PATH`, then `WORKSTATION_REPO`; otherwise search parent directories from the current working directory for the Git root containing `flake.nix` and `workstation.toml`. Fail clearly if no matching repository is found. Do not guess a clone location.
- Wrapper: expose `workstation` through Home Manager, using a Python entry point and explicit runtime dependencies. Use subprocess argument arrays, never shell interpolation.

**Phase 1 exit condition:** exact package/module support, active ownership boundaries, source paths and implementation locations have been checked against the pinned repository sources. Completed. No application code, Nix configuration or package declarations were changed during this audit.

## Design

Use three complementary mechanisms:

- **NixOS + nh** for declarative system configuration, builds, activation and generation rollback.
- **chezmoi** for a deliberate allowlist of mutable application settings that are not already owned by Nix/Home Manager.
- **Git** for the reviewable source history of Nix configuration and captured application settings.

A single Python CLI named `workstation` will provide the user-facing commands. Home Manager remains integrated as a NixOS module; do not create a second standalone Home Manager activation path.

## Phase 2 — install tools and initialize storage (source changes complete)

Implemented on 2026-12-28:

- Added `modules/configuration-management.nix` and imported it from the active `modules/workstation.nix`.
- Enabled the native NixOS `programs.nh` module. Its cleanup service is explicitly disabled; the existing `nix.gc.automatic` remains the sole garbage-collection owner.
- Left `programs.nh.flake` unset. The actual repository path is machine-specific and `nixosConfigurations.workstation` does not exist yet.
- Added `home/configuration-management.nix` and imported it from the active Home Manager profile.
- Installed `pkgs.chezmoi` and `pkgs.python3Packages.tomlkit` through Home Manager.
- Did not enable Home Manager's separate `programs.nh` module.
- Created root `workstation.toml` with the explicit future host/output, repository-relative chezmoi source path and an initially empty managed-file allowlist.
- Initialized `local-state/chezmoi/.chezmoiignore`. It contains no target entries; the source state is empty until a specific application file is inspected and approved.
- Added `tests/test_configuration_management_nix.py` with static checks for active imports, nh cleanup being disabled, absence of a hard-coded Flake path, and the chezmoi/TOML package declarations. Their current partial validation is recorded in Phase 5.

The empty allowlist is intentional: the Okular file remains only a candidate until the real target machine's live file is inspected. Obsidian remains excluded pending a separate review.

**Source-level exit condition:** both tools and the TOML dependency are declared in active configuration; source storage and manifest exist; there is one nh activation owner and no duplicate cleanup service. Complete.

**Validation state at Phase 2 completion:** Nix evaluation, package build, repository-level Python test execution and runtime availability were not verified. The evaluation-only `audit` output was not activated or built as part of this step. See Phase 5 for later isolated test results.

## Phase 3 — selected application-settings store

Create:

```text
local-state/
└── chezmoi/
```

Configure every chezmoi invocation with the repository-local source directory and repository root as the Git working tree. Keep the normal chezmoi state/configuration outside Git.

Define a reviewed exact-file allowlist in `workstation.toml`. Initial candidate: `~/.config/okularpartrc`, after inspecting the real file on the target system. Do not add Obsidian Preferences by default; first determine whether its live contents can be safely reduced to portable preferences.

Ownership rules:

- Nix/Home Manager owns Sway, Waybar, Kitty, Yazi, Zsh, VS Code, Nix modules and all other settings already declared declaratively.
- chezmoi owns only selected, mutable application-owned files that users are expected to edit through application GUIs.
- Never recursively import the whole home directory, `~/.config`, or `/etc`.
- Keep passwords, tokens, SSH keys, OAuth data, VPN profiles, browser profiles/sessions, Syncthing identity/certificates, databases, caches and other secrets or mutable state out of Git.
- Use chezmoi's secret detection in error mode for explicit capture, while still requiring exact path approval and a human-reviewed diff. Secret detection is a safeguard, not a guarantee.
- Do not enable encryption or secret capture by default. Consider age encryption only for a separately approved, explicitly selected use case.

**Exit condition:** a small, documented allowlist and no overlap with Nix/Home Manager ownership.

## Phase 4 — unified `workstation` CLI (source implementation complete; validation pending)

Implemented under `scripts/workstation/`:

- `__main__.py` and `cli.py` — Python module entry point, argument parsing and command dispatch.
- `config.py` — repository discovery through `--repo`, `WORKSTATION_REPO` or parent-directory Git-root search; strict validation of the manifest and repository-local chezmoi source path.
- `process.py` — subprocess execution with argument arrays, executable checks, exit-code propagation and interactive confirmation.
- `git.py` — Git status and fetch + fast-forward-only update. Update refuses any dirty worktree and never stashes, resets, cleans, commits or pushes.
- `system.py` — Flake output inspection and nh preview/test/switch/rollback commands. Every Flake evaluation first rejects untracked Nix files. Every system-changing operation requires the exact `nixosConfigurations.workstation` output; there is no audit fallback. nh receives the explicit repository path and `--hostname workstation`.
- `settings.py` — allowlisted chezmoi status/snapshot/capture/restore. It checks that manifest entries are actually managed, warns about source entries outside the manifest, only re-adds explicit manifest targets, and previews restore diffs before confirmation.
- `safety.py` — home-directory and repository containment, config-directory-only capture, traversal and symlink checks, blocked system-managed/sensitive paths, regular text-file and 5 MiB capture limits, hard-link rejection, and a per-repository process lock under the user's runtime directory.

All ten commands are wired: `status`, `doctor`, `update`, `snapshot`, `capture PATH`, `restore`, `preview`, `test`, `apply`, and `rollback`.

Home Manager now exposes the `workstation` executable through `writeShellApplication`, with Python + `tomlkit` and the required runtime tools. `nh` remains owned by the native NixOS module and is not duplicated in the Home Manager package set.

Behavioral details:

- `doctor` intentionally reports a blocked state until `nixosConfigurations.workstation` exists. The current `audit` output is never accepted as a substitute.
- `apply` runs `nh os dry-activate` first and asks for confirmation before `nh os switch`.
- `test` uses `nh os test`; `rollback` requires confirmation.
- `capture` requires an existing explicit file path and confirmation, uses chezmoi secret detection in error mode, then appends the relative path to `workstation.toml`. It does not auto-commit.
- `restore` only applies manifest-listed files and asks after showing their diffs.
- No command performs a Git commit or push. No command runs Nix Flake input updates or garbage collection.
- The current managed-file allowlist remains empty. Okular and Obsidian settings are not captured automatically.

**Source implementation exit condition:** all requested commands and their guards are present, and the executable is connected to the active Home Manager profile. Complete at source level.

**Validation state at Phase 4 completion:** repository-level tests, Python compilation, Nix parsing/evaluation and package builds had not yet been run. See Phase 5 for the later isolated test results; source presence is not runtime proof.

## Phase 5 — automated tests (suite added; repository-level validation pending)

Added `tests/test_workstation_cli.py` with 44 unit tests covering:

- Git-based repository discovery, invalid repository layouts, manifest validation and symlinked source directories.
- Strict host/output selection and rejection of `audit` as an activation target.
- Runtime-host checks before `nh os test`, `switch` and rollback operations.
- Explicit Flake and hostname arguments for nh.
- Home-directory containment, traversal, symlink, binary-file, hard-link and size checks for captured settings.
- Explicit capture, secret-detection failure handling, manifest updates and refusal to take over unmanaged chezmoi entries.
- Allowlist-only snapshots, diff-before-restore, confirmation and cancellation behavior.
- Untracked Nix-file detection, fast-forward-only Git updates, dirty-tree refusal, operation-lock contention and lock release after failure.
- Subprocess exit-code propagation, missing executables and all ten CLI subcommands.

Updated `tests/test_configuration_management_nix.py` to verify the actual Python wrapper and its TOML dependency. The manual GitHub Actions workflow now installs the pinned `tomlkit==0.15.2` test dependency before Python validation; the workflow remains manual-dispatch-only.

**Partial isolated validation:** 49 tests (44 CLI tests and 5 Nix integration static tests) passed in a temporary validation harness populated from the reviewed source snapshot. Python compilation also passed for the isolated workstation package. This did not execute the repository's complete test suite against a fresh checkout and is not a substitute for the actual CI run.

**Still pending:** run `python3 -m compileall -q scripts` and `python3 -m unittest discover -s tests -v` against the repository checkout; parse all Nix files; evaluate `nixosConfigurations.audit`; inspect its build plan. The current execution environment has no Nix executable or network access for cloning the repository, and no workflow run exists for the current HEAD. The workflow is intentionally manual and was not triggered during incremental work.

**Exit condition:** the complete repository Python suite passes and the current Flake parses/evaluates. Not yet met.

## Phase 6 — documentation and status (complete)

Added [`docs/workstation-cli.md`](workstation-cli.md), the user-facing operating guide. It documents:

- Ownership boundaries between NixOS/Home Manager + nh, chezmoi and Git.
- Current bootstrap limitation and why the evaluation-only `audit` output must never be activated.
- Repository discovery and all ten CLI commands, including state-changing behavior.
- Safe Git update and review workflow.
- Explicit application-settings capture, GUI edit → `snapshot` → diff review → manual commit, and diff-before-confirmed `restore`.
- NixOS `doctor` → `preview` → `test` → `apply` and rollback procedures.
- Path, symlink, secret, allowlist, untracked-Nix, host and concurrency safeguards.
- The distinction between source history, NixOS generations, selected settings and actual user-data backups.
- Current validation and physical-acceptance limitations.

Updated `README.md` with a direct guide link, and updated `PROJECT_STATUS.md` to record Phase 6 as complete while preserving the partial-only test status. This implementation plan remains the engineering history; the new guide is the operational entry point.

**Exit condition:** operating procedures and ownership boundaries are documented, and implementation/validation/physical-acceptance states are recorded without overstating them. Complete.

## Phase 7 — physical workstation acceptance

This phase is blocked until the real hardware and boot configuration are available and `nixosConfigurations.workstation` exists.

1. Generate and review the real hardware configuration on the physical computer.
2. Configure the actual repository path for nh.
3. Run `workstation doctor` and `workstation preview`.
4. Run `workstation test`; verify the temporary activation and reboot recovery to the prior boot generation.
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
