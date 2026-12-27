#!/usr/bin/env python3
"""Recolor generated Simp1e Xcursor image pixels to the Atom One Dark palette."""

from __future__ import annotations

import colorsys
from pathlib import Path
import struct
import sys

MAGIC = 0x72756358
IMAGE_TYPE = 0xFFFD0002
FILE_HEADER_SIZE = 16
TOC_ENTRY_SIZE = 12
IMAGE_HEADER_SIZE = 36

OUTLINE = (0x28, 0x2C, 0x34)
FILL = (0xAB, 0xB2, 0xBF)
ACCENTS = (
    (0, (0xE0, 0x6C, 0x75)),
    (48, (0xE5, 0xC0, 0x7B)),
    (105, (0x98, 0xC3, 0x79)),
    (180, (0x56, 0xB6, 0xC2)),
    (210, (0x61, 0xAF, 0xEF)),
)


def hue_distance(first: float, second: float) -> float:
    distance = abs(first - second) % 360
    return min(distance, 360 - distance)


def map_rgb(red: int, green: int, blue: int) -> tuple[int, int, int]:
    hue, saturation, value = colorsys.rgb_to_hsv(red / 255, green / 255, blue / 255)
    hue *= 360
    if value <= 0.22:
        return OUTLINE
    if saturation < 0.18:
        return FILL
    nearest_hue, nearest_color = min(ACCENTS, key=lambda entry: hue_distance(hue, entry[0]))
    if hue_distance(hue, nearest_hue) <= 38:
        return nearest_color
    return FILL


def recolor_xcursor(data: bytes) -> tuple[bytes, int]:
    if len(data) < FILE_HEADER_SIZE:
        raise ValueError("File is too small to be an Xcursor file")
    magic, header_size, _version, toc_count = struct.unpack_from("<4I", data, 0)
    if magic != MAGIC or header_size < FILE_HEADER_SIZE:
        raise ValueError("Not a supported Xcursor file")
    if header_size + toc_count * TOC_ENTRY_SIZE > len(data):
        raise ValueError("Truncated Xcursor table of contents")
    output = bytearray(data)
    changed = 0

    for index in range(toc_count):
        toc_offset = header_size + index * TOC_ENTRY_SIZE
        chunk_type, _subtype, position = struct.unpack_from("<3I", data, toc_offset)
        if chunk_type != IMAGE_TYPE:
            continue
        if position + IMAGE_HEADER_SIZE > len(data):
            raise ValueError("Truncated Xcursor image header")
        values = struct.unpack_from("<9I", data, position)
        image_header_size, image_type, _subtype, image_version, width, height = values[:6]
        if image_type != IMAGE_TYPE or image_version != 1 or image_header_size < IMAGE_HEADER_SIZE:
            continue
        if width == 0 or height == 0:
            continue
        pixel_offset = position + image_header_size
        pixel_count = width * height
        if pixel_offset + pixel_count * 4 > len(data):
            raise ValueError("Truncated Xcursor image pixels")
        for pixel_index in range(pixel_count):
            offset = pixel_offset + pixel_index * 4
            pixel = struct.unpack_from("<I", output, offset)[0]
            alpha = pixel >> 24
            if alpha == 0:
                continue
            red = (pixel >> 16) & 0xFF
            green = (pixel >> 8) & 0xFF
            blue = pixel & 0xFF
            r, g, b = map_rgb(red, green, blue)
            replacement = (alpha << 24) | (r << 16) | (g << 8) | b
            if replacement != pixel:
                struct.pack_into("<I", output, offset, replacement)
                changed += 1

    if changed == 0:
        raise ValueError("No recolorable Xcursor image pixels were found")
    return bytes(output), changed


def recolor_directory(directory: Path) -> tuple[int, int]:
    if not directory.is_dir():
        raise ValueError(f"Cursor directory does not exist: {directory}")
    seen: set[Path] = set()
    files = pixels = 0
    for path in sorted(directory.rglob("*")):
        if not path.is_file():
            continue
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        data = resolved.read_bytes()
        if len(data) < 4 or struct.unpack_from("<I", data, 0)[0] != MAGIC:
            continue
        converted, count = recolor_xcursor(data)
        resolved.chmod(resolved.stat().st_mode | 0o200)
        resolved.write_bytes(converted)
        files += 1
        pixels += count
    if files == 0:
        raise ValueError(f"No Xcursor files found in {directory}")
    return files, pixels


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: recolor-xcursor CURSOR_DIRECTORY", file=sys.stderr)
        return 2
    try:
        files, pixels = recolor_directory(Path(sys.argv[1]))
    except (OSError, ValueError) as error:
        print(f"recolor-xcursor: {error}", file=sys.stderr)
        return 1
    print(f"Recolored {pixels} pixels in {files} Xcursor files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
