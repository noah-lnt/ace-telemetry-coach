"""Reverse-engineer ACE Evo's physics page layout by sampling while user drives.

Usage:
    apps/collector/.venv/Scripts/python.exe scripts/probe_physics_layout.py [duration_seconds]

The user should drive a full varied lap during the recording: stationary, full
throttle, full brake, max steer left/right, gear shifts, brushing the rev limiter.
"""

from __future__ import annotations

import ctypes
import struct
import sys
import time
from ctypes import wintypes
from dataclasses import dataclass

if sys.platform != "win32":
    print("Windows only.")
    sys.exit(1)

PAGE_NAME = "acevo_pmf_physics"
PAGE_SIZE = 1024
SAMPLE_HZ = 50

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


@dataclass
class SlotStats:
    offset: int
    samples: list[bytes]

    @property
    def floats(self) -> list[float]:
        return [struct.unpack_from("<f", s)[0] for s in self.samples]

    @property
    def ints(self) -> list[int]:
        return [struct.unpack_from("<i", s)[0] for s in self.samples]

    @property
    def f_min(self) -> float:
        return min(self.floats)

    @property
    def f_max(self) -> float:
        return max(self.floats)

    @property
    def i_min(self) -> int:
        return min(self.ints)

    @property
    def i_max(self) -> int:
        return max(self.ints)

    @property
    def unique_count(self) -> int:
        return len({bytes(s) for s in self.samples})


def looks_like_float_range(stats: SlotStats) -> bool:
    """Heuristic: float values in a plausible physics range."""
    try:
        fs = stats.floats
    except Exception:
        return False
    fmin, fmax = min(fs), max(fs)
    # Reject NaN/inf and absurd ranges
    for v in (fmin, fmax):
        if v != v or abs(v) > 1e9:
            return False
    return fmax - fmin > 1e-6


def classify(stats: SlotStats) -> str:
    """Best guess at what the slot represents based on observed range."""
    ints = stats.ints
    floats = stats.floats
    f_min, f_max = min(floats), max(floats)
    i_min, i_max = min(ints), max(ints)

    # Pure-zero
    if i_min == 0 and i_max == 0:
        return "always 0"

    # Monotonic counter (packetId)
    diffs = [ints[i + 1] - ints[i] for i in range(len(ints) - 1)]
    if all(d == 1 for d in diffs):
        return "counter +1/sample (packetId)"
    if all(0 <= d <= 4 for d in diffs):
        return f"slow counter (Δ ∈ [{min(diffs)},{max(diffs)}])"

    # Float-looking values in 0..1 → likely pedal (gas/brake/clutch) or normalized
    if -0.01 <= f_min and f_max <= 1.05 and looks_like_float_range(stats):
        return f"float 0..1  (gas/brake/clutch/norm?)  min={f_min:.3f} max={f_max:.3f}"

    # Float -1..1 → steering angle
    if -1.5 <= f_min and f_max <= 1.5 and abs(f_min) + abs(f_max) > 0.05:
        return f"float -1..1 (steer?)  min={f_min:.3f} max={f_max:.3f}"

    # Float 0..400 → speed in km/h
    if 0 <= f_min and 0 < f_max <= 400 and looks_like_float_range(stats):
        return f"float 0..400 (speedKmh?)  min={f_min:.1f} max={f_max:.1f}"

    # Int -1..8 → gear
    if -2 <= i_min <= i_max <= 9 and i_max - i_min >= 1:
        return f"int gear?  range [{i_min},{i_max}]"

    # Int 500..15000 → rpm
    if 200 <= i_min and i_max <= 20000 and i_max - i_min > 100:
        return f"int rpm?  range [{i_min},{i_max}]"

    if looks_like_float_range(stats):
        return f"float  range [{f_min:.4g}, {f_max:.4g}]"
    if i_max - i_min > 0:
        return f"int  range [{i_min}, {i_max}]"
    return "constant"


def main() -> None:
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 30.0
    n_samples = int(duration * SAMPLE_HZ)

    h = OpenFileMappingW(FILE_MAP_READ, False, PAGE_NAME)
    if not h:
        print(f"OpenFileMapping failed: err={ctypes.get_last_error()}")
        sys.exit(1)
    addr = MapViewOfFile(h, FILE_MAP_READ, 0, 0, PAGE_SIZE)
    if not addr:
        print(f"MapViewOfFile failed: err={ctypes.get_last_error()}")
        CloseHandle(h)
        sys.exit(1)

    print(f"Recording {duration:.0f}s at {SAMPLE_HZ} Hz from '{PAGE_NAME}'.")
    print("DRIVE NOW — vary throttle, brake, steering, gears, speed. GO!\n")

    snapshots: list[bytes] = []
    next_t = time.perf_counter()
    interval = 1.0 / SAMPLE_HZ
    for i in range(n_samples):
        snapshots.append(ctypes.string_at(addr, PAGE_SIZE))
        next_t += interval
        delay = next_t - time.perf_counter()
        if delay > 0:
            time.sleep(delay)
        if i % SAMPLE_HZ == 0:
            print(f"  recorded {i}/{n_samples}…", end="\r", flush=True)

    UnmapViewOfFile(addr)
    CloseHandle(h)
    print(f"\nRecording done ({len(snapshots)} samples). Analyzing slots…\n")

    # Per-4-byte slot
    slot_samples: dict[int, list[bytes]] = {}
    for snap in snapshots:
        for off in range(0, PAGE_SIZE, 4):
            slot_samples.setdefault(off, []).append(snap[off : off + 4])

    stats = [SlotStats(off, samps) for off, samps in slot_samples.items()]

    # Filter to dynamic slots only
    dynamic = [s for s in stats if s.unique_count > 1]
    print(f"{len(dynamic)} dynamic slots out of {len(stats)}.\n")

    # Print all dynamic slots in offset order
    print(f"{'offset':>6}  {'unique':>6}  classification")
    print(f"{'-' * 6}  {'-' * 6}  {'-' * 60}")
    for s in dynamic:
        print(f"{s.offset:>6}  {s.unique_count:>6}  {classify(s)}")


if __name__ == "__main__":
    main()
