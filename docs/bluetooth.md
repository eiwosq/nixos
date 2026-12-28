# Bluetooth integration

## Ownership

- BlueZ remains the system Bluetooth stack and is enabled through hardware.bluetooth.enable.
- The NixOS services.blueman.enable module installs Blueman and registers its D-Bus/systemd integration.
- blueman-manager is the detailed GUI for discovery, pairing, forgetting devices and troubleshooting.
- The Waybar-facing command backend is workstation-bluetooth. It uses bluetoothctl from the pinned BlueZ package and exposes only the paired-device list and connection/power operations.

Blueman's package installs /etc/xdg/autostart/blueman.desktop, whose command launches blueman-applet. That applet is hidden by a same-name user autostart override in home/bluetooth.nix, because the approved workstation tray is owned by Waybar. This does not disable blueman-manager.

## Backend commands

- workstation-bluetooth status --waybar — JSON status for a future Waybar indicator.
- workstation-bluetooth list — JSON snapshot of the adapter and paired devices.
- workstation-bluetooth power on|off|toggle — switch the default adapter power.
- workstation-bluetooth connect <MAC> and disconnect <MAC> — operate on a device only if it is already paired.

The status uses one glyph: powered with no connections, powered with connections, or off/unavailable. The connected-device count and connected names are tooltip data only; they are never appended to the visible text. The backend does not start discovery, pair devices, forget devices or alter the system default audio device.

The script treats an unavailable adapter as a normal status condition, uses a fixed C locale for bluetoothctl parsing, validates MAC addresses, bounds subprocess timeouts and verifies state changes after power/connection commands.

## Deliberately not included yet

The Waybar quick panel is not wired in this change. The approved left-click surface must show only paired devices, a Bluetooth power switch, per-device connect/disconnect controls and explicit connecting/failure states. A separate manager action must launch blueman-manager. The popup system's Stage 1 geometry adapter has not passed full-source application, Nix build and Sway runtime acceptance, so production UI is not yet allowed to depend on its positioning contract.

## Validation boundary

Unit tests cover BlueZ text parsing, state-to-glyph mapping, tooltip content, MAC validation and the active Nix integration declarations. No Bluetooth controller is available in this repository environment; pairing, power control, connection transitions and physical-device behavior remain unverified.
