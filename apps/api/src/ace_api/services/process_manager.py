"""Spawn and supervise the collector subprocess.

The API runs natively on Windows (next to the collector), so we can simply
spawn `python -m ace_collector` as a child process and track its PID.
"""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
from pathlib import Path

import psutil

from ..config import Settings, get_settings


class ProcessManager:
    def __init__(self, settings: Settings | None = None):
        self.s = settings or get_settings()

    # ── State helpers ────────────────────────────────────────────────────────
    def _read_pid(self) -> int | None:
        f = self.s.collector_pid_file
        if not f.exists():
            return None
        try:
            return int(f.read_text().strip())
        except (ValueError, OSError):
            return None

    def _write_pid(self, pid: int) -> None:
        self.s.collector_pid_file.write_text(str(pid))

    def _clear_pid(self) -> None:
        try:
            self.s.collector_pid_file.unlink()
        except FileNotFoundError:
            pass

    def _process_alive(self, pid: int) -> bool:
        try:
            p = psutil.Process(pid)
            if not p.is_running():
                return False
            if p.status() == psutil.STATUS_ZOMBIE:
                return False
            # Sanity check: command line should contain "ace_collector"
            cmdline = " ".join(p.cmdline()).lower()
            return "ace_collector" in cmdline
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return False

    # ── Public API ───────────────────────────────────────────────────────────
    def is_running(self) -> bool:
        pid = self._read_pid()
        if pid is None:
            return False
        if self._process_alive(pid):
            return True
        self._clear_pid()
        return False

    def get_pid(self) -> int | None:
        return self._read_pid() if self.is_running() else None

    def start(self) -> tuple[bool, int | None, str]:
        if self.is_running():
            return False, self._read_pid(), "Collector is already running"

        cmd = shlex.split(self.s.collector_cmd) if os.name != "nt" else self.s.collector_cmd
        cwd = Path(self.s.collector_cwd).resolve()
        log_path = self.s.collector_log_file
        log_path.parent.mkdir(parents=True, exist_ok=True)

        # On Windows, detach so the API can be restarted without killing the collector.
        # On POSIX, use setsid for the same effect.
        creationflags = 0
        preexec_fn = None
        if sys.platform == "win32":
            creationflags = (
                subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
                | getattr(subprocess, "DETACHED_PROCESS", 0)
            )
        else:
            preexec_fn = os.setsid  # type: ignore[assignment]

        try:
            stdout = open(log_path, "a", encoding="utf-8", buffering=1)
            proc = subprocess.Popen(
                cmd,
                cwd=str(cwd),
                stdout=stdout,
                stderr=subprocess.STDOUT,
                shell=False,
                creationflags=creationflags,
                preexec_fn=preexec_fn,
                env={**os.environ},
            )
        except (FileNotFoundError, OSError) as exc:
            return False, None, f"Cannot spawn collector: {exc}"

        self._write_pid(proc.pid)
        return True, proc.pid, "Collector started"

    def stop(self, *, timeout: float = 10.0) -> tuple[bool, str]:
        pid = self._read_pid()
        if pid is None:
            return False, "Collector is not running"
        if not self._process_alive(pid):
            self._clear_pid()
            return False, "Collector process is not alive (stale PID file)"

        try:
            p = psutil.Process(pid)
            # Try graceful termination first
            p.terminate()
            try:
                p.wait(timeout=timeout)
            except psutil.TimeoutExpired:
                p.kill()
                p.wait(timeout=3)
        except psutil.NoSuchProcess:
            pass
        finally:
            self._clear_pid()
        return True, "Collector stopped"

    def tail_log(self, lines: int = 100) -> str:
        log_path = self.s.collector_log_file
        if not log_path.exists():
            return ""
        with log_path.open("rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            block = 4096
            data = b""
            while size > 0 and data.count(b"\n") <= lines:
                read = min(block, size)
                size -= read
                f.seek(size)
                data = f.read(read) + data
        text = data.decode("utf-8", errors="replace")
        return "\n".join(text.splitlines()[-lines:])
