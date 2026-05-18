"""Status file used by the API to read collector state without IPC.

The collector writes a small JSON snapshot every tick to `logs/collector.status.json`.
The API reads (and timestamps) this file to display live status in the dashboard.
"""

from __future__ import annotations

import json
import os
import tempfile
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass
class CollectorStatus:
    pid: int = 0
    started_at: str = ""
    last_tick_at: str = ""
    connected: bool = False
    ace_status: int = 0  # 0=OFF 1=REPLAY 2=LIVE 3=PAUSE
    car: str = ""
    track: str = ""
    session_id: int | None = None
    current_lap_id: int | None = None
    current_lap_number: int = 0
    samples_in_current_lap: int = 0
    last_completed_lap_time_ms: int | None = None
    last_error: str = ""
    sample_rate_hz: int = 25
    extras: dict = field(default_factory=dict)

    def write_atomic(self, path: Path) -> None:
        """Atomic write so the API never reads a half-written file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        self.last_tick_at = datetime.now().isoformat(timespec="milliseconds")
        if not self.started_at:
            self.started_at = self.last_tick_at
        if not self.pid:
            self.pid = os.getpid()

        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=str(path.parent), delete=False, suffix=".tmp"
        ) as tmp:
            json.dump(asdict(self), tmp, ensure_ascii=False)
            tmp_path = Path(tmp.name)

        # On Windows, os.replace can fail with PermissionError if another process
        # (the API) has the destination file briefly open for reading. Retry a few
        # times before giving up — the reader's window is microseconds.
        last_exc: OSError | None = None
        for attempt in range(10):
            try:
                os.replace(tmp_path, path)
                return
            except PermissionError as exc:
                last_exc = exc
                time.sleep(0.005 * (attempt + 1))
        try:
            tmp_path.unlink()
        except FileNotFoundError:
            pass
        if last_exc is not None:
            raise last_exc

    @classmethod
    def read(cls, path: Path) -> "CollectorStatus | None":
        if not path.exists():
            return None
        try:
            with path.open(encoding="utf-8") as f:
                data = json.load(f)
            return cls(**data)
        except (json.JSONDecodeError, TypeError, ValueError):
            return None
