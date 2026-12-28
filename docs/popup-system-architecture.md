# Waybar Popup System — shared manager architecture

**Status:** Stage A manager and Stage B measured-geometry/work-area source are implemented and declared in the active Home Manager Waybar module. Only the diagnostic view is registered; production backend views are not yet migrated. Tests, Nix evaluation/build and Sway/GTK runtime acceptance remain pending.

## 1. Goal and constraints

Provide one shared popup infrastructure for the Waybar modules that own compact controls. A popup must be anchored to the module that invoked it, remain on that module's output, fit inside the available output area, use the Atom One Dark visual language, and close on Escape, outside click, or focus loss.

The approved user-facing behavior remains defined by [requirements.md](requirements.md), especially its shared popup behavior and individual module sections. This document defines the internal architecture only.

Non-negotiable constraints:

- At most one Waybar popup may be visible at a time.
- New module popups must not each implement their own window, geometry, focus handling, theme setup, or inter-popup lock.
- Do not replace or silently change the existing approved module behavior while introducing the infrastructure.
- Keep blocking device and process operations away from the GTK main loop.
- Keep mutable settings and runtime data outside the Nix store.
- Keep GTK4 + gtk4-layer-shell for the common popup surface. The existing GTK3 tray host is a special migration case and must not be embedded into GTK4 or discarded without a separate implementation decision.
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

The active manager obtains the usable workspace rectangle from Sway's `GET_WORKSPACES` IPC response (the visible workspace's `rect` for the exact output), rather than assuming GTK4 exposes a generic monitor work area. It verifies that this rectangle is contained by the Waybar/GDK monitor rectangle before using it as the placement bounds. GTK4 `Gtk.Widget.measure()` supplies the initial natural content dimensions; after mapping, the manager reads the allocated toplevel dimensions and performs a final placement/caret correction. The layer surface uses exclusive zone `-1`: the manager already computes a manual position inside Sway's usable workspace rectangle, so it must not ask the compositor to offset the surface around exclusive panels a second time. The diagnostic view is static. A production view still needs an explicit content-change/update hook so the manager can remeasure and reposition it when its content changes.

## 5. Window lifecycle and threading

The manager is the single owner of popup visibility.

- GTK construction, updates, resizing, positioning and destruction run only on the GTK main thread.
- The socket listener validates and decodes requests off the GTK thread, then dispatches accepted operations through GLib's main context.
- Backend calls that can block use bounded subprocess timeouts and worker threads or an asynchronous API. Worker results return through the GLib main context.
- On close, the manager calls the view's cleanup hook, cancels GLib sources, removes signal handlers where needed, destroys the window, and clears the active-view reference.
- On service termination, stop accepting clients, close the active view/window, close the socket, and remove only the socket path created by this process.
- A crashed manager must not leave a permanent lock. The socket is the single ownership endpoint; the operating system releases it with the process.

## 6. GTK4 view contract

The initial Python interface should remain deliberately small. Use a registry mapping stable identifiers to view factories; never use an IPC value as a Python module name or class name.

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

Implement in small commits. Keep the current Bluetooth popup and tray overflow working until each replacement has passed its own tests.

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

**Source progress (2026-12-28):** the manager now measures the diagnostic content using GTK4 `Gtk.Widget.measure()` at the selected width, uses its natural height as the placement request, and caps the `Gtk.ScrolledWindow` viewport at the available panel height. After the window is mapped, a GLib callback reads the actual allocated toplevel width/height and recalculates its Layer Shell margins and caret alignment. This final correction uses the realized window dimensions rather than assuming that the preferred size was allocated exactly.

The available area comes from `swaymsg -t get_workspaces -r`: `popup_sway.py` selects exactly one visible workspace on the invoking output and validates that its `rect` remains inside the Waybar-reported output. `popup_geometry.calculate_placement()` intersects that usable area with the output, clamps both axes, prefers the space above the invoking module and falls below when needed, and constrains the height to the roomier side when neither side fits. The content remains internally scrollable. Because the manager has already applied the workspace work-area offset to the explicit Layer Shell margins, the surface uses exclusive zone `-1`; exclusive zone `0` would also ask the compositor to avoid exclusive surfaces and could apply a second offset. The manager watches Sway `output`/`workspace` events and GDK monitor invalidation/list changes; it re-queries the work area off the GTK thread and rebuilds the one active window.

When an output moves or changes dimensions while a popup is open, the last Waybar module rectangle is rebased to the new monitor geometry using its normalized horizontal center and bottom-edge inset. This preserves a stable anchor for the bottom panel, but it is not a fresh measurement of the Waybar module after a layout reflow. Exact behavior when output scaling/resolution changes must still be accepted under Sway. The manager exposes a `notify_content_changed` callback to each view factory. A view calls it after its content has been updated on the GTK main thread; the callback is safe to invoke from a worker because it only queues a GLib callback. The manager then remeasures the content, updates the scroll viewport, reorders the caret if the popup moves above/below the anchor, and recalculates the Layer Shell margins. The diagnostic view is static and does not exercise this callback yet; production backend views still need to call it after their asynchronous results are applied.

Tests added: `tests/test_popup_geometry.py` covers work-area bounds, negative origins, side selection, constrained height, tiny/no-space cases and output rebasing. `tests/test_popup_sway.py` covers visible workspace selection, malformed/out-of-bounds rectangles and bounded IPC queries. `tests/test_popup_manager.py` covers request identity and anchor conversion; `tests/test_waybar_nix.py` checks active Sway/GTK integration. These tests have NOT been executed.

- Confirm the GTK4 measurement and scroller sizing behavior against the pinned Nixpkgs revision.
- Validate Layer Shell margin semantics, monitor geometry agreement and live repositioning under Sway, including two monitors and fractional scaling.
- Have each production view call `notify_content_changed()` after applying asynchronous backend results on the GTK main thread.
- Build the package and run the probe/manager under Sway before migrating production views.

**Exit gate:** the measured window and caret remain inside the invoking output's usable area at left/right edges, with negative monitor origins, variable content height, work-area changes and output geometry changes.

### Stage C — Bluetooth migration

- Turn `bluetooth_popup.py` into a registered content view; retain `bluetooth_control.py` as the domain backend.
- Remove the Bluetooth-specific window, file lock and duplicate geometry/focus implementation.
- Keep the exact approved paired-device scope, power control, connection states, internal scrolling and Blueman Manager action.

**Exit gate:** Bluetooth behavior is unchanged, but all window ownership and dismissal are provided by Popup Manager.

### Stage D — tray architecture decision and integration

The current overflow implementation is a GTK3 widget built around the SNI host from `nwg-panel`. GTK3 widgets cannot be embedded directly into a GTK4 popup. Before implementation, inspect the pinned `nwg-panel` SNI host/model/menu code and decide whether to reuse only its D-Bus/SNI model layer with a new GTK4 view, or retain a carefully bounded external host while the full drag-and-drop behavior is developed. Do not preserve the current Manage-button UI as the final design; the approved interaction is drag-and-drop and persistent user-owned ordering/visibility.

**Exit gate:** actual registered SNI items are presented in one manager-owned popup, drag/drop and ordering work in both directions, the arrow remains fixed, and no application is restarted when an item moves.

### Stage E — remaining popup views

Migrate and implement views in this order:

1. Output audio and microphone.
2. Brightness and power profile.
3. Timer settings and calendar.
4. Recording settings.
5. Music Manager (independent playlist and current-track panes).
6. Network Manager (independent Wi-Fi list and detail panes).

Keep each domain backend separate. Reuse existing scripts where their behavior matches the requirements; do not preserve obsolete YAD menus or introduce a parallel settings application.

### Final validation

- Run the repository Python compilation and full unit suite at the integration checkpoint.
- Parse/evaluate the audit Flake and inspect the build plan; run the opt-in full build only at the agreed full-validation point.
- Keep the manual-dispatch-only workflow policy in `AGENTS.md`.
- Perform Sway/GTK4 runtime acceptance on the physical workstation when available. Do not use the evaluation-only `nixosConfigurations.audit` as a boot or activation target.
- Update `PROJECT_STATUS.md`, this document and the relevant module audit after each implementation stage. Distinguish source review, tests, evaluation, build and physical runtime acceptance.
