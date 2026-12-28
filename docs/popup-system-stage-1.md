# Popup System — Stage 1: geometry and technology proof

**Status:** source implementation and declarative integration added; Nix build and Wayland runtime acceptance pending.

## Goal

Prove the two foundations required by every future popup:

1. Waybar can pass the exact geometry of the module that received the event.
2. A GTK Layer Shell window can be assigned to that output and placed using output-local logical coordinates.

This stage intentionally does not implement the popup daemon, IPC protocol, popup lifecycle manager or any production panel view. Those are later stages.

## Findings

### Waybar 0.16.0 does not pass module geometry to event commands

The repository's pinned Waybar package is 0.16.0. Its generic `AModule::handleUserEvent()` and `AModule::handleScroll()` execute configured commands through `util::command::forkExec()`. Those event commands receive neither the clicked module's rectangle nor its output rectangle. The `custom` module's `WAYBAR_OUTPUT_NAME` handling is part of its update/exec path and does not solve click/scroll geometry.

Waybar already has the necessary data internally:

- `Bar::configureGlobalOffset()` calculates the bar's global logical origin from the selected `Gdk::Monitor` geometry and the bar's position/margins.
- Each module owns a GTK `event_box_` widget with an allocation that can be translated into the bar window's coordinate space.
- The bar owns the output name, selected monitor and current window dimensions.

The upstream Waybar issue [#5410](https://github.com/Alexays/Waybar/issues/5410) requests exposing module/bar geometry to event handlers. The pinned source does not provide that interface, so the project carries a small version-guarded patch instead of estimating geometry from module order or text width.

### Chosen GUI stack: GTK4 + gtk4-layer-shell

The pinned Nixpkgs revision contains:

- GTK 4.24.1;
- gtk4-layer-shell 1.3.0;
- Python PyGObject bindings through `python3Packages.pygobject3`.

The upstream gtk4-layer-shell API supports output selection, edge anchors, margins, layer selection and keyboard interactivity. Its documentation identifies Sway/wlroots as supported compositor targets and exposes GObject Introspection bindings suitable for Python.

GTK4 is selected for new popup infrastructure. The existing tray overflow host remains GTK3 at this stage; it is deliberately not migrated until the dedicated tray integration step. This avoids changing a currently separate subsystem before the new window foundation has been runtime-accepted.

## Implementation added

### 1. Version-guarded Waybar patch

`patches/waybar/0001-export-module-geometry-to-event-commands.patch` is applied to the locked Waybar 0.16.0 package in `home/waybar.nix`.

The patch:

- associates the owning `Bar` object with its GTK top-level window;
- resolves the clicked/scrolling module's top-level bar window;
- translates the module event-box origin into bar-local coordinates;
- reads the module allocation and the selected GDK monitor geometry;
- combines the module-local and bar-global coordinates;
- adds the context to the child command environment after `fork()`;
- applies to both click and scroll event commands;
- falls back to ordinary Waybar command execution if a module is not attached to a known bar.

The parent Waybar process environment is not modified. Geometry is provided to the launched child only.

The patch exports these variables (all geometry values are integer logical/application pixels):

| Variable | Meaning |
|---|---|
| `WAYBAR_OUTPUT_NAME` | Waybar output connector name |
| `WAYBAR_OUTPUT_X`, `WAYBAR_OUTPUT_Y` | Output origin in compositor-global coordinates |
| `WAYBAR_OUTPUT_WIDTH`, `WAYBAR_OUTPUT_HEIGHT` | Output logical size |
| `WAYBAR_MODULE_NAME` | Waybar module's internal name |
| `WAYBAR_MODULE_X`, `WAYBAR_MODULE_Y` | Module origin in compositor-global coordinates |
| `WAYBAR_MODULE_WIDTH`, `WAYBAR_MODULE_HEIGHT` | Module allocation size |
| `WAYBAR_MODULE_LOCAL_X`, `WAYBAR_MODULE_LOCAL_Y` | Module origin relative to the Waybar window |
| `WAYBAR_BAR_X`, `WAYBAR_BAR_Y` | Waybar window origin in compositor-global coordinates |
| `WAYBAR_BAR_WIDTH`, `WAYBAR_BAR_HEIGHT` | Waybar window allocation size |
| `WAYBAR_BAR_POSITION` | `top`, `bottom`, `left` or `right` |

The helper deliberately does not infer geometry from the output name alone. It uses the actual GTK module allocation plus Waybar's own global offset calculation.

### 2. Pure placement helper

`scripts/waybar/popup_geometry.py` parses the environment contract into validated output/module rectangles and calculates a popup placement.

The result is output-local `(x, y)` coordinates for GTK Layer Shell with `TOP` + `LEFT` anchors. The algorithm:

1. centers the popup horizontally on its source module;
2. clamps the width and horizontal position to the output bounds;
3. places the popup above the module when enough room exists;
4. otherwise places it below;
5. if neither side fits, chooses the side with more room and constrains the popup height;
6. computes a caret position aimed at the source module and clamps it inside the popup.

The helper does not talk to GTK or the compositor and can therefore be tested without a graphical session.

### 3. GTK4 Layer Shell probe

`scripts/waybar/popup_geometry_probe.py` is a temporary visual probe, not the production popup manager. It:

- loads `libgtk4-layer-shell` before importing the GI namespace;
- checks Wayland and Layer Shell support;
- enumerates monitors through GTK4's `Gdk.Display.get_monitors()` `GListModel` API and finds exactly one `Gdk.Monitor` whose connector matches `WAYBAR_OUTPUT_NAME`;
- refuses ambiguous or missing monitor matches rather than silently choosing another output;
- creates an undecorated GTK4 Layer Shell window on the matching monitor;
- applies the computed output-local margins;
- displays the module/output rectangles and a caret marker placed on the edge facing the source module, with its direction adjusted for above/below placement;
- closes on Escape or its explicit Close button.

The command `workstation-popup-probe` is exposed through the active Home Manager Waybar module. The patched Waybar package is used by the existing Waybar runner. Existing user-facing module click actions have not been changed to launch the probe.

## Source-level patch applicability check

The first check found a malformed hunk context in the forkExec overload section: the patch omitted the blank line between execNoRead() and forkExec(). The repository patch was corrected.

The corrected diff was then checked against the complete contents of all four upstream files it modifies, fetched from the exact Waybar 0.16.0 tag:

- include/util/command.hpp;
- include/AModule.hpp;
- src/bar.cpp;
- src/AModule.cpp.

All 11 hunks matched exactly once. For every hunk, the old/new line counts matched the unified-diff header, and the old-to-new replacement could be applied sequentially to the fetched file content. This establishes source-context compatibility for every file touched by the patch.

This was a full-content check of the four affected files, not a local clone of the entire Waybar Git repository. A literal git apply --check on a full checkout, C++ compilation and the Nix package build remain pending. Do not describe the patch as compiled or the build as successful.

The earlier 10 geometry tests, 6 static patch/probe tests and Python compilation were run in an isolated harness on the earlier Stage 1 snapshot. The new Bluetooth panel tests have not yet been executed.

## Pending validation

The current execution environment has no Nix executable and no Wayland/Sway session. Therefore the following have not been executed:

- applying the patch to the full pinned Waybar 0.16.0 source tree;
- Nix evaluation/build of the overridden Waybar and GTK4 probe;
- running the probe under Sway;
- confirming GDK connector names match Waybar output names on the physical machine;
- checking real click coordinates with single- and multi-monitor layouts;
- checking fractional scaling, negative output origins, monitor hotplug and panel/output resizing;
- confirming actual popup stacking and caret alignment visually.

`nixosConfigurations.audit` remains evaluation-only with placeholder hardware. It must not be booted or activated to perform these checks. Runtime acceptance belongs on the future physical `workstation` host.

## Runtime acceptance procedure

After the physical workstation host exists and the Nix build succeeds:

1. Temporarily add a test-only Waybar module with `on-click = "workstation-popup-probe"`; do not keep it in the final panel layout.
2. Click it on the main output and record the displayed module/output rectangles.
3. Repeat near the left and right edges and verify the popup stays inside the selected output and the caret remains aligned.
4. Repeat on a secondary output whose global X coordinate is negative.
5. Repeat with a top-positioned test bar or a temporary top-bar configuration to verify below-anchor placement.
6. Repeat at each supported display scale and after output hotplug/resizing.
7. Remove the temporary test module after acceptance.

## Stage exit gate

Stage 1 is source-complete but not runtime-accepted. Do not begin depending on exact popup positioning in production views until the Nix build and Sway acceptance procedure above passes. If the GTK connector/output mapping or coordinate units differ on the physical system, fix the adapter here before proceeding to the daemon and IPC stages.
