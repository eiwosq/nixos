# Waybar Popup System — shared manager architecture

**Status (updated 2026-12-28):** Stages A–D and all six Stage E view groups are source-integrated in the active Home Manager Waybar module. One GTK4 Popup Manager owns the diagnostic, Bluetooth, system-control, recording, Music Manager, Network Manager and tray views. The tray includes per-output width-aware overflow and live D-BusMenu refresh; microphone controls include a real PipeWire PulseAudio RMS meter. The former GTK3 tray host has been removed. Focused tests have been added but have NOT been run against the current branch tip. The new Waybar 0.16.0 patch has been checked for hunk counts and source-context alignment, but a full checkout application/C++ compile, Nix evaluation/build and physical Sway/GTK acceptance remain pending. Source integration is not runtime acceptance.

## 1. Goal and constraints

Provide one shared popup infrastructure for the Waybar modules that own compact controls. A popup must be anchored to the module that invoked it, remain on that module's output, fit inside the available output area, use the Atom One Dark visual language, and close on Escape, outside click, or focus loss.

The approved user-facing behavior remains defined by [requirements.md](requirements.md), especially its shared popup behavior and individual module sections. This document defines the internal architecture only.

Non-negotiable constraints:

- At most one Waybar popup may be visible at a time.
- New module popups must not each implement their own window, geometry, focus handling, theme setup, or inter-popup lock.
- Do not replace or silently change the existing approved module behavior while introducing the infrastructure.
- Keep blocking device and process operations away from the GTK main loop.
- Keep mutable settings and runtime data outside the Nix store.
- Keep GTK4 + gtk4-layer-shell for the common popup surface. GTK3 tray widgets are not embedded into GTK4; the tray is implemented through a GTK4 view backed by StatusNotifierItem/D-Bus models and menu events.
- Use the patched Waybar 0.16.0 event-command geometry contract. Do not infer a popup anchor from module order, text width, output name alone, or hard-coded screen coordinates.

## 2. Component model

The target runtime consists of three layers.

### Waybar event launcher

A small command, exposed as `workstation-popup`, is assigned to a module's click action. Waybar's patched event command provides the `WAYBAR_*` geometry environment.

The launcher:

1. Validates the requested view against a fixed allowlist.
2. Parses the geometry with the existing `popup_geometry.context_from_env()` helper.
3. Serializes a versioned request.
4. Connects to the per-session Unix-domain socket.
5. Returns a clear non-zero result if the manager cannot be reached or rejects the request.

The launcher does not import GTK, create windows, execute arbitrary commands received from IPC, or retain popup state.

### Popup Manager service

A single user service runs inside the Sway session. It owns:

- the Unix-domain control socket;
- the one active popup window;
- GTK4 Layer Shell initialization and monitor assignment;
- shared window lifecycle and dismissal behavior;
- shared geometry, caret, and theme adapters;
- popup view registration and replacement;
- orderly shutdown and socket cleanup.

The service is the only component allowed to create the common GTK4 popup surface. A GTK main-loop callback performs all GTK changes. Socket I/O and blocking backend calls must not block that loop.

The initial implementation should use one manager process and one window, not one process per view. Start it with the Sway session through a dedicated `systemd --user` service. Do not add a second independent popup daemon or retain per-view flock files as the long-term ownership mechanism.

### Popup views

Each view owns only its content and domain behavior. It must not create its own top-level window or implement a competing geometry/focus/lock mechanism.

A view has a stable identifier and a small lifecycle interface:

- construct its GTK content;
- report its preferred width and height constraints;
- update its content from asynchronous backend results;
- respond when the available content height changes, usually by constraining an internal scroller;
- release timers, signal subscriptions and worker tasks when closed.

The manager owns the window shell, caret, monitor, placement, keyboard handling, dismissal and shared styling. Domain backends remain separate modules and are called by views through bounded, asynchronous operations.

## 3. IPC contract

Use a local Unix-domain stream socket at:

```text
$XDG_RUNTIME_DIR/workstation-waybar-popup/control.sock
```

The socket directory must be owned by the current user with mode `0700`; the socket must use mode `0600`. Do not follow symlinks or delete an existing path unless it is confirmed to be a stale socket owned by the current UID. Apply a strict request-size limit and a short read/write timeout.

Protocol version 1 is newline-delimited UTF-8 JSON. The first operation is `open`:

```json
{
  "version": 1,
  "action": "open",
  "view": "bluetooth",
  "anchor": {
    "output_name": "DP-1",
    "output": {"x": -1920, "y": 0, "width": 1920, "height": 1080},
    "module_name": "custom/bluetooth",
    "module": {"x": -1840, "y": 1048, "width": 64, "height": 25}
  }
}
```

The exact schema is validated on both sides. Reject unknown protocol versions, unknown actions, unregistered view identifiers, missing or non-integer geometry values, non-positive rectangles, and module rectangles that do not intersect their reported output. The client must not be able to request a shell command, Python import path, arbitrary executable, or arbitrary file path.

A successful response is a small JSON object containing `version`, `ok`, and a stable result such as `opened`, `already-open`, or `replaced`. Errors return `ok: false` and a concise diagnostic. Responses must not include credentials, device identifiers beyond what the selected view already needs, or internal tracebacks.

### Open semantics

Preserve current behavior while centralizing ownership:

- If the same view is already open for the same module/output, a repeated `open` request is idempotent; it does not create another window or unexpectedly close the current popup.
- If a different view or a different anchor is requested, close the current view cleanly and replace it with the requested view.
- Explicit dismissal remains Escape, outside click, or loss of focus. Compact popups do not have a close X.
- The manager never allows two view windows to coexist.

These semantics avoid inventing a click-to-toggle interaction that is not required by the approved specification and differs from the current Bluetooth popup behavior.

## 4. Geometry and monitor handling

Reuse `scripts/waybar/popup_geometry.py`; do not fork a second placement algorithm.

The manager must:

1. Parse the exact Waybar module/output geometry supplied by the event launcher.
2. Find exactly one GDK monitor whose connector matches `output_name`. If no unique match exists, reject the request; never fall back to the primary or first monitor.
3. Measure the view after its GTK content and width constraints are established.
4. Calculate output-local GTK Layer Shell margins and caret coordinates from the real measured dimensions.
5. Keep the complete surface within the usable output bounds. If it cannot fit, constrain the view and require its long content to scroll internally. If even the shell's minimum size cannot fit, show a bounded error or refuse to open rather than allowing the window to escape the output.
6. Recalculate after view content changes and after relevant monitor/output geometry changes.
7. Preserve support for negative compositor-global output origins and logical-pixel coordinates.

The active manager obtains the usable workspace rectangle from Sway's `GET_WORKSPACES` IPC response (the visible workspace's `rect` for the exact output), rather than assuming GTK4 exposes a generic monitor work area. It verifies that this rectangle is contained by the Waybar/GDK monitor rectangle before using it as the placement bounds. GTK4 `Gtk.Widget.measure()` supplies initial natural content dimensions; after mapping, the manager reads the allocated toplevel dimensions, corrects the caret/margins, and requests a constrained default size if GTK allocated beyond the usable area. A bounded acknowledgement check closes the surface if the compositor does not apply the constrained size. The layer surface uses exclusive zone `-1`: the manager already computes a manual position inside Sway's usable workspace rectangle, so it must not ask the compositor to offset the surface around exclusive panels a second time. The view factory returns a `PopupView` (widget + optional idempotent cleanup callback), and the manager supplies a generation-checked `notify_content_changed()` callback for remeasurement.

## 5. Window lifecycle and threading

The manager is the single owner of popup visibility.

- GTK construction, updates, resizing, positioning and destruction run only on the GTK main thread.
- The socket listener validates and decodes requests off the GTK thread, then dispatches accepted operations through GLib's main context.
- Backend calls that can block use bounded subprocess timeouts and worker threads or an asynchronous API. Worker results return through the GLib main context.
- On close, the manager calls the view's idempotent cleanup hook, clears the active-view reference and invalidates its view/geometry generations. The allocation watcher and worker results must detect a replaced/closed window before updating it.
- On service termination, stop accepting clients, close the active view/window, close the socket, and remove only the socket path created by this process.
- A crashed manager must not leave a permanent lock. The socket is the single ownership endpoint; the operating system releases it with the process.

## 6. GTK4 view contract

The Python interface remains deliberately small. Use a registry mapping stable identifiers to view factories; never use an IPC value as a Python module name or class name. The active registry contains `diagnostic`, `bluetooth`, `audio-output`, `microphone`, `brightness`, `power-profile`, `timer`, `calendar`, `recording`, `music` and `tray`.

Conceptually:

```python
class PopupView:
    view_id: str

    def build(self, context, notify_content_changed) -> Gtk.Widget: ...
    def close(self) -> None: ...
```

The final signatures may be adjusted to PyGObject conventions, but preserve the ownership boundary: views return content widgets and never own the top-level window. The manager owns preferred-size measurement, available-height constraints, scrolling and placement. After a view applies changed data to its GTK widgets on the main thread, it calls `notify_content_changed()`; the manager queues a generation-checked remeasurement/reposition operation. A stale callback from a replaced view must not affect the current popup.

The common shell supplies the consistent background, border, typography, caret and spacing. It consumes the existing centralized One Dark theme values; it must not introduce a second palette.

## 7. Rollout and acceptance gates

Implement remaining views in small commits. Reuse existing domain backends when their behavior matches the approved requirements; do not add per-view GTK windows, geometry logic or popup locks.

### Stage A — transport and lifecycle skeleton

**Implementation checkpoint (2026-12-28):** version-1 request/response validation is implemented in `scripts/waybar/popup_protocol.py`; `scripts/waybar/popup_transport.py` provides the private per-session Unix socket server/client exchange, current-UID peer verification, stale-socket handling, bounded messages and identity-checked cleanup. `scripts/waybar/popup_client.py` provides the `workstation-popup diagnostic` CLI. The new `scripts/waybar/popup_manager.py` is a long-running GTK4 application with a single registered diagnostic view; `popup_manager_core.py` contains the pure request-identity/idempotency rules. Socket requests are dispatched to GTK through `GLib.idle_add`, and the application holds its GApplication lifetime between visible windows. The manager is packaged by `home/waybar.nix` and started as `workstation-waybar-popup.service` with `sway-session.target`. The common shell applies the centralized One Dark colors, exact GDK connector matching, the existing output-relative geometry helper, a caret, Escape handling and focus-loss dismissal after the window has acquired focus. Tests were added in `tests/test_popup_manager.py` and `tests/test_waybar_nix.py`, but none of the popup tests have been executed. Existing Bluetooth and tray click actions remain unchanged.


- Add the IPC protocol/schema validation and pure unit tests.
- Add the Unix-socket client and manager service.
- Add stale-socket, permissions, request-size, malformed JSON, timeout and shutdown tests.
- Add a minimal diagnostic/test view to verify open, idempotent open, replacement, Escape and focus dismissal.
- Package the client/service in Home Manager and start the service with the Sway session.
- Keep current Bluetooth and tray click actions untouched.

**Exit gate:** the diagnostic view opens only on the invoking output and position; repeated requests do not create duplicate windows; a second view replaces the first; dismissal and service restart clean up correctly.

### Stage B — shared shell and geometry acceptance

**Source progress (2026-12-28):** the manager measures each view's content using GTK4 `Gtk.Widget.measure()` after the view factory has built its widget. It uses the natural dimensions as the initial placement request, then constrains the `Gtk.ScrolledWindow` viewport so long content scrolls inside the shell. Once mapped, the manager reads the actual allocated toplevel dimensions, recalculates the placement/caret and, if GTK allocated a size outside the usable bounds, requests the constrained size through the window's size request/default size. The allocation watcher gives the compositor a bounded acknowledgement window; after five 100 ms checks without the requested constrained size being applied, it closes the popup rather than leave a surface outside the safe area. The final allocation check also rejects a width below the content's GTK minimum or a height below the minimum shell height. One allocation watcher is retained per toplevel even when Layer Shell remaps that window.

The usable area comes from `swaymsg -t get_workspaces -r`: `popup_sway.py` selects exactly one visible workspace on the invoking output and validates that its `rect` remains inside the Waybar/GDK output rectangle. `popup_geometry.calculate_placement()` intersects that usable area with the output, clamps both axes, prefers space above the invoking module and falls below when needed, then constrains height to the roomier side when neither side can fit the requested size. Since these margins are calculated against Sway's usable rectangle, the layer surface uses exclusive zone `-1`; exclusive zone `0` would ask the compositor to avoid exclusive surfaces a second time.

The manager watches Sway `output`/`workspace` events and GDK monitor-list/invalidation events. Sway IPC work-area queries run off the GTK thread, and the Sway event subscription reconnects after EOF or IPC failure. A successful (re)connection immediately schedules a fresh work-area query so changes that occurred during the disconnection are not missed. Multiple geometry notifications are coalesced through a generation-aware gate; a late query cannot overwrite a newer geometry request or a replacement view.

View identity is kept separate from anchor geometry. A new request for the same registered view, output and module updates the existing surface in place: GTK Layer Shell is rebound to the exact connector when necessary, the content widget and its asynchronous work remain alive, and its dimensions/caret/margins are recalculated. A separate geometry generation invalidates outstanding Sway queries, while the view generation remains stable so legitimate `notify_content_changed()` callbacks are not discarded during monitor movement. When an output moves or changes dimensions, the last Waybar module rectangle is rebased by normalized horizontal center and bottom-edge inset. This preserves a stable anchor for the bottom panel, but it is a heuristic, not a fresh measurement of the Waybar module after a layout reflow; exact behavior after output scaling/resolution changes still needs Sway runtime acceptance.

The view-factory contract returns a `PopupView` containing the GTK widget and an optional idempotent `close_callback`. The manager calls the cleanup hook when the view is replaced, dismissed or the manager shuts down. A stale content callback from a closed/replaced view is rejected by the view generation. A live view applies backend results on the GTK main thread, then calls `notify_content_changed()`; the manager remeasures it, updates the scroll viewport, caret ordering and Layer Shell margins. The diagnostic view is static. The Bluetooth view exercises this callback with asynchronous BlueZ state snapshots and power/connect/disconnect results.

Tests added: `tests/test_popup_geometry.py` covers usable-area bounds, negative origins, above/below selection, constrained height, no-space failures and output rebasing. `tests/test_popup_sway.py` covers visible-workspace selection, malformed/out-of-bounds rectangles, bounded IPC queries, error diagnostics and event-stream shutdown. `tests/test_popup_manager.py` covers view identity, cleanup and generation-gate behavior; `tests/test_waybar_nix.py` checks active Sway/GTK integration, view-generation isolation, monitor remapping and bounded resize handling. These tests have NOT been executed.

- Validate GTK4 measurement, `Gtk.Window.set_default_size()` and scroller behavior against the pinned Nixpkgs build.
- Validate Layer Shell margin semantics, connector/monitor geometry agreement and live resizing under Sway, including two monitors and fractional scaling.
- The Bluetooth view now exercises the generation-safe update callback with asynchronous backend results; validate its live resize and scroll behavior during Stage B runtime acceptance.
- Build the package and run the probe/manager under Sway before migrating production views.

**Exit gate:** the measured window and caret remain inside the invoking output's usable area at left/right edges, with negative monitor origins, variable content height, work-area changes, output geometry changes and compositor resize negotiation.

### Stage C — Bluetooth migration

**Source implementation checkpoint (2026-12-28):** `scripts/waybar/bluetooth_view.py` provides the registered GTK4 content view. It retains `bluetooth_control.py` as the BlueZ backend and moves refresh/action work to daemon threads, applying results on the GTK main context. The panel keeps the paired-device-only scope, adapter power switch, connect/disconnect progress and failure states, internal scrolling, device-address/battery tooltips and the Blueman Manager action. It does not expose discovery, pairing or an Add device action.

The Waybar click entry point invokes the shared `workstation-popup bluetooth` client. The old `bluetooth_popup.py` module is a compatibility shim only; it no longer creates a GTK window or implements geometry/focus handling. During the initial migration the Bluetooth launcher coordinated with the legacy GTK3 tray host. Stage D subsequently retired that host and moved the tray into Popup Manager, so Bluetooth and tray now share the same manager-owned GTK4 surface and lifecycle.

Automated tests have been added but NOT executed; Nix evaluation/build and physical Sway/GTK runtime acceptance remain pending.

**Exit gate:** accept adapter power, paired-device connect/disconnect, error recovery, list scrolling, Blueman launch, dismissal and tray exclusivity on the target Wayland workstation.

### Stage D — GTK4 tray integration

**Source implementation checkpoint (2026-12-28):** the tray is now part of the shared GTK4 Popup Manager; the legacy GTK3 tray host has been removed.

- `scripts/waybar/tray_sni.py` provides the StatusNotifierItem/D-Bus model and identity handling.
- `scripts/waybar/tray_menu.py` parses bounded D-BusMenu layouts, dispatches menu events and identifies `LayoutUpdated` / `ItemsPropertiesUpdated` invalidation signals.
- `scripts/waybar/tray_view.py` renders the GTK4 drawer, supports drag/drop and re-fetches an open menu when its D-BusMenu layout or item properties change.
- `scripts/waybar/tray_state.py` persists manual visibility and ordering in user state, and reads automatic overflow identities per output from the session runtime directory.
- `patches/waybar/0002-match-tray-ignore-identities-exactly.patch`, `0003-tray-drag-and-drop.patch` and `0004-auto-width-tray-overflow.patch` provide the pinned Waybar integration. The new overflow patch measures the bar's allocated width, subtracts visible sibling modules, then keeps the ordered SNI icons that fit and moves the rest into the GTK4 drawer. The permanent overflow module remains outside the SNI tray, so it is not hidden by the capacity calculation. Persisted item order is re-applied while Waybar is running.

Automatic overflow state is stored in `$XDG_RUNTIME_DIR/workstation-waybar/auto-hidden.json` under the relevant output name. The drawer combines that set with the user's explicitly hidden items; resizing one output therefore does not alter another output's overflow list. Manual visibility/order remain in `$XDG_STATE_HOME/workstation-panel/tray.json`.

The tray model, menu, state and Waybar integration tests have been added but NOT executed. The new Waybar C++ patch has been checked for hunk counts and exact source-context alignment against upstream Waybar 0.16.0, but full-checkout patch application and C++ compilation remain unverified. Nix evaluation/build, SNI registration and live drag/drop/overflow behavior also remain unverified. D-BusMenu update signals are now subscribed to in source; live application compatibility still needs runtime acceptance.

**Exit gate:** actual registered SNI items appear in the manager-owned drawer; dragging works in both directions; visibility and order survive restart; the overflow indicator remains fixed; moving an item does not restart its application; D-BusMenu actions invoke the correct application actions.

### Stage E — remaining popup views

**Source implementation checkpoint (2026-12-28):** all six view groups are registered in the shared GTK4 manager:

1. **Output audio and microphone** — `AudioView` uses the existing audio backend, supports device selection, mute and immediate level changes. The microphone view now runs a real PipeWire PulseAudio capture stream through `parec`, calculates 16-bit PCM RMS amplitude off the GTK main thread and displays the live level. The stream stops when the popup closes or the source is muted/unavailable; no simulated activity is used.
2. **Brightness and power profile** — dedicated GTK4 views use the existing brightness and `powerprofilesctl` backends.
3. **Timer settings and calendar** — persistent timer presets, guarded settings access while counting down, and month navigation.
4. **Recording settings** — quality presets, output folder, countdown, independent microphone/system-audio capture options and recording session controls backed by `scripts/wayland/recording.py`.
5. **Music Manager** — `MusicView` provides separate playlist and current-track panes, queue selection, playback controls, shuffle/repeat, seeking and volume. It uses the MPD service and MPRIS bridge.
6. **Network Manager** — separate Wi-Fi list and connection details, explicit scanning, saved/new-network credentials, autoconnect preference, Ethernet state and IPv4 details. Selecting an entry does not initiate a connection; password entry uses `nmcli --ask` through a PTY and does not put the password in process arguments.

The popup client allowlist and manager registry include these views. Focused timer, audio, recording, music, network and Waybar integration tests are present but have NOT been executed against the current branch tip. Nix evaluation/build and real GTK4/Sway operation remain pending.

Remaining acceptance work:

- Verify the new width-aware overflow patch with bars containing unusually wide modules, multiple outputs, narrow resolutions and live module updates. The current algorithm is horizontal-bar specific.
- Verify SNI registration, attention/passive states, D-BusMenu layout/property updates, application-specific menu actions and drag/drop against real tray applications.
- Verify the microphone RMS meter with actual PipeWire/PulseAudio sources, source switching, mute/unmute, device removal and popup dismissal.
- Verify all other controls with real PipeWire devices, brightness devices, power profiles, NetworkManager connections and displays.
- Verify the recording pipeline with actual PipeWire/PulseAudio sources and a real Wayland capture session.

Keep each domain backend separate. Reuse existing scripts where their behavior matches the requirements; do not preserve obsolete YAD menus or introduce a parallel settings application.

### Final validation

- Run the repository Python compilation and full unit suite at the integration checkpoint.
- Parse/evaluate the audit Flake and inspect the build plan; run the opt-in full build only at the agreed full-validation point.
- Keep the manual-dispatch-only workflow policy in `AGENTS.md`.
- Perform Sway/GTK4 runtime acceptance on the physical workstation when available. Do not use the evaluation-only `nixosConfigurations.audit` as a boot or activation target.
- Update `PROJECT_STATUS.md`, this document and the relevant module audit after each implementation stage. Distinguish source review, tests, evaluation, build and physical runtime acceptance.
