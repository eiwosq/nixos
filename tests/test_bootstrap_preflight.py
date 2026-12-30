"""Unit tests for the read-only Workstation preflight checks."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from scripts.workstation.preflight import (
    WorkstationPreflight,
    DeviceInfo,
    MountInfo,
    PreflightError,
    build_parser,
    device_reference_matches,
    parse_block_devices,
    parse_hardware_mounts,
    parse_luks_device,
    validate_partition_layout,
    validate_repository_origin,
)


DISK = "/dev/nvme0n1"
ROOT = "/dev/dm-0"
ROOT_PART = "/dev/nvme0n1p5"
BOOT = "/dev/nvme0n1p6"
EFI = "/dev/nvme0n1p1"


def device(path, device_type, parent=None, parttype="", fstype="", uuid="", partuuid="", removable="0", transport=""):
    return DeviceInfo(
        path=path,
        device_type=device_type,
        parent_path=parent,
        parttype=parttype,
        fstype=fstype,
        uuid=uuid,
        partuuid=partuuid,
        removable=removable,
        transport=transport,
        model="Test SSD",
        size="953.9G",
    )


def fixture_devices():
    return {
        DISK: device(DISK, "disk"),
        ROOT_PART: device(ROOT_PART, "part", DISK, "0fc63daf-8483-4772-8e79-3d69d8477de4", "crypto_LUKS", "luks-uuid", "root-part"),
        ROOT: device(ROOT, "crypt", ROOT_PART, "", "ext4", "root-uuid"),
        BOOT: device(BOOT, "part", DISK, "c12a7328-f81f-11d2-ba4b-00a0c93ec93b", "vfat", "boot-uuid", "boot-part"),
        EFI: device(EFI, "part", DISK, "c12a7328-f81f-11d2-ba4b-00a0c93ec93b", "vfat", "efi-uuid"),
    }


def fixture_mounts(devices):
    return {
        "/": MountInfo("/mnt", "/dev/mapper/cryptroot", "ext4", devices[ROOT]),
        "/boot": MountInfo("/mnt/boot", BOOT, "vfat", devices[BOOT]),
        "/efi": MountInfo("/mnt/efi", EFI, "vfat", devices[EFI]),
    }


class ParseTests(unittest.TestCase):
    def test_parses_realistic_lsblk_json_with_parent_disks(self):
        payload = {
            "blockdevices": [{
                "name": DISK, "type": "disk", "rm": False, "tran": "nvme",
                "model": "Example SSD", "size": "953.9G",
                "children": [
                    {"name": EFI, "type": "part", "pkname": "nvme0n1",
                     "parttype": "c12a7328-f81f-11d2-ba4b-00a0c93ec93b",
                     "fstype": "vfat", "uuid": "efi", "partuuid": "efi-part"},
                    {"name": ROOT_PART, "type": "part", "pkname": "nvme0n1",
                     "parttype": "0fc63daf-8483-4772-8e79-3d69d8477de4",
                     "fstype": "crypto_LUKS", "uuid": "luks", "partuuid": "root-part",
                     "children": [
                         {"name": ROOT, "type": "crypt", "pkname": "nvme0n1p5",
                          "fstype": "ext4", "uuid": "root"},
                     ]},
                ],
            }],
        }
        by_path, by_uuid = parse_block_devices(json.dumps(payload))
        self.assertEqual(by_path[ROOT_PART].parent_path, DISK)
        self.assertEqual(by_path[ROOT].parent_path, ROOT_PART)
        self.assertEqual(by_path[DISK].device_type, "disk")
        self.assertEqual(by_uuid["luks"].path, ROOT_PART)
        self.assertEqual(by_uuid["root"].path, ROOT)

    def test_rejects_invalid_lsblk_json(self):
        with self.assertRaisesRegex(PreflightError, "invalid JSON"):
            parse_block_devices("not json")

    def test_parses_installer_generated_hardware_mounts(self):
        source = '''
          fileSystems."/" =
            { device = "/dev/disk/by-uuid/root-uuid"; fsType = "ext4"; };

          fileSystems."/boot" =
            { device = "/dev/disk/by-uuid/boot-uuid"; fsType = "vfat"; };

          fileSystems."/efi" =
            { device = "/dev/disk/by-uuid/efi-uuid"; fsType = "vfat"; };
        '''
        parsed = parse_hardware_mounts(source)
        self.assertEqual(parsed["/"], ("/dev/disk/by-uuid/root-uuid", "ext4"))
        self.assertEqual(parsed["/boot"][1], "vfat")
        self.assertEqual(parsed["/efi"][1], "vfat")

    def test_hardware_mount_parser_rejects_incomplete_definition(self):
        with self.assertRaisesRegex(PreflightError, "incomplete"):
            parse_hardware_mounts('fileSystems."/boot" = { device = "/dev/x"; };')

    def test_parses_cryptroot_luks_device_reference(self):
        source = '''
          boot.initrd.luks.devices."cryptroot" = {
            device = "/dev/disk/by-uuid/luks-uuid";
          };
        '''
        self.assertEqual(parse_luks_device(source), "/dev/disk/by-uuid/luks-uuid")

    def test_requires_cryptroot_luks_device_reference(self):
        with self.assertRaisesRegex(PreflightError, "cryptroot"):
            parse_luks_device('boot.initrd.luks.devices."other" = { device = "/dev/x"; };')

    def test_device_reference_matches_uuid_and_partuuid(self):
        actual = fixture_devices()[BOOT]
        self.assertTrue(device_reference_matches("/dev/disk/by-uuid/boot-uuid", actual))
        self.assertTrue(device_reference_matches("UUID=boot-uuid", actual))
        self.assertTrue(device_reference_matches("PARTUUID=boot-part", actual))
        self.assertFalse(device_reference_matches("/dev/disk/by-uuid/wrong", actual))

    def test_hardware_mount_parser_does_not_invent_missing_mounts(self):
        parsed = parse_hardware_mounts('fileSystems."/" = { device = "/dev/a"; fsType = "ext4"; };')
        self.assertEqual(set(parsed), {"/"})


class SafetyTests(unittest.TestCase):
    def test_accepts_expected_https_origin(self):
        validate_repository_origin("https://github.com/eiwosq/nixos.git")

    def test_accepts_expected_ssh_origin(self):
        validate_repository_origin("git@github.com:eiwosq/nixos.git")
        validate_repository_origin("ssh://git@github.com/eiwosq/nixos.git")

    def test_rejects_origin_with_embedded_credentials(self):
        with self.assertRaisesRegex(PreflightError, "embedded credentials"):
            validate_repository_origin("https://user:secret@github.com/eiwosq/nixos.git")

    def test_rejects_wrong_repository_origin(self):
        with self.assertRaisesRegex(PreflightError, "expected private repository"):
            validate_repository_origin("https://github.com/someone/else.git")

    def test_rejects_removable_or_usb_target_disk(self):
        devices = fixture_devices()
        devices[DISK] = device(DISK, "disk", removable="1")
        with self.assertRaisesRegex(PreflightError, "removable/USB"):
            validate_partition_layout(fixture_mounts(devices), devices)

    def test_rejects_partitions_spread_across_disks(self):
        devices = fixture_devices()
        other_disk = "/dev/nvme1n1"
        other_root_part = "/dev/nvme1n1p5"
        other_root = "/dev/dm-1"
        devices[other_disk] = device(other_disk, "disk")
        devices[other_root_part] = device(
            other_root_part, "part", other_disk,
            "0fc63daf-8483-4772-8e79-3d69d8477de4", "crypto_LUKS", "other-luks", "other-root-part",
        )
        devices[other_root] = device(other_root, "crypt", other_root_part, "", "ext4", "other-root")
        mounts = fixture_mounts(devices)
        mounts["/"] = MountInfo("/mnt", "/dev/mapper/cryptroot", "ext4", devices[other_root])
        with self.assertRaisesRegex(PreflightError, "same physical disk"):
            validate_partition_layout(mounts, devices)

    def test_rejects_wrong_nixos_esp_partition_type(self):
        devices = fixture_devices()
        devices[BOOT] = device(BOOT, "part", DISK, "bc13c2ff-59e6-4262-a352-b275fd6f7172", "vfat", "boot-uuid")
        mounts = fixture_mounts(devices)
        mounts["/boot"] = MountInfo("/mnt/boot", BOOT, "vfat", devices[BOOT])
        with self.assertRaisesRegex(PreflightError, "GPT type"):
            validate_partition_layout(mounts, devices)

    def test_rejects_duplicate_esp_filesystem_uuids(self):
        devices = fixture_devices()
        devices[BOOT] = device(BOOT, "part", DISK, "c12a7328-f81f-11d2-ba4b-00a0c93ec93b", "vfat", "efi-uuid")
        mounts = fixture_mounts(devices)
        mounts["/boot"] = MountInfo("/mnt/boot", BOOT, "vfat", devices[BOOT])
        with self.assertRaisesRegex(PreflightError, "distinct filesystem UUIDs"):
            validate_partition_layout(mounts, devices)

    def test_rejects_plain_ext4_root_without_luks(self):
        devices = fixture_devices()
        devices[ROOT] = device(ROOT, "part", DISK, "0fc63daf-8483-4772-8e79-3d69d8477de4", "ext4", "root-uuid")
        mounts = fixture_mounts(devices)
        mounts["/"] = MountInfo("/mnt", ROOT, "ext4", devices[ROOT])
        with self.assertRaisesRegex(PreflightError, "opened LUKS mapper"):
            validate_partition_layout(mounts, devices)

    def test_accepts_correct_partition_layout(self):
        devices = fixture_devices()
        detail = validate_partition_layout(fixture_mounts(devices), devices)
        self.assertIn("Test SSD", detail)
        self.assertIn("two distinct EFI System Partitions", detail)


class CliTests(unittest.TestCase):
    def test_nix_evaluation_is_read_only_and_enables_flakes(self):
        commands = []

        def runner(args, **kwargs):
            commands.append(args)
            return subprocess.CompletedProcess(
                args,
                0,
                "/nix/store/example-workstation.drv\n",
                "",
            )

        preflight = WorkstationPreflight(
            Path("/mnt"),
            Path("/mnt/etc/nixos"),
            Path("/mnt/etc/nixos/workstation"),
            command_runner=runner,
        )
        preflight._check_nix_evaluation()

        self.assertEqual(commands[0][0], "nix")
        self.assertIn("--extra-experimental-features", commands[0])
        self.assertIn("nix-command flakes", commands[0])
        self.assertIn("--no-write-lock-file", commands[0])
        self.assertIn("eval", commands[0])

    def test_nix_build_plan_is_dry_run_and_does_not_write_the_lock(self):
        commands = []

        def runner(args, **kwargs):
            commands.append(args)
            return subprocess.CompletedProcess(args, 0, "No build required.\n", "")

        preflight = WorkstationPreflight(
            Path("/mnt"),
            Path("/mnt/etc/nixos"),
            Path("/mnt/etc/nixos/workstation"),
            command_runner=runner,
        )
        self.assertEqual(preflight._check_nix_build_plan(), "No build required.")
        self.assertIn("--extra-experimental-features", commands[0])
        self.assertIn("--no-write-lock-file", commands[0])
        self.assertIn("--dry-run", commands[0])

    def test_defaults_point_to_the_mounted_install_target(self):
        args = build_parser().parse_args([])
        self.assertEqual(args.root, Path("/mnt"))
        self.assertIsNone(args.host_flake)
        self.assertIsNone(args.repo)

    def test_preflight_constructor_has_read_only_command_scope(self):
        self.assertTrue(callable(WorkstationPreflight))
        source = Path(__file__).resolve().parents[1] / "scripts/workstation/preflight.py"
        content = source.read_text(encoding="utf-8")
        for forbidden in ("mkfs.", "parted", "sgdisk", "fdisk", "nixos-install", "umount"):
            self.assertNotIn(forbidden, content)
