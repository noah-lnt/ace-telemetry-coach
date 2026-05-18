"""Dump the raw bytes of ACE Evo's shared memory pages for layout analysis.

Run this WHILE Assetto Corsa Evo is running and you are actively DRIVING
on track (not paused, not in a menu, not in a replay).

Usage (from repo root):
    apps/collector/.venv/Scripts/python.exe scripts/dump_ace_pages.py
"""

from __future__ import annotations

import ctypes
import struct
import sys
import time
from ctypes import wintypes

if sys.platform != "win32":
    print("Windows only.")
    sys.exit(1)


PAGES = [
    ("physics", "acevo_pmf_physics", 1024),
    ("graphics", "acevo_pmf_graphics", 2048),
    ("static", "acevo_pmf_static", 1024),
]

FILE_MAP_READ = 0x0004

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
OpenFileMappingW = kernel32.OpenFileMappingW
OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
OpenFileMappingW.restype = wintypes.HANDLE
MapViewOfFile = kernel32.MapViewOfFile
MapViewOfFile.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t,
]
MapViewOfFile.restype = ctypes.c_void_p
UnmapViewOfFile = kernel32.UnmapViewOfFile
UnmapViewOfFile.argtypes = [ctypes.c_void_p]
UnmapViewOfFile.restype = wintypes.BOOL
CloseHandle = kernel32.CloseHandle
CloseHandle.argtypes = [wintypes.HANDLE]
CloseHandle.restype = wintypes.BOOL


def open_page(name: str, size: int) -> tuple[int, int]:
    h = OpenFileMappingW(FILE_MAP_READ, False, name)
    if not h:
        raise OSError(f"OpenFileMapping('{name}') failed: err={ctypes.get_last_error()}")
    addr = MapViewOfFile(h, FILE_MAP_READ, 0, 0, size)
    if not addr:
        CloseHandle(h)
        raise OSError(f"MapViewOfFile('{name}') failed: err={ctypes.get_last_error()}")
    return h, addr


def snapshot(addr: int, size: int) -> bytes:
    return ctypes.string_at(addr, size)


def hex_dump(data: bytes, max_bytes: int = 256) -> str:
    out_lines = []
    data = data[:max_bytes]
    for i in range(0, len(data), 16):
        chunk = data[i : i + 16]
        hex_part = " ".join(f"{b:02x}" for b in chunk)
        ascii_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        out_lines.append(f"  {i:04x}  {hex_part:<47}  {ascii_part}")
    return "\n".join(out_lines)


def detect_ascii_strings(data: bytes, min_len: int = 4) -> list[tuple[int, str]]:
    """Find runs of printable ASCII (8-bit) — surfaces things like 'evo', 'imola'."""
    out = []
    cur_start = None
    cur = bytearray()
    for i, b in enumerate(data):
        if 32 <= b < 127:
            if cur_start is None:
                cur_start = i
            cur.append(b)
        else:
            if cur_start is not None and len(cur) >= min_len:
                out.append((cur_start, cur.decode("ascii", errors="replace")))
            cur_start = None
            cur.clear()
    if cur_start is not None and len(cur) >= min_len:
        out.append((cur_start, cur.decode("ascii", errors="replace")))
    return out


def detect_utf16_strings(data: bytes, min_len: int = 3) -> list[tuple[int, str]]:
    """Find runs of UTF-16-LE printable chars (the AC/ACC convention)."""
    out = []
    i = 0
    while i < len(data) - 1:
        # Look for printable UTF-16LE: low byte 32-126, high byte == 0
        if 32 <= data[i] < 127 and data[i + 1] == 0:
            start = i
            chars = []
            while i < len(data) - 1 and 32 <= data[i] < 127 and data[i + 1] == 0:
                chars.append(chr(data[i]))
                i += 2
            if len(chars) >= min_len:
                out.append((start, "".join(chars)))
        else:
            i += 2  # advance one UTF-16 unit
    return out


def parse_first_ints_floats(data: bytes, n: int = 16) -> list[tuple[int, int, float]]:
    """Print first `n` 32-bit slots as both int and float to spot packet IDs and physics values."""
    out = []
    for i in range(n):
        off = i * 4
        if off + 4 > len(data):
            break
        (as_int,) = struct.unpack_from("<i", data, off)
        (as_float,) = struct.unpack_from("<f", data, off)
        out.append((off, as_int, as_float))
    return out


def dump_page(label: str, name: str, size: int) -> None:
    print(f"\n{'=' * 70}")
    print(f"PAGE: {label}  ({name})")
    print(f"{'=' * 70}")
    try:
        h, addr = open_page(name, size)
    except OSError as exc:
        print(f"  ERROR: {exc}")
        return

    # Read twice with a short delay so we can see which slots are changing
    snap1 = snapshot(addr, size)
    time.sleep(0.05)
    snap2 = snapshot(addr, size)
    UnmapViewOfFile(addr)
    CloseHandle(h)

    print(f"\n  Mapped size requested: {size} bytes")
    print(f"\n  First 256 bytes (snapshot #1):\n")
    print(hex_dump(snap1, 256))

    print(f"\n  First 16 int32/float32 slots (snapshot #1):")
    print(f"  {'offset':>6} {'int32':>14} {'float32':>16}")
    for off, as_int, as_float in parse_first_ints_floats(snap1, 24):
        print(f"  {off:>6}  {as_int:>14}  {as_float:>16.6g}")

    # Slots that changed between snapshots
    changed: list[int] = []
    for i in range(0, min(len(snap1), len(snap2)), 4):
        if snap1[i : i + 4] != snap2[i : i + 4]:
            changed.append(i)
    print(f"\n  Slots changed between two 50ms snapshots: {len(changed)} slots")
    if changed and len(changed) < 40:
        print(f"    offsets: {changed}")

    utf16 = detect_utf16_strings(snap1, min_len=3)
    if utf16:
        print(f"\n  UTF-16LE strings found (offset, value):")
        for off, s in utf16[:40]:
            print(f"    @{off:>4}: {s!r}")

    ascii_str = detect_ascii_strings(snap1, min_len=5)
    if ascii_str:
        print(f"\n  ASCII strings found (offset, value):")
        for off, s in ascii_str[:40]:
            print(f"    @{off:>4}: {s!r}")


def main() -> None:
    print("ACE Evo shared memory dumper")
    print("  Make sure ACE Evo is running AND you are currently driving on track.\n")
    for label, name, size in PAGES:
        dump_page(label, name, size)


if __name__ == "__main__":
    main()
