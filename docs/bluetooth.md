# Bluetooth integration

## Ownership

- BlueZ is the Bluetooth system stack and remains enabled through hardware.bluetooth.enable.
- The NixOS services.blueman.enable module installs Blueman and its D-Bus/systemd integration.
- blueman-manager is the separate detailed GUI for discovery, pairing, forgetting devices and troubleshooting.
- Waybar owns the compact indicator and quick panel. The active Home Manager module hides Blueman's XDG-autostart applet, so there is no second tray applet.
- workstation-bluetooth is the paired-device command backend. It uses bluetoothctl from the pinned BlueZ package. It does not start discovery, pair devices or forget devices.

## Waybar indicator

The indicator is placed immediately after the network transfer-rate module. Its visible content is exactly one glyph:

- Bluetooth on, with no connected devices: powered-on glyph.
- At least one connected device: connected glyph.
- Bluetooth off or no controller: the off glyph. The tooltip distinguishes a switched-off adapter from a missing controller.

The tooltip contains the connected-device count and names. A battery percentage is included only when BlueZ reports it. No name, count or guessed battery value is appended to the panel glyph.

## Quick panel

Left-click opens a GTK4 Layer Shell popup anchored to the clicked module using the geometry exported by the patched Waybar 0.16.0 package. The popup selects the exact GDK monitor matching WAYBAR_OUTPUT_NAME and refuses to choose another output if the connector cannot be matched uniquely.

The panel contains:

- A Bluetooth power switch.
- A scrollable list of previously paired devices only.
- A device-type glyph, name, current state and Connect/Disconnect action per device.
- Connecting and Disconnecting states while BlueZ operations run off the GTK main loop.
- A stable-height error state such as Device is not responding after a failed connection attempt.
- One separate Open Bluetooth Manager action.

It does not contain discovery, pairing, forgetting or Add device controls. Those workflows remain in blueman-manager. Long device lists scroll inside the list rather than expanding the whole popup. Rows reserve space for up to two status lines to avoid shifting when an operation starts or fails.

Escape and loss of window focus close the Bluetooth popup. It has no close X. It shares a per-session popup lock under XDG_RUNTIME_DIR with the existing tray-overflow popup. Opening Bluetooth hides tray overflow first; tray overflow refuses to open while Bluetooth owns the lock.

## Backend commands

- workstation-bluetooth status --waybar — JSON status for Waybar.
- workstation-bluetooth list — JSON snapshot of the adapter and paired devices.
- workstation-bluetooth power on|off|toggle — change adapter power.
- workstation-bluetooth connect <MAC> and disconnect <MAC> — operate only on a previously paired device.

The backend reads BlueZ Icon and Battery Percentage properties when present. Per-device information requests have bounded timeouts so one unresponsive paired device does not hold the UI main loop. Connection and power operations execute on background threads.

## Validation boundary

The Waybar patch's 11 hunks were checked against the complete contents of all four upstream files they modify at tag 0.16.0; each hunk context matched exactly once and its line counts matched the diff header. A full Git checkout git apply --check, C++ compilation and Nix build were not run.

The Bluetooth backend, popup and Nix integration tests have been added but have not been executed. GTK4 Layer Shell focus behavior, real controller responses, monitor anchoring, power toggles, pairing and connection transitions still require validation on the physical Sway workstation.
