# Git identity and SSH key profiles

The `git key` command manages named global Git identities and their SSH private-key paths. It preserves the old shorthand `git key <profile>` while adding explicit subcommands.

## Commands

```sh
git key                         # Show current global identity
git key add personal            # Add a profile interactively
git key add personal \
  --name "Git Name" \
  --email "name@example.org" \
  --key ~/.ssh/id_ed25519_personal
git key list                    # List saved profiles; * marks the active one
git key use personal            # Activate a profile
git key personal                # Compatible shorthand for 'use personal'
git key status                  # Show global settings and repository-local overrides
git key remove personal         # Remove profile metadata, not the SSH key
```

`add` prompts for missing values. Use `--replace` to update an existing profile.

## Storage and behavior

Profiles are stored in `$XDG_CONFIG_HOME/git-key/profiles.json` (normally `~/.config/git-key/profiles.json`). The directory is mode `0700`, the profile file and lock are mode `0600`, and updates use a lock plus atomic file replacement.

A profile contains only its identifier, Git `user.name`, Git `user.email`, and the path to an SSH private key. The private key itself is never copied. `git key use` updates the three global settings and attempts to load the key into the Home Manager OpenSSH agent. If the agent is unavailable, the selected key remains configured for direct SSH use.

Repository-local Git settings take precedence over global settings. `git key status` reports local overrides when run inside a repository. Removing a profile does not reset the current global Git settings and does not delete the private key.

Create profiles on the installed system after importing the corresponding SSH keys. Do not add personal identities, key files or tokens to the Nix repository.
