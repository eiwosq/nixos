# Start a new NixOS project chat

Use this message when opening a new chat inside the ChatGPT Project for this repository.

```text
We are continuing work on my NixOS workstation repository: https://github.com/eiwosq/nixos

Before suggesting or changing anything:
1. Read AGENTS.md and PROJECT_STATUS.md from the current main branch.
2. Check the current HEAD and inspect commits newer than PROJECT_STATUS.md's verified code revision.
3. Trace the active Flake/Home Manager imports. Do not treat an existing but unimported file as active.
4. Use docs/requirements.md for approved choices and docs/application-migration-plan.md for the current order.
5. Separate declared, active, evaluated, tested, built, manually configured and runtime-accepted states.
6. Do not claim tests/builds passed without checking actual results.
7. Do not repeat completed work or reopen decisions explicitly marked settled in PROJECT_STATUS.md.
8. After implementation, update PROJECT_STATUS.md and the relevant detailed document.

Start by reporting only the current task-relevant state and any real blockers. Do not ask me to repeat repository context that is already documented.
```

This prompt is a fallback for a normal ChatGPT chat. The preferred workflow is to start chats inside the dedicated ChatGPT Project and keep the repository connected as a source.

## Project instructions text

Paste this shorter block into the ChatGPT Project's **Project settings → Instructions** field:

```text
This project is for ongoing work on the private GitHub repository https://github.com/eiwosq/nixos.

At the start of every new chat, use the connected GitHub source to read AGENTS.md and PROJECT_STATUS.md from main. Check the current HEAD and inspect commits newer than verified_code_revision in PROJECT_STATUS.md before trusting the status. Trace the active NixOS/Home Manager imports; never treat files outside the active import graph as enabled.

Use docs/requirements.md for approved user choices and docs/application-migration-plan.md for the work order. Keep implementation status, evaluation, test results, builds, manual setup and physical runtime acceptance separate. Do not claim checks passed without current evidence. Do not repeat completed work or ask the user to restate recorded decisions.

After changing code or configuration, update PROJECT_STATUS.md and the relevant detailed document. Keep all secrets and personal runtime state outside Git. Never boot or activate nixosConfigurations.audit.
```
