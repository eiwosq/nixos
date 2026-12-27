# Stage 2.1 — Stylix and Atom One Dark

**Status:** implemented; final automated validation deferred.

## Implemented

- Added Stylix from the matching `release-26.11` branch and pinned it in `flake.lock` to commit `7ccb2c037ad09d7e4e9ea4a6c3550409c907786e`.
- Stylix follows the root `nixpkgs` input, so it does not introduce an independently selected Nixpkgs version.
- Imported `stylix.nixosModules.stylix` into the evaluation target.
- Extended `home/theme.nix` into the single `one-dark` theme profile. The original semantic colors remain unchanged; matching Base16 slots reference those values. The remaining Base16 neutral/accent slots come from the published OneDark scheme.
- Enabled Stylix with dark polarity and an explicit Base16 scheme. There is no wallpaper configured, and Stylix therefore cannot infer or silently replace the selected palette from an image.
- Enabled system Dconf for GTK integration and the Stylix VS Code, GTK and Qt Home Manager targets. VS Code uses Stylix's generated Base16 theme; its existing FiraCode editor font and Noto Sans GTK/Qt font are supplied as the Stylix font families. Its One Dark panel colors come from the shared semantic palette. Qt uses the `qtct` platform theme and Stylix's Base16 Kvantum theme.
- Added `/etc/workstation/theme` containing `one-dark` so the active theme ID is available to future tools.

## Scope deliberately left for later parts

- Sway, Waybar and Kitty target settings are not enabled as those applications are not implemented yet.
- The remaining font sizes, emoji package confirmation, cursor and icon configuration belong to later desktop stages.
- Wallpaper selection remains a separate feature.
- The theme-switching CLI remains deferred until a physical workstation output and another validated theme exist.

## Verification

The Stylix and Base16 module definitions were reviewed against the locked 26.11-compatible sources. The Flake lock graph was assembled from the Stylix release lock and checked for dangling references before publication. The locked module APIs and font package names were also checked against the selected Nixpkgs/Home Manager revisions.

Per the project workflow, automated CI is not run during intermediate stages. Final Nix parsing, evaluation, build-plan inspection and the full build are deferred to the final integration stage. GTK/Qt appearance, VS Code theme refresh and application behavior require a running graphical session. This stage does not make the `audit` output deployable: that output retains its deliberately invalid hardware placeholder and must never be booted or activated.

## Sources

- Stylix 26.11 release: https://github.com/nix-community/stylix/tree/release-26.11
- Base16 OneDark scheme: https://github.com/tinted-theming/schemes/blob/6f92e2d42f1ecff784a7a7b2e1dc9da00a97b8b6/base16/onedark.yaml
- Stylix configuration: https://nix-community.github.io/stylix/configuration.html
