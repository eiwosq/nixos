## Approved target change — 2026-12-26

The earlier static audit focused on Xorg/i3/Polybar and a Hyper-V VM. The approved target is now a physical Wayland workstation using Sway, Waybar and Stylix. The old X11 implementation is a prototype/reference only. Future validation must include the actual graphics hardware and one/two monitor configurations, including mixed resolutions and pixel densities. Do not treat a VM test as proof of physical display behavior.

The following remain unverified until implemented and tested: Sway session/app rules and zero-gap tiling (inner/outer 0), layout-independent Ctrl+Esc backtick and Ctrl+Alt+Shift+T tilde input, plus unmodified physical-grave layout switching in US/RU layouts, Waybar single-main-output placement, user-managed movable tray overflow, persistent timer/stopwatch history, global Ctrl+Alt+M microphone mute, Waybar interactions, Kitty's minimal custom keybindings, default tab/pane controls, default close confirmation for running commands, mouse PRIMARY-vs-CLIPBOARD behavior, built-in Shell Integration with Oh My Posh, scrollback/search, and the finalized Yazi configuration (Home Manager plugin pins, One Dark theme/icons, MIME associations, XDG directory launcher, FreeDesktop trash, Wayland clipboard, native previews, Git status, bookmarks shared across instances, on-demand size calculation, archive/audio plugins, optional grid gallery, two Yazi instances and bidirectional Kitty DnD with native Wayland and XWayland apps), per-monitor scale/hotplug, Stylix GTK/Qt coverage, generated Simp1e One Dark cursor and Vicinae window-rule workflow (focused-window detection, Wayland app_id/XWayland class matching, persistent state outside Nix store, immediate application to focused window, IPC event handling for future windows, reset behavior, and floating dialog/utility/PiP exceptions). The swaylock/swayidle policy is now implemented declaratively (300-second automatic lock; display-off 60 seconds after confirmed lock; wake-on-input and post-resume power-on without unlocking), but its Nix evaluation/build and actual Sway/physical-hardware behavior remain unverified.

# Technical audit — initial static review

No Nix evaluation or VM test has been performed. The audit target is evaluation-only.

- Real VM hardware and boot modules intentionally absent; separate audit target added.
- Node.js 24 selected as LTS rather than 26 (provisional package fallback).
- IDEA package spelling fallback added; exact pinned package availability must be checked.
- Verify Nixpkgs/Home Manager release refs and generate lock file.
- Evaluate all package names and Home Manager options, including Fresh, Vicinae, Syncthing, KDE Connect, Ly, X11 utilities, and VS Code extensions.
- Check Python syntax, legacy i3 configuration, Kitty configuration, Yazi schema and pinned plugin compatibility, Kitty DnD protocol operation, Wayland clipboard, FreeDesktop trash, preview backends and MIME/XDG directory associations.
- Verify audio menu device selection and slider behavior, DDC mapping, XRandR dimming, recording segment recovery and timestamp continuity.
- Remaining requirements: selective tray, dynamic separators, combined hardware/software brightness, KDE Connect incoming clipboard/file events, camera blocking, input level meter, SNI tray overflow/reordering, Wayland screen recording via slurp/wf-recorder with pause/resume segmentation and FFmpeg finalization, popup placement, Codex adjacent launcher.
- Do not expose camera or clipboard data or install broad privileged helpers.
- Run a full build and boot test on the intended physical host before activation. A VM may be used for smoke tests, but physical device functions and mixed-DPI monitor behavior require real-hardware tests.

## Second static pass
Audio menu now uses a scale, falls back to pavucontrol if the current default cannot be identified, and validates numeric input before switching devices. XRandR parsing accepts negative display offsets. Network speed display caps at 9999.9 MB/s to preserve width. Stopped music hides its widget; rmpc remains independently launchable. Delta integration added using Home Manager options, pending evaluation. Legacy WezTerm, Yazi and MPD configurations inspected but not runtime validated; Kitty/Yazi bidirectional DnD is not yet runtime validated.

## Keyboard and launcher review
Alt+F4 closes the focused window; Alt+Q has no custom action. Alt+W remains the Sway tabbed-layout command; the old Windhawk Alt+W → Alt+Q and Alt+Q → Alt+F4 mappings are excluded. Yad dialogs explicitly float. The target uses Ctrl+Shift+C only inside Yazi to copy selected filesystem paths; the old Super+Alt+C path-copy shortcut is excluded. The unmodified physical grave key switches US/RU layouts, Ctrl+Esc types a literal grave, Ctrl+Alt+Shift+T types a tilde, and Super+grave toggles fullscreen without converting a floating window to tiled. These mappings, keyboard layout behavior and Right Alt → Left Ctrl still require physical runtime tests. No global bare Shift+E/X interception. Codex adjacent launcher still pending.

## Automated checks
GitHub Actions checks are manual-dispatch-only during incremental implementation. They remain available for final integration validation; normal pushes and pull requests do not start runners. The workflow checks Python compilation/tests, Flake input resolution, Nix parsing/evaluation and the audit build plan, with an optional full audit build. It never activates the audit configuration, which is not bootable.

## CI run 1
Python compilation, flake input resolution and Nix parsing passed. Evaluation failed at undefined vscode extension publisher `akamud`. Temporarily use built-in Dark Modern with shared palette overrides; exact Atom One Dark extension remains pending. Other evaluation errors may appear after this fix.

## CI run 2
Run 50402502293 passed Python compilation, input resolution, Nix parsing and full audit toplevel derivation evaluation. Updated deprecated Thunar archive plugin attribute and checkout action. Pointer cursor generation warning remains pending investigation. Full build and runtime tests have not been performed.

## Reproducible inputs
Committed flake.lock reconstructed from successful CI run 50402502293 input revisions and NAR hashes, with commit timestamps from GitHub. CI now refuses lock updates. Verification of the reconstructed lock is pending. Cursor warning deferred until the exact replacement option is verified.

## Build validation
During implementation, the workflow is invoked only by manual dispatch. Final validation should inspect the full build plan and optionally run the full audit build with full_build enabled. Neither dry-run nor evaluation proves successful realization. The audit target is not bootable and must not be activated.

## Build plan and optional panel groups
Run 50459936055 passed both jobs, including frozen flake resolution, Nix parsing, audit derivation evaluation, and build-plan dry-run. Full build was skipped. Eight local Python unit tests passed (optional music/battery status and fixed-name formatting), and the locally fetched Polybar scripts compiled. Nix parser unavailable locally; new CI run and GUI verification pending.

## Audio controls
Run 50464169633 passed both jobs including the eight previous Python unit tests, pinned audit evaluation and dry-run build plan. Full build was skipped. This iteration adds 16 hardware-independent audio tests (24 total) and all passed locally along with Python compilation of the fetched Polybar scripts. Verified simulated device switch preserves target volume, stale node IDs are refused, default changes are detected, muted label hides percentage, dialog reloads the new device level, and an active capture link is not hidden solely by default-source mute. New CI and actual Bluetooth/HDMI/input routing, Yad controls, and live input meter verification pending.


## Waybar refinement validation — 2026-12-26

- Confirm only one Waybar panel appears on the main EDID-identified output; secondary monitors must have no panel, including hotplug and reconnect.
- Verify persistent timer/stopwatch log records for start, pause, resume, reset, duration changes and completion; confirm history survives panel restart and reboot and is accessible through `workstation-panel history`.
- Verify global Ctrl+Alt+M toggles only the default PipeWire source mute, works over other applications and both keyboard layouts, and updates the Waybar microphone indicator.
- Verify arbitrary tray icons can be moved from visible area to overflow and back, their applications remain running, and the preference survives session restart. Do not treat hiding an icon via Waybar `ignore-list` as satisfying overflow.
- Verify Sway recording uses slurp + wf-recorder rather than OBS/X11 capture; test pause/resume segments, no-audio default, final FFmpeg merge and recovery of segments after failure.


## Single-monitor recording selection — validation

- With two outputs connected, pressing Enter in an empty selection selects the configured main output only.
- Verify rectangular selection and recording on the configured main output; confirm secondary outputs remain dimmed and click-through and cannot be selected or recorded.
- Verify no selection can produce a combined image spanning two outputs; cross-output rectangles are rejected or constrained to one output.
- Verify the dimmed-outside/clear-inside selection overlay, Enter confirmation and Escape/Skip cancellation.
- Verify the dashed area outline remains visible throughout area recording but is excluded from the captured frames; full-main-output mode has no perimeter overlay.
- Repeat tests with different output positions, resolutions and scale factors; check that capture coordinates remain correct.


## Third static pass — approved design versus current files (2026-12-26)

This pass inspected the active flake, Home Manager imports, NixOS modules, media/recording/file-manager configurations and migration checklist. It is a source review only; no package evaluation or build was performed.

### Target blockers found in the working tree

The target design in `docs/requirements.md` is not what the current Nix modules instantiate:

- `home/home.nix` still imports `i3.nix`, `polybar.nix` and `wezterm.nix`. There is no Sway, Waybar or Kitty configuration module yet. The selected target modules need to replace these imports rather than coexist as two active desktop stacks.
- `modules/desktop.nix` still enables Xorg/i3, selects `none+i3` in Ly and installs the i3lock PAM service. It must be replaced by the Wayland/Sway session, swaylock/swayidle and the approved authentication-agent setup.
- `home/i3.nix` has 1 px inner gaps (target: 0), maps Alt+F3 to workspace F3 (target: Alt+F3 must remain unbound), starts WezTerm, and invokes X11 tools. Do not copy its bindings verbatim. Port the approved mapping list and verify both keyboard layouts.
- `home/polybar.nix` and `scripts/polybar/` are X11/Polybar code with dependencies including XRandR, xdotool, XWinInfo and stalonetray. They are useful as behavior references only; Waybar placement, output selection, brightness, tray overflow and panel helpers must be reimplemented/tested for Wayland.
- `home/wezterm.nix` explicitly disables Wayland and uses a software frontend. Kitty is the approved replacement; no WezTerm runtime configuration should remain imported in the target profile.
- `home/yazi.nix` still launches Xarchiver and sets Thunar as the directory handler; it also contains custom file-operation mappings that were explicitly deferred. The target must use Yazi's built-in operations, `ouch` for archive work, Kitty for directory windows and no second file manager.
- `modules/files.nix` enables Thunar/XFConf and its archive plugin. Remove this old file-manager stack when the Yazi-only target is enabled.
- `home/storage.nix` installs Xarchiver and maps archive MIME types to it. Use the approved Yazi archive workflow and 7-Zip integration instead.
- `home/appearance.nix` is a legacy reference and still selects Bibata Modern Classic and Adwaita-dark; it is not imported by the target profile. The active target imports `modules/theme.nix`, which enables Stylix with the central Base16 One Dark profile and exposes VS Code, GTK and Qt integration. The generated Simp1e One Dark cursor remains a later task.
- `home/media.nix` still includes HandBrake, maim and an X11 screenshot helper; `home/recording.nix` still depends on slop. HandBrake is now explicitly excluded. FFmpeg remains required. The screenshot and recording chain must be replaced with Wayland-compatible portal/slurp/wf-recorder mechanisms after checking the pinned package versions. Flameshot remains provisional until its Wayland capture/annotation behavior is verified.
- `flake.nix` currently exposes only `audit`; there is no deployable physical `workstation` output. The audit output imports `hosts/audit/configuration.nix` and the reusable target profile, with a deliberately invalid hardware placeholder. It is evaluation-only and must not be activated.
- The tracked `hosts/vm` tree has no physical workstation hardware/boot profile. README bootstrap instructions have been updated to prohibit copying the actual machine's hardware files into the VM profile; a dedicated workstation output must be added during host migration.
- `docs/windows-migration.md` still contained old i3/Polybar/HandBrake/Xarchiver migration rows. Those entries are being aligned with the final Sway/Waybar, no-HandBrake and Yazi-only decisions. Older source inventory records may mention excluded software; that is historical evidence, not an installation request.

### Approved implementation sequence

1. **Separate the host from the old prototype.** Extract reusable system settings from the legacy VM profile, define shared target modules, and add an evaluation-only target that imports the same new Sway/Wayland modules as the future physical workstation. Add `hosts/workstation` only when the real machine's generated hardware and boot settings are available. Keep the old VM profile clearly isolated.
2. **Establish the graphical foundation.** Stage 2.1 (Stylix and the central Base16-compatible Atom One Dark profile) is implemented. Next configure the remaining font sizes/cursor, Wayland, Sway, Ly, policy agent, lock/display power behavior, output-independent keybindings and basic autostart. Keep the active palette behind the named theme-profile interface described in `docs/themes.md`, with One Dark as the only initial profile.
3. **Build the desktop workflow.** Implement Kitty, Yazi, Waybar and Vicinae, followed by the Wayland screenshot/recording helpers and remaining desktop services. Add the `theme` switch command only when a real workstation output and at least one additional validated theme profile exist. Treat per-application reload behavior, tray overflow, layer-shell overlays, brightness and monitor hotplug as explicit test targets.
4. **Migrate application groups.** Reconcile development, browsers/communications, multimedia, documents and storage modules with the approved list. Keep mutable profiles and secrets outside Git; do not add excluded programs back as convenience dependencies.
5. **Validate in layers.** Run formatting, Nix parsing, Python tests, audit derivation evaluation and a dry-run; then attempt a full audit build. Finally test the physical host, GPU/audio, monitor hotplug/mixed DPI, capture, camera/microphone, Docker rootless mode and all interactive workflows. A VM smoke test cannot replace physical display testing.

### Decisions that do not need more user input

Use the approved choices already in `docs/requirements.md`: Sway instead of i3, Waybar instead of Polybar, Kitty instead of WezTerm, Yazi as the sole file manager, zero inner/outer gaps, unbound Alt+F3, Atom One Dark as the initial Stylix theme with a named-profile switching architecture, FFmpeg retained, HandBrake/Xarchiver/Thunar excluded, and rootless Docker. Pick routine package/module organization and helper implementation details according to the simplest maintained NixOS/Wayland solution.

### Hardware-dependent items to defer until the physical workstation is available

Do not guess bootloader, filesystem/device identifiers, GPU driver, display EDIDs/scales, main-monitor identity, DDC brightness mapping, battery availability or audio-device names. Collect these from the target system and validate them there. This is a deployment prerequisite, not a reason to delay the hardware-independent desktop migration.


## Application settings source audit — 2026-12-26

The Windows backup repository contains user-specific configuration that must be examined before application modules are implemented. The detailed source map is now in [application-migration.md](application-migration.md). This corrects the earlier sequencing: installing an application is not sufficient when the backup contains preferences, shortcuts, scene layouts, playback behavior, sync policies or security settings. Do not copy entire Windows profiles; port/adapt only reviewed settings.


## Application preference migration CI — run 52019464635

- Nix job passed locked-input resolution, Nix parsing, evaluation of `nixosConfigurations.audit`, and build-plan inspection. The full system build was skipped by the workflow.
- Python source compilation passed.
- The Python unit-test job remains failing in three existing panel tests: the two no-player/stopped music cases and the paused-player formatting case. The same three tests failed with the same assertions in the immediately preceding pre-migration run 52017338383, so these failures predate the application preference migration.
- No physical Wayland session, GUI, monitor, audio, camera, or recording runtime tests were performed.


## Zsh helper migration — 2026-12-27

The WSL backup functions and file-object clipboard commands have been ported to the Linux configuration. Pending runtime checks on the target Wayland session:
- Validate `cf` / `pf` round trips with Kitty, Yazi and GUI file managers using `text/uri-list`, including directories, Unicode/space-containing paths and existing-name conflicts.
- Verify `backup_size` and `backup` against representative `.backupignore` rules, empty directories, symlinks, archive integrity and password-protected 7z archives.
- CI parse/evaluation is not a substitute for these runtime checks.


## Host separation — 2026-12-27

Stage 1 is implemented in the repository:

- Shared system services and settings are aggregated by `modules/common.nix`.
- `modules/workstation.nix` is the reusable target system profile. It imports the shared base and the target Wayland desktop entry point. The future physical host must reuse this module rather than importing VM-specific settings.
- `home/workstation.nix` is the target Home Manager profile. It imports the Wayland desktop entry point and the application groups that are currently independent of the old X11 desktop stack. The old `home/home.nix` profile remains a legacy reference.
- `hosts/audit/configuration.nix` imports the reusable workstation profile. `hosts/audit/placeholder-hardware.nix` supplies only an invalid root device and disables GRUB for evaluation; the output is not bootable.
- The audit output no longer imports `hosts/vm/configuration.nix`. The X11/i3 and Thunar modules were moved to explicitly named legacy modules and remain referenced only from `hosts/vm/configuration.nix`.
- The old VM boot and hardware files are absent from the tracked tree. The broken `nixosConfigurations.vm` output was therefore removed instead of inventing device identifiers or boot settings. The legacy source profile remains preserved; a VM output can be restored only with real VM boot/hardware configuration.
- The target Wayland system and Home Manager entry-point modules remain the integration points for later desktop work. Stylix and One Dark are now implemented; Sway, Ly, the remaining fonts/cursor, locking and session services are still pending.

Historical validation status for the host-split milestone: the earlier workflow run validated Nix parsing, audit evaluation and build-plan inspection. Current incremental work uses manual-only CI; full builds and all GUI/runtime checks are deferred to final integration.


## System-wide theme switching decision — 2026-12-27

Atom One Dark remains the only active and implemented palette. The approved future mechanism is documented in [themes.md](themes.md):

- Define each theme once as a declarative profile (Base16 scheme plus semantic application roles).
- Generate theme-specific Flake configuration outputs from the same workstation modules. Switching selects a NixOS generation; it does not rewrite application files or require impure Nix evaluation.
- The planned `theme` command will list profiles, report the active profile and switch to a named profile. It will be implemented after the physical workstation output and a second validated palette exist.
- Sway/Waybar and other applications receive targeted reload handling. Applications that cannot safely reload remain open and adopt the new colors on next launch; unsaved work must never be discarded automatically.
- Wallpaper choice is independent. An explicit Stylix Base16 scheme prevents wallpaper-derived palette generation from unexpectedly changing application colors.

This is an architectural decision, not an implemented switcher. No alternative palette or new theme package has been added.
