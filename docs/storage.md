# Documents and storage migration

This document records the active package/service configuration and the remaining machine-specific setup. It does not contain device IDs, credentials, real user data or assumed filesystem paths.

## Documents

The active \`home/documents.nix\` module provides:

- **Obsidian** with a one-time global preference seed. The actual vault path and vault-local themes/plugins are deliberately not set until the filesystem layout is fixed. Keep the existing vault untouched; test migration and synchronization against a copy.
- **Okular** with a first-run reading-preference seed. After first launch, Okular owns its writable settings.
- **LibreOffice** for editing and converting DOCX/XLSX/PPTX files.
- **Qalculate** as both GUI and CLI.
- **document-viewer**, which opens PDFs in Okular and converts Office documents to cached PDFs before opening them. The cache is content-addressed, capped at 256 MiB, pruned after 30 days, protected by a lock during conversion and falls back to LibreOffice view mode when conversion fails or the cache cannot accept the result.

No further package declarations are needed for these applications. The remaining work is runtime acceptance on the target system:

1. Open a PDF and confirm Okular's inverted page colors, Fit Page default, tabs and per-document reading position.
2. Open representative DOCX, XLSX and PPTX files from Yazi and the desktop. Check conversion fidelity, repeated opens, cache reuse, 30-day pruning, the 256 MiB limit and LibreOffice fallback.
3. Open representative documents in LibreOffice and confirm fonts/layout on the Linux system.
4. Launch Qalculate through both the desktop entry and CLI.
5. Select the actual Obsidian vault path only after the directory plan is finalized. Check notes, relative links, attachments and plugins on a copy before using the original vault.

## Syncthing

The active \`home/storage.nix\` module enables the Home Manager user service and disables the Syncthing tray. The Web UI is explicitly bound to \`127.0.0.1:8384\`; it is not exposed on the LAN. No firewall ports are opened.

The module preserves devices and folders added through the local GUI (\`overrideDevices = false\`, \`overrideFolders = false\`). This is intentional: device IDs, pairing state and the eventual data paths are mutable machine-specific values and must not be put in Git.

New folders inherit these defaults:

- File-system watching enabled.
- 10-second watcher debounce.
- Full rescan every 3,600 seconds (one hour).

The reviewed folder plan is:

| Label | Stable folder ID | Folder type | Local path |
|---|---|---|---|
| Mine | \`mine\` | \`sendonly\` | Pending filesystem layout |
| Shared | \`shared\` | \`sendreceive\` | Pending filesystem layout |
| Obsidian | \`obsidian\` | \`sendreceive\` | Pending actual vault location |

Folder types are intentional: Mine is the source copy on this workstation; Shared and Obsidian are two-way folders. Syncthing's \`sendonly\` mode does not accept remote changes into the local source folder, while \`sendreceive\` accepts and propagates changes. Keep the folder IDs identical on every peer.

### Pairing and safe acceptance

1. After the target system is installed, open \`http://127.0.0.1:8384\` and pair the intended peer(s) manually. Do not commit device IDs or use an invented peer.
2. Establish the final local directory paths before adding the three real folders. The Obsidian path must point to the actual Linux vault, not a guessed location.
3. First create disposable test directories on both peers. Add test folders with the intended IDs and types, then test create/change/delete propagation in each direction. Test the send-only folder separately and confirm remote modifications do not overwrite the local source.
4. Test conflict copies, offline peer recovery, ignored paths, service restart and a Home Manager re-activation. Confirm locally added devices and folder definitions persist.
5. Only after the tests pass, add the real Mine, Shared and Obsidian folders. Never use the original data as the first sync test.

Syncthing configuration and identity live in the user's mutable state/config directories. Do not copy Windows Syncthing identity, device IDs, certificates or databases.

## VeraCrypt

VeraCrypt is installed as an application only. No container, password, mount history or Windows device path is migrated. No broad sudo rule, setuid wrapper or blanket privilege grant is added. Create or mount containers locally and verify authentication, unmount behavior and logout cleanup on the actual workstation before storing important data there.

## qBittorrent

qBittorrent is installed and registered as the handler for BitTorrent files and magnet links. Download directories, categories, RSS, watched folders, listening port and other application-owned preferences are selected locally after the final filesystem layout is known. The Windows \`BT_backup\` session/state database is not imported. No firewall port is opened automatically.

## Archives and Yazi

Yazi remains the only file manager and archive UI. Its active package wrapper already supplies the RAR-capable 7-Zip dependency and the \`ouch\` archive plugin. No extra p7zip package, Xarchiver package or archive MIME association is required. Create, inspect, preview, compress and extract archives inside Yazi; verify encrypted archives and Unicode paths during target runtime testing.

## Google Drive

Google Drive is a separate active integration at \`~/Cloud/GoogleDrive\` using rclone + FUSE. Its OAuth remote and tokens remain local setup; see [google-drive.md](google-drive.md). It is not a Syncthing folder and should not be nested inside one of the three planned Syncthing folders.
