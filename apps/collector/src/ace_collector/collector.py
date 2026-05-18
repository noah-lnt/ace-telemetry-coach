"""Main collection loop — orchestrates shared memory → DB writes."""

from __future__ import annotations

import logging
import signal
import time
from contextlib import suppress

from rich.console import Console
from rich.logging import RichHandler
from sqlalchemy import text

from .config import Config
from .db import (
    bulk_insert_telemetry,
    create_lap,
    create_session,
    end_session,
    finalize_lap,
    get_setting,
    make_engine,
)
from .shared_memory import ACESharedMemory, SharedMemoryNotAvailable
from .status import CollectorStatus

console = Console()


def _setup_logging(log_dir):
    log_file = log_dir / "collector.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
        datefmt="[%X]",
        handlers=[
            RichHandler(console=console, rich_tracebacks=True),
            logging.FileHandler(log_file, encoding="utf-8"),
        ],
    )
    return logging.getLogger("ace_collector")


class Collector:
    """Reads ACE shared memory at fixed Hz and writes telemetry to MariaDB."""

    # samples are buffered and flushed in batches to reduce transaction overhead
    BATCH_SIZE = 50

    def __init__(self, config: Config):
        self.config = config
        self.log = _setup_logging(config.log_dir)
        self.engine = make_engine(config.database_url)
        self.shm = ACESharedMemory()
        self.status = CollectorStatus(sample_rate_hz=config.sample_rate_hz)
        self.status_path = config.log_dir / "collector.status.json"
        self._stop = False
        self._session_id: int | None = None
        self._current_lap_id: int | None = None
        self._lap_number = 0
        self._last_completed_laps = 0
        self._last_packet_id = -1
        self._buffer: list[dict] = []
        # ACE Evo 0.6.3 doesn't publish the graphics page. When that's the
        # case we derive "driving" from physics, use world position from
        # `tyreContactPoint` (offset 420), and segment laps from cumulative
        # distance + euclidean return-to-start heuristic.
        self._physics_only = False
        self._track_length_m: float = 0.0
        self._lap_start_perf_counter: float = 0.0
        self._lap_last_tick_perf: float = 0.0
        self._lap_distance_m: float = 0.0
        self._lap_start_pos: tuple[float, float, float] | None = None
        self._lap_left_start_zone = False

    def install_signal_handlers(self) -> None:
        def handler(signum, _frame):
            self.log.info("Received signal %s — shutting down", signum)
            self._stop = True

        signal.signal(signal.SIGINT, handler)
        with suppress(AttributeError):
            signal.signal(signal.SIGTERM, handler)

    def run(self) -> None:
        self.install_signal_handlers()
        self.log.info("[bold green]ACE Telemetry Collector starting[/]")
        self.log.info("DB: %s", self._safe_db_url())

        # First: check DB is reachable
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            self.log.info("Database connection OK")
        except Exception as exc:  # noqa: BLE001
            self.status.last_error = f"DB unreachable: {exc}"
            self.status.write_atomic(self.status_path)
            self.log.error("[red]Cannot reach MariaDB:[/] %s", exc)
            raise

        # Second: shared memory
        try:
            self.shm.connect()
        except SharedMemoryNotAvailable as exc:
            self.status.last_error = str(exc)
            self.status.write_atomic(self.status_path)
            self.log.error("[red]%s[/]", exc)
            raise

        self.log.info("Shared memory opened: %s", self.shm.page_names)
        self.status.connected = True
        self._physics_only = not self.shm.is_graphics_populated()
        if self._physics_only:
            self.log.warning(
                "[yellow]Graphics page is empty — ACE Evo 0.6.3 does not "
                "publish it. Running in physics-only mode: lap segmentation "
                "uses a distance + return-to-start heuristic, lap times are "
                "wall-clock, and isInPitLane is unavailable.[/]"
            )

        try:
            self._initialize_session()
            self._loop()
        finally:
            self._cleanup()

    # ── Session / lap state machine ───────────────────────────────────────────
    def _initialize_session(self) -> None:
        static = self.shm.read_static()
        car = (static.carModel or "").strip()
        track = (static.track or "").strip()
        track_config = (static.trackConfiguration or "").strip()
        if track and track_config:
            track = f"{track} — {track_config}"
        # ACE Evo 0.6.3 doesn't publish carModel in shared memory — fall back to
        # the operator-supplied override from Réglages so the LLM has context.
        if not car:
            try:
                car = get_setting(self.engine, "manual_car", "").strip()
            except Exception:  # noqa: BLE001
                car = ""
        player = f"{(static.playerName or '').strip()} {(static.playerSurname or '').strip()}".strip()

        self._session_id = create_session(
            self.engine,
            car=car or "unknown",
            track=track or "unknown",
            track_length=float(static.trackSPlineLength) if static.trackSPlineLength else None,
            player=player or None,
        )
        self.status.session_id = self._session_id
        self.status.car = car
        self.status.track = track
        self._track_length_m = float(static.trackSPlineLength) or 0.0
        self.log.info(
            "Session %s started — car=[bold]%s[/]  track=[bold]%s[/]  (%.0fm)",
            self._session_id,
            car,
            track,
            self._track_length_m,
        )

    def _loop(self) -> None:
        interval = 1.0 / self.config.sample_rate_hz
        self.log.info("Sampling at %d Hz", self.config.sample_rate_hz)

        while not self._stop:
            t0 = time.perf_counter()
            try:
                self._tick()
            except Exception as exc:  # noqa: BLE001
                self.log.exception("Tick error: %s", exc)
                self.status.last_error = str(exc)

            try:
                self.status.write_atomic(self.status_path)
            except OSError as exc:
                # Status file is best-effort — never kill the collector over it.
                self.log.warning("Status write failed: %s", exc)
            elapsed = time.perf_counter() - t0
            sleep_for = max(0.0, interval - elapsed)
            time.sleep(sleep_for)

    def _tick(self) -> None:
        phys = self.shm.read_physics()
        gfx = self.shm.read_graphics()

        if phys.packetId == self._last_packet_id:
            return
        self._last_packet_id = phys.packetId

        if self._physics_only:
            engine_on = phys.rpms > 100
            self.status.ace_status = 2 if engine_on else 0
            if not engine_on:
                return
            if self._current_lap_id is None:
                self._start_new_lap(1)
                self._reset_physics_lap_state()
            elif self._detect_physics_lap_completion(phys):
                lap_time_ms = int((time.perf_counter() - self._lap_start_perf_counter) * 1000)
                self.log.info(
                    "[cyan]Lap %d done (%.3fs, %.0fm driven)[/]",
                    self._lap_number,
                    lap_time_ms / 1000.0,
                    self._lap_distance_m,
                )
                self._finalize_current_lap(lap_time_ms)
                self._start_new_lap(self._lap_number + 1)
                self._reset_physics_lap_state()
        else:
            self.status.ace_status = int(gfx.status)
            if gfx.status != 2:  # only LIVE
                return
            # Detect new lap completion
            if gfx.completedLaps > self._last_completed_laps:
                self._finalize_current_lap(int(gfx.iLastTime))
                self._last_completed_laps = gfx.completedLaps
            # Start a new lap if needed
            if self._current_lap_id is None:
                self._start_new_lap(int(gfx.completedLaps) + 1)
            # Skip near-stationary samples in the pits (configurable)
            if phys.speedKmh < self.config.min_speed_kmh and gfx.isInPitLane:
                return

        row = self._sample_row(phys, gfx)
        self._buffer.append(row)
        self.status.samples_in_current_lap += 1

        if len(self._buffer) >= self.BATCH_SIZE:
            self._flush()

    def _sample_row(self, phys, gfx) -> dict:
        if self._physics_only:
            # Wall-clock timestamp since lap start, since the graphics page
            # (which carries iCurrentTime) is empty in ACE Evo 0.6.3.
            timestamp_ms = int((time.perf_counter() - self._lap_start_perf_counter) * 1000)
            # World position taken from FL tyre contact point (close enough
            # to the car centre for visualisation purposes).
            pos_x = float(phys.tyreContactPoint[0])
            pos_y = float(phys.tyreContactPoint[1])
            pos_z = float(phys.tyreContactPoint[2])
            track_position = (
                min(1.0, max(0.0, self._lap_distance_m / self._track_length_m))
                if self._track_length_m > 0
                else 0.0
            )
        else:
            timestamp_ms = int(gfx.iCurrentTime)
            track_position = float(gfx.normalizedCarPosition)
            pos_x = float(gfx.carCoordinates[0])
            pos_y = float(gfx.carCoordinates[1])
            pos_z = float(gfx.carCoordinates[2])
        return {
            "lap_id": self._current_lap_id,
            "timestamp_ms": timestamp_ms,
            "track_position": track_position,
            "pos_x": pos_x,
            "pos_y": pos_y,
            "pos_z": pos_z,
            "speed_kmh": float(phys.speedKmh),
            "throttle": float(phys.gas),
            "brake": float(phys.brake),
            "clutch": float(phys.clutch),
            "steer_angle": float(phys.steerAngle),
            "gear": int(phys.gear),
            "rpm": int(phys.rpms),
            "g_lat": float(phys.accG[0]),
            "g_vert": float(phys.accG[1]),
            "g_long": float(phys.accG[2]),
            "abs_active": float(phys.abs),
            "tc_active": float(phys.tc),
            "brake_temp_fl": float(phys.brakeTemp[0]),
            "brake_temp_fr": float(phys.brakeTemp[1]),
            "brake_temp_rl": float(phys.brakeTemp[2]),
            "brake_temp_rr": float(phys.brakeTemp[3]),
            "tyre_temp_fl": float(phys.tyreCoreTemperature[0]),
            "tyre_temp_fr": float(phys.tyreCoreTemperature[1]),
            "tyre_temp_rl": float(phys.tyreCoreTemperature[2]),
            "tyre_temp_rr": float(phys.tyreCoreTemperature[3]),
        }

    def _start_new_lap(self, lap_number: int) -> None:
        assert self._session_id is not None
        self._current_lap_id = create_lap(
            self.engine, session_id=self._session_id, lap_number=lap_number
        )
        self._lap_number = lap_number
        self.status.current_lap_id = self._current_lap_id
        self.status.current_lap_number = lap_number
        self.status.samples_in_current_lap = 0
        self.log.info("[cyan]Lap %d started (id=%d)[/]", lap_number, self._current_lap_id)

    def _finalize_current_lap(self, lap_time_ms: int) -> None:
        if self._current_lap_id is None:
            return
        self._flush()
        finalize_lap(self.engine, lap_id=self._current_lap_id, lap_time_ms=lap_time_ms)
        m = lap_time_ms // 60_000
        s = (lap_time_ms % 60_000) / 1000
        self.log.info("[green]Lap %d done: %d:%06.3f[/]", self._lap_number, m, s)
        self.status.last_completed_lap_time_ms = lap_time_ms
        self._current_lap_id = None
        self.status.current_lap_id = None
        self.status.samples_in_current_lap = 0

    def _flush(self) -> None:
        if not self._buffer:
            return
        bulk_insert_telemetry(self.engine, self._buffer)
        self._buffer = []

    # ── Physics-only lap detection ────────────────────────────────────────────
    def _reset_physics_lap_state(self) -> None:
        now = time.perf_counter()
        self._lap_start_perf_counter = now
        self._lap_last_tick_perf = now
        self._lap_distance_m = 0.0
        self._lap_start_pos = None
        self._lap_left_start_zone = False

    def _detect_physics_lap_completion(self, phys) -> bool:
        """Heuristic lap completion when the graphics page is unavailable.

        Combines integrated distance (from speedKmh × dt) with euclidean
        return-to-start (from tyreContactPoint world position). A lap fires
        when the car has driven at least 85% of the track length AND is
        back within 25m of where the lap began. A hard fallback at 120%
        of the track length prevents infinite open laps if the position
        check never matches (e.g. user took a wildly different line).
        """
        now = time.perf_counter()
        dt = now - self._lap_last_tick_perf
        self._lap_last_tick_perf = now

        # Integrate distance even while parked (effectively 0)
        self._lap_distance_m += (float(phys.speedKmh) / 3.6) * dt

        # Capture lap-start position once the car is actually moving.
        cur_pos = (
            float(phys.tyreContactPoint[0]),
            float(phys.tyreContactPoint[1]),
            float(phys.tyreContactPoint[2]),
        )
        if self._lap_start_pos is None:
            if phys.speedKmh > 1.0:
                self._lap_start_pos = cur_pos
            return False

        if self._track_length_m <= 0:
            return False  # without a known track length the heuristic isn't safe

        dx = cur_pos[0] - self._lap_start_pos[0]
        dy = cur_pos[1] - self._lap_start_pos[1]
        dz = cur_pos[2] - self._lap_start_pos[2]
        dist_from_start = (dx * dx + dy * dy + dz * dz) ** 0.5

        if dist_from_start > 50.0:
            self._lap_left_start_zone = True

        if (
            self._lap_left_start_zone
            and self._lap_distance_m > 0.85 * self._track_length_m
            and dist_from_start < 25.0
        ):
            return True

        # Hard fallback: we've driven well past one full lap-length without
        # the position check triggering. Force a lap boundary so we don't
        # accumulate forever.
        if self._lap_distance_m > 1.2 * self._track_length_m:
            return True

        return False

    def _cleanup(self) -> None:
        with suppress(Exception):
            self._flush()
        with suppress(Exception):
            if self._current_lap_id is not None:
                finalize_lap(self.engine, lap_id=self._current_lap_id, lap_time_ms=0, is_valid=False)
        with suppress(Exception):
            if self._session_id is not None:
                end_session(self.engine, self._session_id)
        with suppress(Exception):
            self.shm.close()
        self.status.connected = False
        self.status.write_atomic(self.status_path)
        self.log.info("Collector stopped")

    def _safe_db_url(self) -> str:
        url = self.config.database_url
        if "@" in url and "://" in url:
            scheme, rest = url.split("://", 1)
            creds, host = rest.split("@", 1)
            return f"{scheme}://***@{host}"
        return url
