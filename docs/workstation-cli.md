# Workstation CLI — operating guide

The `workstation` command coordinates three deliberately separate parts of the workstation configuration:

| Component | Owns | Does not own |
|---|---|---|
| NixOS + Home Manager, driven by `nh` | Declarative operating-system and application configuration; system generations | Mutable application preferences excluded from Nix |
| chezmoi | Explicitly approved individual mutable application settings | Whole home directory, system-managed configuration, credentials or application data |
| Git | Reviewable history of Nix source, manifest and captured settings | NixOS generations or a backup of personal files |

The command is a convenience layer over these tools. It does not replace Git review, Nix evaluation, a tested rollback path or a separate backup system.

## Availability and bootstrap

The CLI source is connected to the active Home Manager profile through `home/configuration-management.nix`. That module declares the `workstation` launcher, Python runtime, `tomlkit`, Git, Nix and chezmoi. The native NixOS module owns `nh`; Home Manager does not configure a second nh module.

The repository currently exposes only `nixosConfigurations.audit`. It is an evaluation-only configuration with placeholder hardware and **must never be booted, tested, switched to or used for rollback**. The real `hosts/workstation` profile and `nixosConfigurations.workstation` output must be created from the physical machine's actual hardware and boot configuration first.

Consequently, the launcher is declared in source but is not yet installed or runtime-accepted on a physical workstation. Do not try to bootstrap it by activating `audit`. Until the real host output exists, the system-changing CLI commands deliberately stop with an error.

After the real host output is implemented and reviewed:

1. Keep the installer-generated hardware and boot configuration available for recovery.
2. Evaluate and build the explicit `nixosConfigurations.workstation` output using the project's approved host-migration procedure.
3. Test the configuration and retain a working previous generation before permanent activation.
4. Activate the workstation configuration through the reviewed bootstrap procedure. This installs the Home Manager launcher and its declared runtime dependencies.
5. Open a new login shell and run `workstation doctor`.

The CLI discovers the repository in this order: `--repo PATH`, `WORKSTATION_REPO`, then the current directory and its parents. The selected Git root must contain both `flake.nix` and `workstation.toml`. If automatic discovery is ambiguous, use an explicit repository path.

## Command reference

Run commands from inside the repository, or provide the repository before the subcommand:

```sh
workstation status
workstation --repo ~/Projects/nixos doctor
```

| Command | Behavior | Changes state? |
|---|---|---|
| `status` | Shows Git status, chezmoi status and the current nh generation information | No |
| `doctor` | Checks required executables, manifest/source layout, allowlisted paths and the workstation Flake output | No |
| `update` | Fetches the configured upstream and fast-forwards the current branch | Updates Git checkout only |
| `capture PATH` | Explicitly adds one eligible application settings file to chezmoi and the manifest | Yes; asks first |
| `snapshot` | Re-adds only already-allowlisted files from their current GUI-edited state | Updates chezmoi source only |
| `restore` | Shows differences and applies repository versions of allowlisted settings after confirmation | Yes; asks first |
| `preview` | Runs nh dry activation for the explicit workstation Flake output | No system activation |
| `test` | Runs temporary nh test activation | Temporarily changes the running system; target host only |
| `apply` | Previews, asks, then performs permanent nh switch | Yes; target host only |
| `rollback` | Asks, then rolls back the current NixOS generation | Yes; target host only |

Every Flake evaluation first rejects untracked `.nix` files. Every system-changing command requires the exact `nixosConfigurations.workstation` output. `test`, `apply` and `rollback` also require the current system hostname to equal `workstation`. No command silently falls back to `audit`.

### Repository update

```sh
workstation status
workstation update
workstation status
```

Update refuses to run if the worktree has any local changes. It fetches the configured upstream and uses fast-forward-only merge. If the branch has diverged or has no upstream, it stops for manual resolution. It never stashes, resets, cleans, commits or pushes. Review any incoming source changes before continuing to Nix evaluation or activation.

### Capture a new application preference

Only an individual, existing regular text file under `~/.config` can be considered. The path may be absolute or relative to the home directory:

```sh
workstation capture .config/okularpartrc
```

The command asks for confirmation, runs chezmoi with secret detection in error mode and then adds the relative path to `workstation.toml`. Secret detection is a safety net, not proof that a file contains no private information. Inspect the file yourself before approving it.

Capture rejects paths outside the home directory, repository files, symlink components, hard links, binary files, files larger than 5 MiB, known identity/credential locations and paths owned by the declarative system configuration. It does not recursively add directories.

After capture, review both the manifest and the source diff:

```sh
git status --short
git diff -- workstation.toml local-state/chezmoi
```

If the file contains account identifiers, tokens, personal paths or other private state, do not commit it. Remove the unintended source entry and manifest change before proceeding. There is no automatic commit.

The initial allowlist is intentionally empty. Okular's `~/.config/okularpartrc` is only a candidate until the actual file on the physical workstation has been inspected. Obsidian Preferences, browser profiles, VPN state, Syncthing identity, credentials, databases, caches and application data are not approved capture targets.

### Save GUI changes into Git

After editing an already-allowlisted preference through its application:

```sh
workstation snapshot
git status --short
git diff -- workstation.toml local-state/chezmoi
```

Snapshot only re-adds paths already present in `workstation.toml` and already managed by chezmoi. It does not expand the allowlist, commit or push. Review the complete diff, then create a normal Git commit yourself.

### Restore repository settings

```sh
workstation restore
```

Restore checks that every manifest entry is managed, calculates and prints each destination diff, and asks before applying. Declining the prompt leaves destination settings unchanged. Only allowlisted targets are passed to chezmoi; there is no broad home-directory apply.

### Preview, test and activate NixOS

Use this sequence only after the physical `workstation` Flake output exists:

```sh
workstation doctor
workstation preview
workstation test
workstation apply
```

- Resolve every `doctor` error first. A blocked/missing workstation output is expected until host preparation is complete.
- `preview` runs `nh os dry-activate` against the repository path and explicit hostname.
- `test` runs `nh os test` and is restricted to the actual target host. Verify the temporary configuration and recovery behavior before proceeding.
- `apply` performs another dry activation and asks before running `nh os switch`.
- `rollback` asks before invoking `nh os rollback`; use it only when the previous generation is a known-good recovery target.

Do not skip the build/test/recovery requirements in the host-migration procedure. The CLI is not a substitute for reviewing a Nix diff or ensuring that the previous generation is bootable.

## Safety and operational boundaries

- All subprocesses are invoked with argument arrays; commands do not interpolate user paths into a shell.
- A per-repository lock prevents overlapping CLI operations.
- Git update is fast-forward-only and requires a clean worktree.
- No command stages arbitrary files, creates commits, pushes, runs Flake input updates, performs garbage collection, or discards local changes.
- Nix operations refuse untracked Nix source files so a build cannot silently omit unreviewed source.
- Chezmoi always uses the repository-local source directory and repository as its Git working tree. The user's normal chezmoi state/config remains outside the repository.
- Only exact manifest paths are eligible for snapshot/restore. Source entries not listed in the manifest are not restored.
- Never add secrets, SSH/GPG keys, OAuth data, browser sessions, VPN profiles, Syncthing identities/certificates, databases, caches, vault registrations or user documents.
- If a command fails, inspect Git status and the relevant diff before retrying. The CLI does not attempt automatic repair by resetting or stashing files.

## Recovery is not backup

These mechanisms solve different problems:

- **Git** restores reviewed source and captured settings history.
- **NixOS generations / nh rollback** restore a previous system configuration.
- **chezmoi** applies selected mutable application settings from the repository.
- **A separate backup system** protects documents, projects, photos, media, vault contents and other personal data.

A successful NixOS rollback does not restore personal files. A Git repository is not a complete home-directory backup. Keep independent backups of user data and verify them separately.

## Current acceptance state

Source implementation and this operating guide are present in the repository. The CLI regression suite has been exercised only in an isolated validation harness; the complete repository Python suite, repository-wide Nix parsing/evaluation and builds still require a successful manual CI run. The physical workstation output, CLI installation and GUI/system acceptance are also pending. See [PROJECT_STATUS.md](../PROJECT_STATUS.md) and the [implementation/validation record](deferred-configuration-management.md).
