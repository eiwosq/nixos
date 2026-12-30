# Waybar finalization audit — 2026-12-30

## Implemented in active source

- The workspace module is a single display-only indicator: `current-only = true` shows the globally focused workspace, while `all-outputs = true` keeps it available on the single primary-output panel when focus is on another output. Click and scroll switching are disabled.
- CPU and RAM use custom status commands instead of stock Waybar modules. CPU utilization is sampled from aggregate /proc/stat counters; RAM uses MemTotal and MemAvailable from /proc/meminfo.
- CPU/GPU indicators are neutral below 70%, yellow from 70% through 89%, and red from 90%. RAM uses the same critical threshold but begins warning at 75%. Percentage labels are padded to a constant five-character suffix, with usage details in the tooltip.
- GPU status retains the AMD sysfs and NVIDIA nvidia-smi paths and now applies the same utilization thresholds.
- Docker always displays only 󰡨: dim when the daemon is unavailable, neutral when the daemon is available without running containers, and green when one or more containers are running. The count is available only in the tooltip; clicking still opens Lazydocker.
- Network identity/connectivity remains owned by Waybar's native network module. The stock compact throughput placeholders were removed and replaced by a custom rate module that samples the default-route interface counters. The bar shows download/upload rates in decimal MB/s without unit suffixes; the tooltip includes the interface and units. IPv4 and IPv6 default routes are supported.
- CPU, RAM, GPU, Docker and network-rate modules have no click action. Network identity retains the connection-editor action.

## Regression coverage

tests/test_waybar_nix.py also asserts that the workspace module remains a single, non-interactive current-workspace indicator. tests/test_waybar_resources.py covers resource thresholds and fixed-width labels, RAM parsing, CPU counter deltas, Docker state payloads, default-route selection and network-rate calculation/formatting.

## Validation state

- The active Home Manager module and all four pinned Waybar patches were built locally as part of the machine-specific Workstation closure. Waybar 0.16.0 compiled successfully, and its three Meson test targets passed.
- The complete repository Python suite ran 399 tests and failed with 23 failures and 2 errors. The suite is not green.
- The build used a dirty local checkout and is not a CI result. Current HEAD has no inspected workflow run.
- Runtime checks remain necessary for actual CPU/GPU/memory sampling, network interface changes, Nerd Font glyphs, panel fit and visual color states on the target Wayland session.
