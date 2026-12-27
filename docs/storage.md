# Documents and storage migration

This document records the active package/service configuration and the remaining machine-specific setup. It excludes device IDs, credentials and real user data, and distinguishes approved target paths from changes not yet applied to active modules.

## Documents

The active `home/documents.nix` module provides:

- **Obsidian** with a one-time global `en-US` spell-check preference seed. Its Linux vault destination is confirmed as `~/Data/Notes`, which is also the Syncthing `notes` share. The supplied backup does not contain the vault contents or the full `.obsidian` folder, so do not create an empty vault, reuse the Windows vault ID or seed vault-local settings from incomplete data. After the real vault contents are safely placed at this path, register the existing folder with **Manage Vaults → Open folder as vault**. Review and test vault-local settings on a copy before synchronizing the original.
- **Okular** with a first-run reading-preference seed and an application-local `Shift+I` shortcut for toggling inverted colors. After first launch, Okular owns its writable settings.
- **LibreOffice** for editing and converting DOCX/XLSX/PPTX files.
- **Qalculate** as both GUI and CLI.
- **document-viewer**, which opens PDFs in Okular and converts Office documents to cached PDFs before opening them. The content-addressed cache is capped at 256 MiB and pruned after 30 days. `fuser` protects files currently open in Okular; a five-minute launch marker bridges the interval before Okular opens a newly converted file. Expired markers are removed automatically, and cache inspection fails closed if `fuser` cannot determine whether a file is in use. A cache entry that cannot be retained safely causes a LibreOffice view-mode fallback.

No further package declarations are needed for these applications. The remaining work is runtime acceptance on the target system:

1. Open a PDF and confirm Okular's inverted page colors, Fit Page default, tabs and per-document reading position; press `Shift+I` to turn inversion off and on.
2. From Yazi, press Enter on a DOCX/XLSX/PPTX to open the cached PDF in Okular; use the interactive opener menu to choose either Document Viewer or LibreOffice. From the desktop, the registered default remains Document Viewer. Check conversion fidelity, repeated opens, cache reuse, 30-day pruning, the 256 MiB limit and LibreOffice fallback.
3. While a converted PDF is open in Okular, clear or fill the cache and confirm the active file is retained. Close it and confirm it becomes eligible for pruning. Stale launch markers must expire after five minutes. LibreOffice needs no separate profile/configuration migration.
4. Qalculate is installed with GUI and CLI packages but left at defaults. No settings migration, additional configuration or calculator-specific acceptance task is required.
5. After the real vault contents have been safely copied/recovered into `~/Data/Notes`, open that existing folder in Obsidian using **Manage Vaults → Open folder as vault** (not **Create new vault**). Check notes, relative links, attachments and plugins on a disposable copy before live synchronization. The backup contains only compiled plugin `main.js` files, not manifests or plugin data; reinstall any desired community plugins through Obsidian rather than copying those scripts.

## Syncthing

The active `home/storage.nix` module enables the Home Manager user service and disables the Syncthing tray. The Web UI is bound to `127.0.0.1:8384`; it is available only on the local machine. No firewall ports are opened.

The module keeps devices and folders GUI-managed (`overrideDevices = false`, `overrideFolders = false`). This is deliberate, not a temporary omission caused by an unknown filesystem layout:

- The Home Manager version pinned in `flake.lock` is `5d530c2d34fbaeb586fa426147423f66966a2048`.
- In that version, declared folder entries are sent through the Syncthing REST API as complete folder objects. A POST for an existing folder replaces that folder's configuration; it is not a field-by-field merge.
- `overrideFolders = false` only prevents deletion of folders that are absent from the Nix declaration. It does not preserve GUI-only fields inside a folder that Nix itself declares.
- Declaring a folder without its remote device association can therefore replace the GUI configuration with a folder whose `devices` list is empty. Managing the association declaratively would also require the real peer ID in `services.syncthing.settings.devices`.

For the current design, keep both the phone pairing and the complete folder definitions in the local GUI. Do not add partial `settings.folders` declarations to `home/storage.nix`. The existing Nix-managed defaults still apply to newly added folders:

- File-system watching enabled.
- 10-second watcher debounce.
- Full rescan every 3,600 seconds (one hour).

### Confirmed workstation folder layout

| Label | Stable folder ID | Local path | Sync direction |
|---|---|---|---|
| Data | `data` | `~/Data` | Workstation: `sendonly`; phone: `receiveonly` |
| Notes / Obsidian | `notes` | `~/Data/Notes` | `sendreceive` on both peers |

These are the only two planned Syncthing shares. `~/Data/Inbox/Shared` remains an ordinary subdirectory, not a separate share; quick file exchange with the phone uses KDE Connect. The Android phone is the only planned remote peer. Its Device ID is paired locally and is never committed.

The `notes` folder is nested inside the `data` folder. Syncthing's FAQ says nested shares are possible, but are not supported, recommended or specifically designed for. The chosen layout is retained with that caveat. The user will create and maintain `.stignore` manually; do not generate it in Nix or commit it. The parent `data` share must ignore the nested Notes directory and `Local/Google Drive`, so those contents are not included in both shares.

These direction types are approved. Configure them exactly as shown on the workstation and phone. Before adding the real data, test the behavior with disposable folders:

1. After the target system is installed, open `http://127.0.0.1:8384` and pair the Android phone manually.
2. Add disposable test folders on both peers using the IDs `data` and `notes`: workstation `data` = Send Only, phone `data` = Receive Only; `notes` = Send & Receive on both. Test create, edit and delete propagation in each direction.
3. Check ignored paths, conflicts, offline peer recovery, service restart and a Home Manager re-activation. Confirm GUI-created device and folder definitions persist.
4. Only after the tests pass, add the real `~/Data` and `~/Data/Notes` folders. Never use the original data as the first sync test.

Syncthing configuration and identity live in the user's mutable state/config directories. Do not copy Windows Syncthing identity, device IDs, certificates or databases.
## VeraCrypt

VeraCrypt is installed as an application only. No container, password, mount history, Windows device path or application-specific preferences are migrated. The application is left at its defaults; no additional configuration, privilege grant or runtime acceptance task is part of this migration.

## qBittorrent

qBittorrent is installed and registered as the handler for BitTorrent files and magnet links. No application profile, Windows `BT_backup` session/state database, download paths, categories, RSS feeds, watched folders, listening port or other preferences are migrated. Leave the application at its defaults; no further qBittorrent setup is part of this migration. No firewall port is opened automatically.

## Archives and Yazi

Yazi remains the only file manager and archive UI. Its active package wrapper already supplies the RAR-capable 7-Zip dependency and the `ouch` archive plugin. No extra p7zip package, Xarchiver package or archive MIME association is required. Create, inspect, preview, compress and extract archives inside Yazi; verify encrypted archives and Unicode paths during target runtime testing.

## Google Drive

Google Drive is configured through rclone + FUSE at `~/Data/Local/Google Drive`. It is not a separate Syncthing share. The service preflight creates the mountpoint and refuses to mount over a non-empty directory or symbolic link. Because the path is beneath `~/Data`, the parent `data` share must exclude `Local/Google Drive` through the user-maintained `.stignore`; do not add a third Syncthing share for it. OAuth remote, tokens and target-machine mount/read/write acceptance remain local setup; see [google-drive.md](google-drive.md).
