#!/usr/bin/env python3
"""Read-only installation checks for the machine-local NixOS Workstation."""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any
from urllib.parse import urlsplit


ESP_GUID = "c12a7328-f81f-11d2-ba4b-00a0c93ec93b"
LINUX_FILESYSTEM_GUID = "0fc63daf-8483-4772-8e79-3d69d8477de4"
REQUIRED_MOUNTS = {
    "/": "ext4",
    "/boot": "vfat",
    "/efi": "vfat",
}
HARDWARE_MOUNTS = ("/", "/boot", "/efi")
WINDOWS_BOOTLOADER = Path("EFI/Microsoft/Boot/bootmgfw.efi")
HARDWARE_MOUNT_RE = re.compile(
    r'fileSystems\."(?P<mount>/[^"]*)"\s*=\s*\{(?P<body>.*?)\};',
    re.DOTALL,
)
DEVICE_RE = re.compile(r'\bdevice\s*=\s*"([^"]+)"\s*;')
FSTYPE_RE = re.compile(r'\bfsType\s*=\s*"([^"]+)"\s*;')
LUKS_DEVICE_RE = re.compile(
    r'boot\.initrd\.luks\.devices\.(?:"cryptroot"|cryptroot)\s*=\s*\{(?P<body>.*?)\};',
    re.DOTALL,
)


class PreflightError(RuntimeError):
    """A required installation precondition is not satisfied."""


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: str
    detail: str


@dataclass(frozen=True)
class DeviceInfo:
    path: str
    device_type: str
    parent_path: str | None
    parttype: str
    fstype: str
    uuid: str
    partuuid: str
    removable: str
    transport: str
    model: str
    size: str


@dataclass(frozen=True)
class MountInfo:
    target: str
    source: str
    fstype: str
    device: DeviceInfo


def _normalise_guid(value: str) -> str:
    return value.strip().strip("{}").lower()


def parse_block_devices(payload: str) -> tuple[dict[str, DeviceInfo], dict[str, DeviceInfo]]:
    """Parse lsblk JSON into path and UUID indexes."""
    try:
        data = json.loads(payload)
    except json.JSONDecodeError as error:
        raise PreflightError(f"lsblk returned invalid JSON: {error}") from error

    devices_by_path: dict[str, DeviceInfo] = {}
    devices_by_uuid: dict[str, DeviceInfo] = {}

    def visit(item: dict[str, Any]) -> None:
        raw_path = item.get("path") or item.get("name")
        if not isinstance(raw_path, str) or not raw_path:
            raise PreflightError("lsblk returned a device without a path.")
        path = raw_path if raw_path.startswith("/") else f"/dev/{raw_path}"
        raw_parent = item.get("pkname")
        parent_path = None
        if isinstance(raw_parent, str) and raw_parent:
            parent_path = raw_parent if raw_parent.startswith("/") else f"/dev/{raw_parent}"

        info = DeviceInfo(
            path=os.path.realpath(path),
            device_type=str(item.get("type") or ""),
            parent_path=os.path.realpath(parent_path) if parent_path else None,
            parttype=_normalise_guid(str(item.get("parttype") or "")),
            fstype=str(item.get("fstype") or "").lower(),
            uuid=str(item.get("uuid") or ""),
            partuuid=str(item.get("partuuid") or ""),
            removable=str(item.get("rm") if item.get("rm") is not None else ""),
            transport=str(item.get("tran") or "").lower(),
            model=str(item.get("model") or "").strip(),
            size=str(item.get("size") or ""),
        )
        devices_by_path[info.path] = info
        if info.uuid:
            devices_by_uuid[info.uuid.lower()] = info

        children = item.get("children") or []
        if isinstance(children, list):
            for child in children:
                if isinstance(child, dict):
                    visit(child)

    try:
        roots = data["blockdevices"]
    except (KeyError, TypeError) as error:
        raise PreflightError("lsblk JSON has no blockdevices array.") from error
    if not isinstance(roots, list):
        raise PreflightError("lsblk blockdevices is not an array.")
    for root in roots:
        if isinstance(root, dict):
            visit(root)

    if not devices_by_path:
        raise PreflightError("lsblk did not report any block devices.")
    return devices_by_path, devices_by_uuid


def parse_hardware_mounts(source: str) -> dict[str, tuple[str, str]]:
    """Extract mountpoint -> (device reference, filesystem type) from Nix."""
    result: dict[str, tuple[str, str]] = {}
    for match in HARDWARE_MOUNT_RE.finditer(source):
        mount = match.group("mount")
        body = match.group("body")
        device_match = DEVICE_RE.search(body)
        fstype_match = FSTYPE_RE.search(body)
        if not device_match or not fstype_match:
            raise PreflightError(
                f"hardware-configuration.nix has an incomplete fileSystems.{mount} definition."
            )
        result[mount] = (device_match.group(1), fstype_match.group(1).lower())
    return result


def parse_luks_device(source: str) -> str:
    """Extract the physical LUKS2 partition reference for cryptroot."""
    match = LUKS_DEVICE_RE.search(source)
    if not match:
        raise PreflightError('hardware-configuration.nix has no boot.initrd.luks.devices."cryptroot" entry.')
    device_match = DEVICE_RE.search(match.group("body"))
    if not device_match:
        raise PreflightError('The cryptroot LUKS entry has no device reference.')
    return device_match.group(1)


def device_reference_matches(reference: str, device: DeviceInfo) -> bool:
    """Compare a generated Nix device reference with lsblk's actual partition."""
    if reference.startswith("/dev/disk/by-uuid/"):
        expected = reference.rsplit("/", 1)[-1].lower()
        return bool(device.uuid) and expected == device.uuid.lower()
    if reference.startswith("/dev/disk/by-partuuid/"):
        expected = reference.rsplit("/", 1)[-1].lower()
        return bool(device.partuuid) and expected == device.partuuid.lower()
    if reference.startswith("UUID="):
        return bool(device.uuid) and reference[5:].lower() == device.uuid.lower()
    if reference.startswith("PARTUUID="):
        return bool(device.partuuid) and reference[9:].lower() == device.partuuid.lower()
    if reference.startswith("/dev/"):
        return os.path.realpath(reference) == device.path
    return False


def validate_repository_origin(url: str) -> None:
    """Allow only the expected private GitHub repository without embedded credentials."""
    value = url.strip()
    if not value:
        raise PreflightError("Git repository has no origin remote.")

    scp_style = re.fullmatch(r"git@github\.com:eiwosq/nixos(?:\.git)?", value)
    if scp_style:
        return

    parsed = urlsplit(value)
    if parsed.scheme not in {"https", "ssh"} or parsed.hostname != "github.com":
        raise PreflightError("Git origin must point to github.com/eiwosq/nixos.")
    if parsed.password or (parsed.scheme == "https" and parsed.username):
        raise PreflightError("Git origin contains embedded credentials; remove them before continuing.")
    if parsed.scheme == "ssh" and parsed.username not in {None, "git"}:
        raise PreflightError("SSH origin must use the GitHub git account.")
    path = parsed.path.rstrip("/")
    if path.endswith(".git"):
        path = path[:-4]
    if path != "/eiwosq/nixos":
        raise PreflightError("Git origin is not the expected private repository eiwosq/nixos.")
    if parsed.scheme == "ssh" and parsed.username not in {None, "git"}:
        raise PreflightError("SSH origin must use the GitHub git account.")


def _is_true(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes"}


def _parent_disk(device: DeviceInfo, devices: dict[str, DeviceInfo]) -> DeviceInfo:
    if device.device_type != "part":
        raise PreflightError(f"{device.path} is not a partition (lsblk type={device.device_type!r}).")
    if not device.parent_path:
        raise PreflightError(f"Cannot identify the parent disk of {device.path}.")
    parent = devices.get(device.parent_path)
    if parent is None or parent.device_type != "disk":
        raise PreflightError(f"Parent of {device.path} is not a physical disk.")
    return parent


def _luks_partition(root: DeviceInfo, devices: dict[str, DeviceInfo]) -> DeviceInfo:
    """Return the physical GPT partition backing the opened cryptroot mapper."""
    if root.device_type != "crypt":
        raise PreflightError("The / mount must use the opened LUKS mapper device, not a plain partition.")
    if not root.parent_path:
        raise PreflightError("Cannot identify the physical LUKS partition backing the cryptroot mapper.")
    encrypted = devices.get(root.parent_path)
    if encrypted is None or encrypted.device_type != "part":
        raise PreflightError("The cryptroot mapper must be backed directly by a physical GPT partition.")
    if encrypted.fstype.lower() != "crypto_luks":
        raise PreflightError(
            f"The root backing partition {encrypted.path} has filesystem type "
            f"{encrypted.fstype or 'unknown'}, expected crypto_LUKS."
        )
    if encrypted.parttype != LINUX_FILESYSTEM_GUID:
        raise PreflightError(
            f"The encrypted root partition {encrypted.path} has GPT type "
            f"{encrypted.parttype or 'unknown'}; expected Linux filesystem."
        )
    return encrypted


def validate_partition_layout(
    mounts: dict[str, MountInfo],
    devices: dict[str, DeviceInfo],
) -> str:
    """Require a LUKS2/ext4 root and two distinct ESPs on one internal GPT disk."""
    if set(mounts) != set(REQUIRED_MOUNTS):
        raise PreflightError("The three required mounts /, /boot and /efi were not all verified.")

    root = mounts["/"].device
    encrypted_root = _luks_partition(root, devices)
    boot = mounts["/boot"].device
    efi = mounts["/efi"].device
    partitions = (encrypted_root, boot, efi)

    if len({device.path for device in partitions}) != 3:
        raise PreflightError("The LUKS root partition, NixOS ESP and Windows ESP must be three distinct partitions.")

    expected_types = {
        "/": LINUX_FILESYSTEM_GUID,
        "/boot": ESP_GUID,
        "/efi": ESP_GUID,
    }
    for mountpoint, device in zip(("/", "/boot", "/efi"), partitions):
        if device.parttype != expected_types[mountpoint]:
            raise PreflightError(
                f"{mountpoint} partition {device.path} has GPT type {device.parttype or 'unknown'}; "
                f"expected {expected_types[mountpoint]}."
            )

    disks = [_parent_disk(device, devices) for device in partitions]
    if len({disk.path for disk in disks}) != 1:
        raise PreflightError("The LUKS root and both EFI System Partitions must be on the same physical disk.")

    disk = disks[0]
    if _is_true(disk.removable) or disk.transport == "usb":
        raise PreflightError(
            f"Target partitions are on a removable/USB disk ({disk.model or disk.path}); "
            "the SD-card reader must not be used as the installation target."
        )

    if root.fstype.lower() != "ext4" or mounts["/"].fstype != "ext4":
        raise PreflightError("The filesystem mounted at / inside the LUKS2 container must be ext4.")
    if mounts["/"].source.split("[", 1)[0] != "/dev/mapper/cryptroot":
        raise PreflightError("The root filesystem must be mounted from /dev/mapper/cryptroot.")
    if boot.fstype not in {"vfat", "fat", "fat32"} or mounts["/boot"].fstype not in {"vfat", "fat", "fat32"}:
        raise PreflightError("The new NixOS EFI System Partition at /boot must be FAT32.")
    if efi.fstype not in {"vfat", "fat", "fat32"} or mounts["/efi"].fstype not in {"vfat", "fat", "fat32"}:
        raise PreflightError("The existing Windows EFI System Partition at /efi must be FAT32.")

    if boot.uuid and efi.uuid and boot.uuid.lower() == efi.uuid.lower():
        raise PreflightError("The NixOS ESP and Windows ESP must have distinct filesystem UUIDs.")

    description = f"{disk.model or disk.path}, {disk.size or 'size unknown'}"
    return (
        f"LUKS2 root with ext4 mapper plus two distinct EFI System Partitions (/boot and /efi) "
        f"are on the same non-removable disk: {description}."
    )

class WorkstationPreflight:
    """Collect read-only pre-install checks for the mounted target root."""

    def __init__(
        self,
        root: Path,
        host_flake: Path,
        repo: Path,
        timeout: int = 300,
        command_runner=subprocess.run,
        uefi_path: Path = Path("/sys/firmware/efi"),
    ) -> None:
        self.root = root
        self.host_flake = host_flake
        self.repo = repo
        self.timeout = timeout
        self.command_runner = command_runner
        self.uefi_path = uefi_path
        self.results: list[CheckResult] = []
        self.devices: dict[str, DeviceInfo] = {}
        self.devices_by_uuid: dict[str, DeviceInfo] = {}
        self.mounts: dict[str, MountInfo] = {}

    def _command(self, args: list[str], timeout: int | None = None) -> subprocess.CompletedProcess:
        try:
            result = self.command_runner(
                args,
                check=False,
                capture_output=True,
                text=True,
                timeout=timeout if timeout is not None else self.timeout,
            )
        except FileNotFoundError as error:
            raise PreflightError(f"Required command not found: {args[0]}") from error
        except subprocess.TimeoutExpired as error:
            raise PreflightError(f"Command timed out: {' '.join(args)}") from error
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "").strip()
            raise PreflightError(
                f"Command failed ({result.returncode}): {' '.join(args)}"
                + (f"\n{detail}" if detail else "")
            )
        return result

    def _record(self, name: str, callback) -> bool:
        try:
            detail = callback()
        except (PreflightError, OSError, ValueError, KeyError) as error:
            self.results.append(CheckResult(name, "FAIL", str(error)))
            return False
        self.results.append(CheckResult(name, "PASS", str(detail)))
        return True

    def _skip(self, name: str, detail: str) -> None:
        self.results.append(CheckResult(name, "SKIP", detail))

    def _check_uefi(self) -> str:
        if not self.uefi_path.is_dir():
            raise PreflightError("Live ISO was not started in UEFI mode. Reboot and choose the UEFI SD-card entry.")
        return "UEFI firmware interface is available."

    def _load_devices(self) -> str:
        result = self._command([
            "lsblk", "--json", "--paths",
            "--output", "NAME,TYPE,PKNAME,PARTTYPE,FSTYPE,UUID,PARTUUID,RM,TRAN,MODEL,SIZE",
        ])
        self.devices, self.devices_by_uuid = parse_block_devices(result.stdout)
        return f"Indexed {len(self.devices)} block devices."

    def _device_for_source(self, source: str) -> DeviceInfo:
        value = source.split("[", 1)[0]
        if value.startswith("UUID="):
            device = self.devices_by_uuid.get(value[5:].lower())
            if device:
                return device
        if value.startswith("/dev/"):
            resolved = os.path.realpath(value)
            device = self.devices.get(resolved)
            if device:
                return device
            # Some findmnt versions return a by-UUID symlink or a path decorated
            # with a filesystem subvolume. Resolve it once more without decoration.
            if Path(value).exists():
                resolved = os.path.realpath(value)
                device = self.devices.get(resolved)
                if device:
                    return device
        raise PreflightError(f"findmnt source {source!r} does not resolve to a listed block partition.")

    def _check_mount(self, mountpoint: str) -> str:
        expected_fstype = REQUIRED_MOUNTS[mountpoint]
        target = self.root if mountpoint == "/" else self.root / mountpoint.lstrip("/")
        if not target.is_dir():
            raise PreflightError(f"Mount directory does not exist: {target}")

        result = self._command([
            "findmnt", "--json", "--target", str(target),
            "--output", "TARGET,SOURCE,FSTYPE",
        ])
        try:
            entries = json.loads(result.stdout)["filesystems"]
            entry = entries[0]
            actual_target = str(Path(entry["target"]).resolve())
            actual_source = str(entry["source"])
            actual_fstype = str(entry["fstype"]).lower()
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as error:
            raise PreflightError(f"findmnt returned invalid data for {target}: {error}") from error

        expected_target = str(target.resolve())
        if actual_target != expected_target:
            raise PreflightError(
                f"{target} is not a separate mountpoint (findmnt resolved it to {actual_target})."
            )
        accepted = {"vfat", "fat", "fat32"} if expected_fstype == "vfat" else {expected_fstype}
        if actual_fstype not in accepted:
            raise PreflightError(
                f"{target} uses {actual_fstype}, expected {expected_fstype}."
            )
        device = self._device_for_source(actual_source)
        self.mounts[mountpoint] = MountInfo(actual_target, actual_source, actual_fstype, device)
        return f"{actual_target} -> {device.path} ({actual_fstype}, UUID={device.uuid or 'missing'})."

    def _check_partition_layout(self) -> str:
        return validate_partition_layout(self.mounts, self.devices)

    def _check_windows_loader(self) -> str:
        loader = self.root / "efi" / WINDOWS_BOOTLOADER
        if not loader.is_file():
            raise PreflightError(
                f"Windows Boot Manager was not found at {loader}. "
                "Stop and identify the correct existing Windows EFI partition."
            )
        return f"Found {loader}."

    def _hardware_configuration(self) -> Path:
        path = self.host_flake / "hardware-configuration.nix"
        if not path.is_file():
            raise PreflightError(f"Missing installer-generated file: {path}")
        return path

    def _check_hardware_configuration(self) -> str:
        path = self._hardware_configuration()
        source = path.read_text(encoding="utf-8")
        parsed = parse_hardware_mounts(source)
        for mountpoint in HARDWARE_MOUNTS:
            if mountpoint not in parsed:
                raise PreflightError(
                    f"hardware-configuration.nix has no fileSystems.{mountpoint} entry."
                )
            reference, fstype = parsed[mountpoint]
            actual = self.mounts[mountpoint]
            if fstype != actual.fstype:
                raise PreflightError(
                    f"hardware-configuration.nix declares {mountpoint} as {fstype}, "
                    f"but it is mounted as {actual.fstype}."
                )
            if mountpoint == "/" and reference != "/dev/mapper/cryptroot":
                raise PreflightError(
                    'fileSystems."/" must use /dev/mapper/cryptroot for the systemd-based initrd.'
                )
            if not device_reference_matches(reference, actual.device):
                raise PreflightError(
                    f"hardware-configuration.nix points {mountpoint} to {reference}, "
                    f"but the mounted device is {actual.device.path} "
                    f"(UUID={actual.device.uuid or 'missing'})."
                )

        luks_reference = parse_luks_device(source)
        encrypted_root = _luks_partition(self.mounts["/"].device, self.devices)
        if not device_reference_matches(luks_reference, encrypted_root):
            raise PreflightError(
                f"cryptroot LUKS configuration points to {luks_reference}, but the opened mapper "
                f"is backed by {encrypted_root.path} (UUID={encrypted_root.uuid or 'missing'})."
            )
        return "The generated /, /boot and /efi mounts and cryptroot LUKS UUID match the actual devices."

    def _check_repository(self) -> str:
        if not self.repo.is_dir() or not (self.repo / ".git").exists():
            raise PreflightError(f"Expected a Git checkout at {self.repo}.")
        if not (self.repo / "flake.nix").is_file():
            raise PreflightError(f"Repository Flake is missing: {self.repo / 'flake.nix'}")

        top = self._command(["git", "-C", str(self.repo), "rev-parse", "--show-toplevel"])
        if Path(top.stdout.strip()).resolve() != self.repo.resolve():
            raise PreflightError("Git reports a different repository root than the expected checkout.")

        remote = self._command(["git", "-C", str(self.repo), "remote", "get-url", "origin"])
        validate_repository_origin(remote.stdout)
        return f"Private repository checkout verified: {self.repo}."

    def _check_project_symlink(self) -> str:
        link = self.root / "home/ilumjin/Data/Projects/nixos"
        if not link.is_symlink():
            raise PreflightError(f"Expected a symlink at {link}.")
        if link.resolve() != self.repo.resolve():
            raise PreflightError(
                f"{link} resolves to {link.resolve()}, not the machine-local checkout {self.repo.resolve()}."
            )
        return f"{link} resolves to the single checkout at {self.repo}."

    def _check_local_flake(self) -> str:
        flake = self.host_flake / "flake.nix"
        lock = self.host_flake / "flake.lock"
        if not flake.is_file():
            raise PreflightError(f"Machine-local Flake is missing: {flake}")
        if not lock.is_file():
            raise PreflightError(f"Machine-local flake.lock is missing: {lock}; run nix flake lock first.")

        source = flake.read_text(encoding="utf-8")
        if not re.search(r'workstation\.url\s*=\s*"path:\./workstation"\s*;', source):
            raise PreflightError("Machine-local Flake must use workstation.url = \"path:./workstation\".")
        if "nixosConfigurations.workstation" not in source:
            raise PreflightError("Machine-local Flake does not export nixosConfigurations.workstation.")

        try:
            lock_data = json.loads(lock.read_text(encoding="utf-8"))
            root_node = lock_data["nodes"][lock_data["root"]]
        except (json.JSONDecodeError, KeyError, TypeError) as error:
            raise PreflightError(f"Machine-local flake.lock is invalid: {error}") from error
        if "workstation" not in root_node.get("inputs", {}):
            raise PreflightError("Machine-local flake.lock does not contain its workstation input.")
        return "Machine-local wrapper and lock file are present and reference the local checkout."

    def _check_nix_evaluation(self) -> str:
        target = f"{self.host_flake}#nixosConfigurations.workstation.config.system.build.toplevel.drvPath"
        result = self._command(
            ["nix", "--extra-experimental-features", "nix-command flakes", "eval", "--no-write-lock-file", "--raw", "--show-trace", target],
            timeout=self.timeout,
        )
        drv_path = result.stdout.strip()
        if not drv_path.startswith("/nix/store/") or not drv_path.endswith(".drv"):
            raise PreflightError(f"Nix returned an unexpected derivation path: {drv_path!r}")
        return f"Machine-local Workstation evaluates to {drv_path}."

    def _check_nix_build_plan(self) -> str:
        target = f"{self.host_flake}#nixosConfigurations.workstation.config.system.build.toplevel"
        result = self._command(
            ["nix", "--extra-experimental-features", "nix-command flakes", "build", "--dry-run", "--no-write-lock-file", target],
            timeout=self.timeout,
        )
        detail = result.stdout.strip() or result.stderr.strip() or "Dry-run completed."
        return detail.splitlines()[-1]

    def run(self) -> list[CheckResult]:
        self.results.clear()
        self.mounts.clear()
        self.devices.clear()
        self.devices_by_uuid.clear()

        uefi_ok = self._record("UEFI firmware mode", self._check_uefi)
        inventory_ok = self._record("Block device inventory", self._load_devices)
        mount_results = []
        for mountpoint in HARDWARE_MOUNTS:
            mount_results.append(
                self._record(f"Mount {mountpoint}", lambda mountpoint=mountpoint: self._check_mount(mountpoint))
            )

        if inventory_ok and all(mount_results):
            layout_ok = self._record("Partition layout and target disk", self._check_partition_layout)
        else:
            layout_ok = False
            self._skip("Partition layout and target disk", "Mount or block-device checks failed.")

        if "/efi" in self.mounts:
            windows_ok = self._record("Windows Boot Manager", self._check_windows_loader)
        else:
            windows_ok = False
            self._skip("Windows Boot Manager", "The /efi mount could not be verified.")

        if all(mount_results):
            hardware_ok = self._record("Generated hardware configuration", self._check_hardware_configuration)
        else:
            hardware_ok = False
            self._skip("Generated hardware configuration", "The three target mounts could not be verified.")

        repo_ok = self._record("Private Git repository", self._check_repository)
        link_ok = self._record("User project symlink", self._check_project_symlink)
        flake_ok = self._record("Machine-local Flake and lock", self._check_local_flake)

        prerequisites_ok = all((
            uefi_ok, inventory_ok, all(mount_results), layout_ok, windows_ok,
            hardware_ok, repo_ok, link_ok, flake_ok,
        ))
        if prerequisites_ok:
            evaluation_ok = self._record("Nix evaluation", self._check_nix_evaluation)
            if evaluation_ok:
                self._record("Nix build dry-run", self._check_nix_build_plan)
            else:
                self._skip("Nix build dry-run", "Skipped because Nix evaluation failed.")
        else:
            self._skip("Nix evaluation", "Resolve all failed disk, mount, hardware or Flake checks first.")
            self._skip("Nix build dry-run", "Skipped because required preflight checks did not pass.")

        return self.results

    @property
    def ready(self) -> bool:
        return bool(self.results) and all(result.status == "PASS" for result in self.results)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="workstation-preflight",
        description="Read-only checks before installing the machine-local NixOS Workstation.",
    )
    parser.add_argument("--root", type=Path, default=Path("/mnt"), help="Mounted target root (default: /mnt).")
    parser.add_argument(
        "--host-flake",
        type=Path,
        help="Machine-local Flake directory (default: ROOT/etc/nixos).",
    )
    parser.add_argument(
        "--repo",
        type=Path,
        help="Private Git checkout (default: HOST-FLAKE/workstation).",
    )
    parser.add_argument("--timeout", type=int, default=300, help="Timeout in seconds for each Nix command.")
    parser.add_argument("--json", action="store_true", help="Print a JSON report instead of a text report.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.timeout <= 0:
        print("workstation-preflight: --timeout must be positive.", file=sys.stderr)
        return 2

    root = args.root.resolve()
    host_flake = (args.host_flake or root / "etc/nixos").resolve()
    repo = (args.repo or host_flake / "workstation").resolve()

    preflight = WorkstationPreflight(root, host_flake, repo, timeout=args.timeout)
    results = preflight.run()

    if args.json:
        print(json.dumps({
            "ready": preflight.ready,
            "root": str(root),
            "host_flake": str(host_flake),
            "repository": str(repo),
            "checks": [asdict(result) for result in results],
        }, indent=2))
    else:
        print("Workstation Preflight — read-only installation checks")
        print(f"Target root: {root}")
        print(f"Machine Flake: {host_flake}")
        print(f"Git checkout: {repo}")
        print()
        for result in results:
            print(f"[{result.status:4}] {result.name}: {result.detail}")
        print()
        if preflight.ready:
            print("READY: all checks passed. This tool has not installed or modified anything.")
        else:
            failures = sum(result.status == "FAIL" for result in results)
            skipped = sum(result.status == "SKIP" for result in results)
            print(f"NOT READY: {failures} failed check(s), {skipped} skipped check(s).")
            print("No partition, filesystem, bootloader or BitLocker changes were made.")

    return 0 if preflight.ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
