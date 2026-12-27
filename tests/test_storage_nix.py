"""Static regression checks for the selective storage module."""

from __future__ import annotations

from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
STORAGE = (ROOT / "home/storage.nix").read_text(encoding="utf-8")
WORKSTATION = (ROOT / "home/workstation.nix").read_text(encoding="utf-8")
YAZI = (ROOT / "home/yazi.nix").read_text(encoding="utf-8")
GOOGLE_DRIVE = (ROOT / "home/google-drive.nix").read_text(encoding="utf-8")


class StorageConfigurationTests(unittest.TestCase):
    def test_storage_module_is_imported_by_active_home_profile(self):
        imports = re.search(r"imports\s*=\s*\[(.*?)\];", WORKSTATION, re.S)
        self.assertIsNotNone(imports)
        self.assertIn("./storage.nix", imports.group(1))
        self.assertNotIn("./media.nix", imports.group(1))

    def test_only_selected_storage_gui_packages_are_installed(self):
        packages = re.search(r"home\.packages\s*=\s*with pkgs;\s*\[(.*?)\];", STORAGE, re.S)
        self.assertIsNotNone(packages)
        values = set(re.findall(r"\b[a-zA-Z0-9_-]+\b", packages.group(1)))
        self.assertEqual(values, {"veracrypt", "qbittorrent"})
        self.assertNotIn("xarchiver", STORAGE)
        self.assertNotIn("p7zip", STORAGE)

    def test_syncthing_gui_is_loopback_only_and_tray_is_disabled(self):
        self.assertIn('guiAddress = "127.0.0.1:8384";', STORAGE)
        self.assertRegex(STORAGE, r"tray\.enable\s*=\s*false")

    def test_manual_device_and_folder_state_survives_home_manager_updates(self):
        self.assertRegex(STORAGE, r"overrideDevices\s*=\s*false")
        self.assertRegex(STORAGE, r"overrideFolders\s*=\s*false")

    def test_new_syncthing_folders_inherit_watch_and_hourly_rescan(self):
        self.assertRegex(STORAGE, r"fsWatcherEnabled\s*=\s*true")
        self.assertRegex(STORAGE, r"fsWatcherDelayS\s*=\s*10")
        self.assertRegex(STORAGE, r"rescanIntervalS\s*=\s*3600")

    def test_no_device_ids_or_machine_specific_sync_paths_are_committed(self):
        self.assertNotRegex(STORAGE, r"[A-Z0-9]{7}-(?:[A-Z0-9]{7}-){6}[A-Z0-9]{7}")
        self.assertNotRegex(STORAGE, r'path\s*=\s*"/home/')

    def test_qbittorrent_handles_torrent_and_magnet_links(self):
        self.assertIn('"application/x-bittorrent"', STORAGE)
        self.assertIn('"x-scheme-handler/magnet"', STORAGE)
        self.assertIn("org.qbittorrent.qBittorrent.desktop", STORAGE)

    def test_google_drive_module_is_imported_by_active_home_profile(self):
        self.assertIn("./google-drive.nix", WORKSTATION)

    def test_google_drive_mount_uses_one_quoted_target_path(self):
        self.assertIn('mountPath = "$HOME/Data/Local/Google Drive";', GOOGLE_DRIVE)
        self.assertIn('mount_path="${mountPath}"', GOOGLE_DRIVE)
        self.assertIn('gdrive: "${mountPath}"', GOOGLE_DRIVE)
        self.assertNotIn("Cloud/GoogleDrive", GOOGLE_DRIVE)

    def test_yazi_remains_the_archive_integration_owner(self):
        self.assertIn("_7zz-rar", YAZI)
        self.assertIn("ouch", YAZI)
        self.assertNotIn("xarchiver", YAZI.lower())


if __name__ == "__main__":
    unittest.main()
