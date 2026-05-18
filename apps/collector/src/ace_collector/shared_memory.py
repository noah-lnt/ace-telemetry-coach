"""Win32 shared memory readers for Assetto Corsa Evo.

ACE exposes three named shared memory pages (Win32 file mappings):
  - Local\\acpmf_physics   — physics data, updates at ~333 Hz
  - Local\\acpmf_graphics  — graphics data, updates at ~30 Hz
  - Local\\acpmf_static    — static info, set once per session

The pages are binary-compatible with Assetto Corsa Competizione's published layout.
This module only works on Windows — on other OS, `connect()` will raise.
"""

from __future__ import annotations

import ctypes
import struct
import sys
from ctypes import wintypes


class ACPhysics(ctypes.Structure):
    """Physics page — ~333 Hz update rate."""

    _fields_ = [
        ("packetId", ctypes.c_int),
        ("gas", ctypes.c_float),
        ("brake", ctypes.c_float),
        ("fuel", ctypes.c_float),
        ("gear", ctypes.c_int),
        ("rpms", ctypes.c_int),
        ("steerAngle", ctypes.c_float),
        ("speedKmh", ctypes.c_float),
        ("velocity", ctypes.c_float * 3),
        ("accG", ctypes.c_float * 3),
        ("wheelSlip", ctypes.c_float * 4),
        ("wheelLoad", ctypes.c_float * 4),
        ("wheelsPressure", ctypes.c_float * 4),
        ("wheelAngularSpeed", ctypes.c_float * 4),
        ("tyreWear", ctypes.c_float * 4),
        ("tyreDirtyLevel", ctypes.c_float * 4),
        ("tyreCoreTemperature", ctypes.c_float * 4),
        ("camberRAD", ctypes.c_float * 4),
        ("suspensionTravel", ctypes.c_float * 4),
        ("drs", ctypes.c_float),
        ("tc", ctypes.c_float),
        ("heading", ctypes.c_float),
        ("pitch", ctypes.c_float),
        ("roll", ctypes.c_float),
        ("cgHeight", ctypes.c_float),
        ("carDamage", ctypes.c_float * 5),
        ("numberOfTyresOut", ctypes.c_int),
        ("pitLimiterOn", ctypes.c_int),
        ("abs", ctypes.c_float),
        ("kersCharge", ctypes.c_float),
        ("kersInput", ctypes.c_float),
        ("autoShifterOn", ctypes.c_int),
        ("rideHeight", ctypes.c_float * 2),
        ("turboBoost", ctypes.c_float),
        ("ballast", ctypes.c_float),
        ("airDensity", ctypes.c_float),
        ("airTemp", ctypes.c_float),
        ("roadTemp", ctypes.c_float),
        ("localAngularVel", ctypes.c_float * 3),
        ("finalFF", ctypes.c_float),
        ("performanceMeter", ctypes.c_float),
        ("engineBrake", ctypes.c_int),
        ("ersRecoveryLevel", ctypes.c_int),
        ("ersPowerLevel", ctypes.c_int),
        ("ersHeatCharging", ctypes.c_int),
        ("ersIsCharging", ctypes.c_int),
        ("kersCurrentKJ", ctypes.c_float),
        ("drsAvailable", ctypes.c_int),
        ("drsEnabled", ctypes.c_int),
        ("brakeTemp", ctypes.c_float * 4),
        ("clutch", ctypes.c_float),
        ("tyreTempI", ctypes.c_float * 4),
        ("tyreTempM", ctypes.c_float * 4),
        ("tyreTempO", ctypes.c_float * 4),
        ("isAIControlled", ctypes.c_int),
        ("tyreContactPoint", ctypes.c_float * 12),
        ("tyreContactNormal", ctypes.c_float * 12),
        ("tyreContactHeading", ctypes.c_float * 12),
        ("brakeBias", ctypes.c_float),
        ("localVelocity", ctypes.c_float * 3),
    ]


class ACGraphics(ctypes.Structure):
    """Graphics page — ~30 Hz update rate."""

    _fields_ = [
        ("packetId", ctypes.c_int),
        ("status", ctypes.c_int),  # 0=OFF 1=REPLAY 2=LIVE 3=PAUSE
        ("session", ctypes.c_int),
        ("currentTime", ctypes.c_wchar * 15),
        ("lastTime", ctypes.c_wchar * 15),
        ("bestTime", ctypes.c_wchar * 15),
        ("split", ctypes.c_wchar * 15),
        ("completedLaps", ctypes.c_int),
        ("position", ctypes.c_int),
        ("iCurrentTime", ctypes.c_int),
        ("iLastTime", ctypes.c_int),
        ("iBestTime", ctypes.c_int),
        ("sessionTimeLeft", ctypes.c_float),
        ("distanceTraveled", ctypes.c_float),
        ("isInPit", ctypes.c_int),
        ("currentSectorIndex", ctypes.c_int),
        ("lastSectorTime", ctypes.c_int),
        ("numberOfLaps", ctypes.c_int),
        ("tyreCompound", ctypes.c_wchar * 33),
        ("replayTimeMultiplier", ctypes.c_float),
        ("normalizedCarPosition", ctypes.c_float),
        ("carCoordinates", ctypes.c_float * 3),
        ("penaltyTime", ctypes.c_float),
        ("flag", ctypes.c_int),
        ("idealLineOn", ctypes.c_int),
        ("isInPitLane", ctypes.c_int),
        ("surfaceGrip", ctypes.c_float),
        ("mandatoryPitDone", ctypes.c_int),
        ("windSpeed", ctypes.c_float),
        ("windDirection", ctypes.c_float),
        ("isSetupMenuVisible", ctypes.c_int),
        ("mainDisplayIndex", ctypes.c_int),
        ("secondaryDisplayIndex", ctypes.c_int),
        ("tc", ctypes.c_int),
        ("tcCut", ctypes.c_int),
        ("engineMap", ctypes.c_int),
        ("abs", ctypes.c_int),
        ("fuelXLap", ctypes.c_float),
        ("rainLights", ctypes.c_int),
        ("flashingLights", ctypes.c_int),
        ("lightsStage", ctypes.c_int),
        ("exhaustTemperature", ctypes.c_float),
        ("wiperLV", ctypes.c_int),
        ("driverStintTotalTimeLeft", ctypes.c_int),
        ("driverStintTimeLeft", ctypes.c_int),
        ("rainTyres", ctypes.c_int),
    ]


_STATIC_PAGE_SIZE = 1024


class ACStatic:
    """ACE Evo static info — ASCII bytes (NOT wchar like ACC).

    Reverse-engineered on 2026-05-18 against ACE Evo build 0.6.3 (sm "1.0")
    by dumping the raw bytes at `acevo_pmf_static`. Offsets are observation-
    based and may shift in future ACE builds. Fields whose offset is unknown
    return empty strings.

    Known offsets:
      0   smVersion (char[15])
      15  acVersion (char[15])
      36  sessionType (char[48])
      84  numberOfSessions (int)
      88  numCars (int)
      92  countryCode (char[4])
      96  carModel (char[33])  ← hypothesis; was empty when first observed
      136 track (char[33])
      169 trackConfiguration (char[33])
      204 trackSPlineLength (float)
    """

    def __init__(self, raw: bytes) -> None:
        self._raw = raw

    def _str(self, offset: int, max_len: int) -> str:
        chunk = self._raw[offset : offset + max_len]
        end = chunk.find(b"\x00")
        if end != -1:
            chunk = chunk[:end]
        return chunk.decode("ascii", errors="replace").strip()

    def _int(self, offset: int) -> int:
        return struct.unpack_from("<i", self._raw, offset)[0]

    def _float(self, offset: int) -> float:
        return struct.unpack_from("<f", self._raw, offset)[0]

    @property
    def smVersion(self) -> str:
        return self._str(0, 15)

    @property
    def acVersion(self) -> str:
        return self._str(15, 15)

    @property
    def sessionType(self) -> str:
        return self._str(36, 48)

    @property
    def numberOfSessions(self) -> int:
        return self._int(84)

    @property
    def numCars(self) -> int:
        return self._int(88)

    @property
    def countryCode(self) -> str:
        return self._str(92, 4)

    @property
    def carModel(self) -> str:
        return self._str(96, 33)

    @property
    def track(self) -> str:
        return self._str(136, 33)

    @property
    def trackConfiguration(self) -> str:
        return self._str(169, 33)

    @property
    def trackSPlineLength(self) -> float:
        return self._float(204)

    # Fields we haven't located yet in ACE Evo — return empty defaults so
    # existing collector code can keep using them safely.
    @property
    def playerName(self) -> str:
        return ""

    @property
    def playerSurname(self) -> str:
        return ""

    @property
    def playerNick(self) -> str:
        return ""

    @property
    def carSkin(self) -> str:
        return ""

    @property
    def sectorCount(self) -> int:
        return 0

    @property
    def maxRpm(self) -> int:
        return 0


# ACE Evo publishes its shared memory under `acevo_pmf_*` (per-session, so the
# `Local\` prefix is implicit when opened from a process in the same session).
# We keep the legacy AC1/ACC `acpmf_*` names as a fallback in case a future
# build reverts, or for users running older AC titles against this codebase.
_PAGE_CANDIDATES = {
    "physics": ("acevo_pmf_physics", "Local\\acevo_pmf_physics", "acpmf_physics", "Local\\acpmf_physics"),
    "graphics": ("acevo_pmf_graphics", "Local\\acevo_pmf_graphics", "acpmf_graphics", "Local\\acpmf_graphics"),
    "static": ("acevo_pmf_static", "Local\\acevo_pmf_static", "acpmf_static", "Local\\acpmf_static"),
}

_FILE_MAP_READ = 0x0004


class SharedMemoryNotAvailable(RuntimeError):
    """Raised when the ACE shared memory pages cannot be opened."""


if sys.platform == "win32":
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    _OpenFileMappingW = _kernel32.OpenFileMappingW
    _OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    _OpenFileMappingW.restype = wintypes.HANDLE

    _MapViewOfFile = _kernel32.MapViewOfFile
    _MapViewOfFile.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_size_t,
    ]
    _MapViewOfFile.restype = ctypes.c_void_p

    _UnmapViewOfFile = _kernel32.UnmapViewOfFile
    _UnmapViewOfFile.argtypes = [ctypes.c_void_p]
    _UnmapViewOfFile.restype = wintypes.BOOL

    _CloseHandle = _kernel32.CloseHandle
    _CloseHandle.argtypes = [wintypes.HANDLE]
    _CloseHandle.restype = wintypes.BOOL


class _MappedPage:
    """Opens an EXISTING named file mapping and exposes its address.

    Critically, this uses OpenFileMapping (not CreateFileMapping). If the
    mapping doesn't exist, open() raises — unlike mmap.mmap(-1, ...) which
    would silently create an empty page-file-backed mapping.
    """

    def __init__(self, name: str, size: int):
        self.name = name
        self.size = size
        self._handle: int = 0
        self._address: int = 0

    def open(self) -> None:
        h = _OpenFileMappingW(_FILE_MAP_READ, False, self.name)
        if not h:
            err = ctypes.get_last_error()
            raise SharedMemoryNotAvailable(
                f"OpenFileMapping('{self.name}') failed (Win32 err={err})."
            )
        addr = _MapViewOfFile(h, _FILE_MAP_READ, 0, 0, self.size)
        if not addr:
            err = ctypes.get_last_error()
            _CloseHandle(h)
            raise SharedMemoryNotAvailable(
                f"MapViewOfFile('{self.name}') failed (Win32 err={err})."
            )
        self._handle = h
        self._address = addr

    @property
    def address(self) -> int:
        return self._address

    def close(self) -> None:
        if self._address:
            _UnmapViewOfFile(self._address)
            self._address = 0
        if self._handle:
            _CloseHandle(self._handle)
            self._handle = 0


def _open_first_available(candidates: tuple[str, ...], size: int) -> _MappedPage:
    """Try each candidate name; return the first one that opens successfully."""
    last_err: SharedMemoryNotAvailable | None = None
    for name in candidates:
        page = _MappedPage(name, size)
        try:
            page.open()
            return page
        except SharedMemoryNotAvailable as exc:
            last_err = exc
    assert last_err is not None
    raise last_err


class ACESharedMemory:
    """Connects to and reads the three ACE shared memory pages."""

    def __init__(self) -> None:
        self._physics: _MappedPage | None = None
        self._graphics: _MappedPage | None = None
        self._static: _MappedPage | None = None

    def connect(self) -> None:
        if sys.platform != "win32":
            raise SharedMemoryNotAvailable(
                "ACE shared memory is Windows-only. Use --demo for development on other OS."
            )
        try:
            self._physics = _open_first_available(
                _PAGE_CANDIDATES["physics"], ctypes.sizeof(ACPhysics)
            )
            self._graphics = _open_first_available(
                _PAGE_CANDIDATES["graphics"], ctypes.sizeof(ACGraphics)
            )
            self._static = _open_first_available(
                _PAGE_CANDIDATES["static"], _STATIC_PAGE_SIZE
            )
        except SharedMemoryNotAvailable as exc:
            self.close()
            raise SharedMemoryNotAvailable(
                f"Could not open ACE shared memory ({exc}). "
                "Is Assetto Corsa Evo running and in a session (not the main menu)?"
            ) from exc

    def is_graphics_populated(self) -> bool:
        """ACE Evo 0.6.3 does not publish the graphics page; detect that here."""
        if self._graphics is None:
            return False
        sample = ctypes.string_at(self._graphics.address, 64)
        return any(b != 0 for b in sample)

    @property
    def page_names(self) -> dict[str, str]:
        """Return the page names that were actually opened — for diagnostics."""
        return {
            "physics": self._physics.name if self._physics else "",
            "graphics": self._graphics.name if self._graphics else "",
            "static": self._static.name if self._static else "",
        }

    def read_physics(self) -> ACPhysics:
        assert self._physics is not None, "call connect() first"
        return ACPhysics.from_buffer_copy(
            ctypes.string_at(self._physics.address, self._physics.size)
        )

    def read_graphics(self) -> ACGraphics:
        assert self._graphics is not None, "call connect() first"
        return ACGraphics.from_buffer_copy(
            ctypes.string_at(self._graphics.address, self._graphics.size)
        )

    def read_static(self) -> ACStatic:
        assert self._static is not None, "call connect() first"
        return ACStatic(ctypes.string_at(self._static.address, self._static.size))

    def close(self) -> None:
        for page in (self._physics, self._graphics, self._static):
            if page is not None:
                page.close()
        self._physics = self._graphics = self._static = None
