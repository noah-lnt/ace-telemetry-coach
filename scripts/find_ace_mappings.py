"""Find ACE Evo's shared memory page names.

Run this WHILE Assetto Corsa Evo is running and actively in a session
(not the main menu). It enumerates the Windows NT object namespace for
named file mappings (Section objects) that look related to Assetto Corsa
or Kunos, so we can discover whatever naming convention ACE Evo uses.

Usage (from repo root):
    apps/collector/.venv/Scripts/python.exe scripts/find_ace_mappings.py
"""

from __future__ import annotations

import ctypes
import os
import sys
from ctypes import wintypes

if sys.platform != "win32":
    print("Windows only.")
    sys.exit(1)


# ── Native API bindings ──────────────────────────────────────────────────────
ntdll = ctypes.WinDLL("ntdll", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


class UNICODE_STRING(ctypes.Structure):
    _fields_ = [
        ("Length", wintypes.USHORT),
        ("MaximumLength", wintypes.USHORT),
        ("Buffer", wintypes.LPWSTR),
    ]


class OBJECT_ATTRIBUTES(ctypes.Structure):
    _fields_ = [
        ("Length", wintypes.ULONG),
        ("RootDirectory", wintypes.HANDLE),
        ("ObjectName", ctypes.POINTER(UNICODE_STRING)),
        ("Attributes", wintypes.ULONG),
        ("SecurityDescriptor", ctypes.c_void_p),
        ("SecurityQualityOfService", ctypes.c_void_p),
    ]


class OBJECT_DIRECTORY_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("Name", UNICODE_STRING),
        ("TypeName", UNICODE_STRING),
    ]


DIRECTORY_QUERY = 0x0001
OBJ_CASE_INSENSITIVE = 0x00000040
STATUS_NO_MORE_ENTRIES = 0x8000001A
STATUS_MORE_ENTRIES = 0x00000105
STATUS_BUFFER_TOO_SMALL = 0xC0000023


NtOpenDirectoryObject = ntdll.NtOpenDirectoryObject
NtOpenDirectoryObject.argtypes = [
    ctypes.POINTER(wintypes.HANDLE),
    wintypes.DWORD,
    ctypes.POINTER(OBJECT_ATTRIBUTES),
]
NtOpenDirectoryObject.restype = wintypes.LONG

NtQueryDirectoryObject = ntdll.NtQueryDirectoryObject
NtQueryDirectoryObject.argtypes = [
    wintypes.HANDLE,
    ctypes.c_void_p,
    wintypes.ULONG,
    wintypes.BOOLEAN,
    wintypes.BOOLEAN,
    ctypes.POINTER(wintypes.ULONG),
    ctypes.POINTER(wintypes.ULONG),
]
NtQueryDirectoryObject.restype = wintypes.LONG


def _open_dir(path: str) -> int:
    name_buf = ctypes.create_unicode_buffer(path)
    us = UNICODE_STRING()
    us.Buffer = ctypes.cast(name_buf, wintypes.LPWSTR)
    us.Length = len(path) * 2
    us.MaximumLength = us.Length + 2

    attrs = OBJECT_ATTRIBUTES()
    attrs.Length = ctypes.sizeof(OBJECT_ATTRIBUTES)
    attrs.RootDirectory = None
    attrs.ObjectName = ctypes.pointer(us)
    attrs.Attributes = OBJ_CASE_INSENSITIVE
    attrs.SecurityDescriptor = None
    attrs.SecurityQualityOfService = None

    handle = wintypes.HANDLE()
    status = NtOpenDirectoryObject(ctypes.byref(handle), DIRECTORY_QUERY, ctypes.byref(attrs))
    if status != 0:
        raise OSError(f"NtOpenDirectoryObject('{path}') failed: status=0x{status & 0xFFFFFFFF:08x}")
    return handle.value


def _enumerate(dir_handle: int) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    buf_size = 32 * 1024
    buf = (ctypes.c_byte * buf_size)()
    context = wintypes.ULONG(0)
    returned = wintypes.ULONG(0)
    entry_size = ctypes.sizeof(OBJECT_DIRECTORY_INFORMATION)

    while True:
        status = NtQueryDirectoryObject(
            dir_handle,
            buf,
            buf_size,
            False,  # ReturnSingleEntry
            False,  # RestartScan (False = continue from Context)
            ctypes.byref(context),
            ctypes.byref(returned),
        )
        status_unsigned = status & 0xFFFFFFFF
        if status_unsigned == STATUS_NO_MORE_ENTRIES:
            break
        if status != 0 and status_unsigned != STATUS_MORE_ENTRIES:
            raise OSError(f"NtQueryDirectoryObject failed: status=0x{status_unsigned:08x}")

        offset = 0
        base = ctypes.addressof(buf)
        while True:
            entry = OBJECT_DIRECTORY_INFORMATION.from_address(base + offset)
            if entry.Name.Length == 0 and entry.TypeName.Length == 0:
                break
            name = ctypes.wstring_at(entry.Name.Buffer, entry.Name.Length // 2) if entry.Name.Buffer else ""
            type_name = (
                ctypes.wstring_at(entry.TypeName.Buffer, entry.TypeName.Length // 2)
                if entry.TypeName.Buffer
                else ""
            )
            out.append((name, type_name))
            offset += entry_size

        if status_unsigned != STATUS_MORE_ENTRIES:
            break

    return out


def _current_session_id() -> int:
    pid = os.getpid()
    session_id = wintypes.DWORD()
    if not kernel32.ProcessIdToSessionId(pid, ctypes.byref(session_id)):
        return 1  # reasonable default for interactive logon
    return session_id.value


# ── Main ─────────────────────────────────────────────────────────────────────
KEYWORDS = ("ac", "kunos", "evo", "assetto", "corsa", "pmf", "telem")
INTERESTING_TYPES = {"Section"}  # named file mappings


def main() -> None:
    sid = _current_session_id()
    paths = [
        r"\BaseNamedObjects",
        rf"\Sessions\{sid}\BaseNamedObjects",
    ]
    total = 0
    matches: list[tuple[str, str, str]] = []  # (path, name, type)
    for path in paths:
        try:
            h = _open_dir(path)
        except OSError as exc:
            print(f"[!] {path}: {exc}")
            continue
        try:
            entries = _enumerate(h)
        finally:
            kernel32.CloseHandle(h)
        total += len(entries)
        print(f"[i] {path}: {len(entries)} objects")
        for name, type_name in entries:
            low = name.lower()
            if any(k in low for k in KEYWORDS):
                matches.append((path, name, type_name))

    print(f"\n[i] {total} total objects scanned.\n")
    if not matches:
        print("No object whose name contains ac/kunos/evo/assetto/corsa/pmf/telem.")
        print("=> ACE Evo likely doesn't expose telemetry shared memory under any AC-style name.")
        print("   Check ACE Evo's documentation / config for a 'shared memory' or 'broadcasting' flag.")
        return

    print(f"Found {len(matches)} candidate(s):\n")
    sections = [m for m in matches if m[2] in INTERESTING_TYPES]
    others = [m for m in matches if m[2] not in INTERESTING_TYPES]
    if sections:
        print("  Section (= named file mapping):")
        for path, name, _ in sections:
            print(f"    {path}\\{name}")
    if others:
        print("\n  Other types (for reference):")
        for path, name, type_name in others:
            print(f"    [{type_name}] {path}\\{name}")


if __name__ == "__main__":
    main()
