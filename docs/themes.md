# Theme profiles and system-wide switching

> **Temporary implementation status (2026-12-30):** Stylix has been removed from the active Flake and module graph while Workstation installation is stabilized. `home/theme.nix` and the manually themed application adapters remain, but the Stylix targets described below are not currently active. This document records the intended future integration; it is not a description of the current runtime configuration. The approved long-term requirement remains to restore Stylix after a separate compatibility review.

## Current selection

**Atom One Dark** remains the initial and only approved theme. The profile is implemented in `home/theme.nix`: it retains the existing semantic roles and a Base16-compatible scheme intended for future Stylix integration. Matching Base16 slots reuse the existing semantic values; the remaining neutral/accent slots follow the published OneDark palette. The Base16 data is currently dormant because Stylix is not imported.

No second palette is being added yet. The purpose of this document is to establish how additional themes will be integrated without creating independent configuration copies.

## Goals

- One active theme profile controls the visual language of the whole desktop.
- Each palette is defined once and consumed by Stylix plus small adapters for applications without a suitable Stylix target.
- Switching does not edit tracked files, rewrite configuration under the Nix store or rely on impure Nix evaluation.
- Wallpaper selection is independent from color-theme selection.
- Switching preserves running applications and unsaved work.

## Declarative profile model

Named themes are organized as declarative Nix data, one definition per theme. The current profile in `home/theme.nix` contains:

1. A stable ID and display name.
2. A Base16-compatible scheme consumed by `stylix.base16Scheme`.
3. Semantic color roles for targets that need colors outside the Base16 slots (for example, window borders, status severity or selected-file decorations).
4. Any target-specific adjustments that cannot be represented by the shared Base16 colors.

The initial profile is `one-dark`. The current Sway, Dunst, Kitty, Waybar and Yazi modules use explicit adapters that read the semantic roles from this file. VS Code currently uses its built-in Default Dark Modern theme; Firefox no longer has the generated Firefox Color extension. GTK/Qt theme generation through Stylix is inactive. When Stylix is restored, assign clear ownership for each option so generated targets do not collide with explicit adapters. Other profiles are added only after their contrast, syntax highlighting and desktop appearance have been reviewed.

Do not define a separate copy of the same color values in Kitty, Yazi, Waybar, Sway or VS Code. A target may map shared semantic roles to its own syntax, but the actual hex values must come from the selected profile.

## One workstation, multiple Flake outputs

A single Flake constructor will create the NixOS configuration using:

- the common workstation system modules;
- the same hardware profile;
- the same Home Manager modules;
- the same package versions and lock file;
- one selected theme profile.

Once the physical workstation output exists, expose one named configuration per available theme, using a stable naming convention such as:

- `workstation-one-dark`
- `workstation-<theme-id>` for each later profile.

These are alternative generations of the same workstation, not separate machines. The hostname, user, hardware settings, applications and services remain unchanged. Only the theme argument differs.

The evaluation-only `audit` output continues to use One Dark until alternative profiles exist. Do not create fake theme variants solely to populate the Flake.

## User-facing command

After a physical workstation output and at least one additional validated theme are available, provide:

- `theme list` — list installed theme profiles.
- `theme current` — show the active theme ID.
- `theme <theme-id>` — switch to that profile.

The command will select the corresponding Flake output and invoke the normal NixOS generation switch. It must:

- reject unknown profile IDs without changing anything;
- show which profile is being activated;
- build/evaluate before activation and leave the previous generation available for rollback;
- serialize concurrent invocations;
- avoid modifying the Git working tree;
- report failure without claiming that a theme switch succeeded;
- expose the active profile from the running system configuration (for example, via a generated `/etc/workstation/theme` file).

This uses the normal NixOS deployment path rather than an imperative collection of per-app config rewrites. Nix store sharing means common system packages and modules remain shared between theme variants.

## Application reload behavior

After Stylix is restored, it should supply a common scheme to supported targets. For targets that Stylix does not cover adequately, use small templates/adapters which read the selected profile's normalized colors. Do not maintain independent palettes in application modules.

After a switch:

- Reload Sway through its IPC interface.
- Restart Waybar or other session components only when restarting them is safe and does not interrupt user work.
- Use a supported reload API for Kitty or other applications only after it has been verified against the pinned package version.
- Do not automatically close VS Code, browsers, document viewers, terminals or other user applications. Where an application only reads its theme at startup, tell the user that it will adopt the new theme the next time it is launched.
- GTK/Qt and individual applications may have different refresh semantics. Test and document each target instead of promising a simultaneous live update everywhere.

The command should provide a clear result indicating whether each relevant target was reloaded, restarted or requires a future application restart.

## Wallpaper independence

Wallpapers are selected through a separate command/workflow and stored outside the Nix store in the user's data directory. Choosing a photograph or a solid background must not alter the active color theme.

When Stylix is restored, keep `stylix.base16Scheme` explicitly set for every theme profile. Stylix can generate a palette from an image when no explicit scheme is configured; that behavior is not desired for this workstation because it would make application colors depend on the wallpaper.

This does not prevent Stylix or Sway from applying the selected wallpaper. It only keeps wallpaper selection and theme selection independent.

## Validation

For every new theme profile, validate:

- Base16 slot mapping and contrast for foreground/background pairs;
- syntax highlighting in C++, Python, Java and shell;
- Sway borders, focus and workspace appearance;
- Waybar modules, popups, selected/disabled states and notification colors;
- Kitty prompt, selection, cursor and scrollback colors;
- Yazi listings, selection, previews and plugin UI;
- VS Code editor, terminal, diff, diagnostics and extension-owned views;
- GTK and Qt applications, including Crow Translate and Okular;
- switch to the new profile and back to One Dark;
- behavior with already-running applications and unsaved documents;
- rollback after a failed build or activation.

A theme is not considered system-wide merely because Stylix evaluates: every relevant application target must be visually checked.

## References

- Stylix configuration and explicit Base16 schemes: https://nix-community.github.io/stylix/configuration.html
- Stylix NixOS options: https://nix-community.github.io/stylix/options/nixos.html
