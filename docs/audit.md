## Approved target change — 2026-12-26

The earlier static audit focused on Xorg/i3/Polybar and a Hyper-V VM. The approved target is now a physical Wayland workstation using Sway, Waybar and Stylix. The old X11 implementation is a prototype/reference only. Future validation must include the actual graphics hardware and one/two monitor configurations, including mixed resolutions and pixel densities. Do not treat a VM test as proof of physical display behavior.

The following remain unverified until implemented and tested: Sway session/app rules and zero-gap tiling (inner/outer 0), Waybar single-main-output placement, user-managed movable tray overflow, persistent timer/stopwatch history, global Ctrl+Alt+M microphone mute, Waybar interactions, Kitty's minimal custom keybindings, default tab/pane controls, default close confirmation for running commands, mouse PRIMARY-vs-CLIPBOARD behavior, built-in Shell Integration with Oh My Posh, scrollback/search, and the finalized Yazi configuration (Home Manager plugin pins, One Dark theme/icons, MIME associations, XDG directory launcher, FreeDesktop trash, Wayland clipboard, native previews, Git status, bookmarks shared across instances, on-demand size calculation, archive/audio plugins, optional grid gallery, two Yazi instances and bidirectional Kitty DnD with native Wayland and XWayland apps), plus swaylock/swayidle and the 60-second inactivity delay measured from the actual lock transition (manual/automatic/pre-suspend), display power-off and wake-on-input without unlocking, per-monitor scale/hotplug, Stylix GTK/Qt coverage, generated Simp1e One Dark cursor and Vicinae window-rule workflow (focused-window detection, Wayland app_id/XWayland class matching, persistent state outside Nix store, immediate application to focused window, IPC event handling for future windows, reset behavior, and floating dialog/utility/PiP exceptions).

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
Alt+F4 closes the focused window; Alt+Q is free. Explicit i3 bindings reviewed for duplicate combinations; generated workspace keys use Alt+1/2/3/F1/F2/F3/4/5/6 and Shift variants. Yad dialogs explicitly float. The legacy WezTerm prototype uses Super+Alt+C to forward path copy to Yazi and copies selected terminal text elsewhere. Physical grave key, Cyrillic layout, process-name detection and keyd remap require runtime tests. No global bare Shift+E/X interception. Codex adjacent launcher still pending.

## Automated checks
GitHub Actions workflow runs Python compilation, Nix parsing and evaluation of the audit configuration. It does not activate or build the VM. Local execution unavailable without Nix; inspect actual workflow results before claiming success. The generated CI lock is not committed automatically.

## CI run 1
Python compilation, flake input resolution and Nix parsing passed. Evaluation failed at undefined vscode extension publisher `akamud`. Temporarily use built-in Dark Modern with shared palette overrides; exact Atom One Dark extension remains pending. Other evaluation errors may appear after this fix.

## CI run 2
Run 50402502293 passed Python compilation, input resolution, Nix parsing and full audit toplevel derivation evaluation. Updated deprecated Thunar archive plugin attribute and checkout action. Pointer cursor generation warning remains pending investigation. Full build and runtime tests have not been performed.

## Reproducible inputs
Committed flake.lock reconstructed from successful CI run 50402502293 input revisions and NAR hashes, with commit timestamps from GitHub. CI now refuses lock updates. Verification of the reconstructed lock is pending. Cursor warning deferred until the exact replacement option is verified.

## Build validation
CI now inspects the full build plan automatically. Full audit system build is available via manual workflow dispatch with full_build enabled, to avoid consuming private-repository runner minutes and disk on every push. Neither dry-run nor evaluation proves successful realization. The audit target is not bootable and must not be activated.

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
- Verify rectangular selection and recording independently on the main output and on a secondary output.
- Verify no selection can produce a combined image spanning two outputs; cross-output rectangles are rejected or constrained to one output.
- Verify the dimmed-outside/clear-inside selection overlay, Enter confirmation and Escape/Skip cancellation.
- Verify the dashed area outline remains visible throughout area recording but is excluded from the captured frames; full-main-output mode has no perimeter overlay.
- Repeat tests with different output positions, resolutions and scale factors; check that capture coordinates remain correct.
