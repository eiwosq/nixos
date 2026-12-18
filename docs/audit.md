# Technical audit — initial static review

No Nix evaluation or VM test has been performed. The audit target is evaluation-only.

- Real VM hardware and boot modules intentionally absent; separate audit target added.
- Node.js 24 selected as LTS rather than 26 (provisional package fallback).
- IDEA package spelling fallback added; exact pinned package availability must be checked.
- Verify Nixpkgs/Home Manager release refs and generate lock file.
- Evaluate all package names and Home Manager options, including Fresh, Vicinae, Syncthing, KDE Connect, Ly, X11 utilities, and VS Code extensions.
- Check Python syntax, i3 configuration, WezTerm Lua, Yazi schema and MIME associations.
- Verify audio menu device selection and slider behavior, DDC mapping, XRandR dimming, recording segment recovery and timestamp continuity.
- Remaining requirements: selective tray, dynamic separators, combined hardware/software brightness, KDE Connect incoming clipboard/file events, camera blocking, input level meter, popup placement, Codex adjacent launcher.
- Do not expose camera or clipboard data or install broad privileged helpers.
- Run actual build and test in Hyper-V before activation. Physical device functions require separate real-hardware tests.

## Second static pass
Audio menu now uses a scale, falls back to pavucontrol if the current default cannot be identified, and validates numeric input before switching devices. XRandR parsing accepts negative display offsets. Network speed display caps at 9999.9 MB/s to preserve width. Stopped music hides its widget; rmpc remains independently launchable. Delta integration added using Home Manager options, pending evaluation. WezTerm, Yazi and MPD configurations inspected but not runtime validated.
