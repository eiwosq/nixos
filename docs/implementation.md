# Implementation status

## Desktop foundation

Implemented: Xorg/i3 session, Ly, US/RU layouts, keyd right-Alt remap, baseline i3 bindings and window rules, palette, dark GTK fallback, fonts and cursor, Dunst, Vicinae startup/shortcuts, PolicyKit agent, i3lock, screenshot-to-clipboard command and initial WezTerm configuration.

Pending:
- Polybar (no bar yet), full shared GTK/Qt and Vicinae/Ly themes, file manager and app assignments.
- Super+E, Super+Alt+C and additional ShareX-style capture bindings.
- Alt+U/P currently resize width; verify vertical and floating resizing before finalising.
- Physical X11 grave key (49) switches layout; Super+grave toggles fullscreen. Verify keyboard mapping and both languages; bare grave is reserved for layout switching.
- WezTerm uses software rendering initially for the VM; evaluate OpenGL and video performance later. Ctrl+Shift+N/W/V/F pass original Ctrl sequences to apps; review these overrides with Yazi/Fresh.
- Existing Zsh and Oh My Posh config files have not been supplied.
- Hardware/boot modules and flake.lock must be generated on the target. No Nix evaluation, build or GUI tests performed yet. Inspect the exact locked Nixpkgs/Home Manager revision before claiming compatibility.

References:
- https://wiki.nixos.org/wiki/I3
- https://docs.vicinae.com/quickstart/generic
- https://docs.vicinae.com/os-support
- https://wezterm.org/config/lua/keyassignment/ClearSelection.html
- https://wezterm.org/config/lua/config/front_end.html
