"""
Assetto Corsa Evo - Telemetry Collector
Reads shared memory from ACE and logs lap data to SQLite
Usage: python ace_telemetry_collector.py
"""

import mmap
import ctypes
import struct
import sqlite3
import time
import json
from datetime import datetime
from pathlib import Path

# ─── Shared Memory Structures (ACE / AC compatible) ───────────────────────────

class ACPhysics(ctypes.Structure):
    """Physics page - updated at ~333Hz"""
    _fields_ = [
        ("packetId",        ctypes.c_int),
        ("gas",             ctypes.c_float),   # throttle 0-1
        ("brake",           ctypes.c_float),   # brake 0-1
        ("fuel",            ctypes.c_float),
        ("gear",            ctypes.c_int),
        ("rpms",            ctypes.c_int),
        ("steerAngle",      ctypes.c_float),   # degrees
        ("speedKmh",        ctypes.c_float),
        ("velocity",        ctypes.c_float * 3),
        ("accG",            ctypes.c_float * 3),  # Gx, Gy, Gz
        ("wheelSlip",       ctypes.c_float * 4),
        ("wheelLoad",       ctypes.c_float * 4),
        ("wheelsPressure",  ctypes.c_float * 4),
        ("wheelAngularSpeed", ctypes.c_float * 4),
        ("tyreWear",        ctypes.c_float * 4),
        ("tyreDirtyLevel",  ctypes.c_float * 4),
        ("tyreCoreTemperature", ctypes.c_float * 4),
        ("camberRAD",       ctypes.c_float * 4),
        ("suspensionTravel", ctypes.c_float * 4),
        ("drs",             ctypes.c_float),
        ("tc",              ctypes.c_float),   # TC intervention
        ("heading",         ctypes.c_float),
        ("pitch",           ctypes.c_float),
        ("roll",            ctypes.c_float),
        ("cgHeight",        ctypes.c_float),
        ("carDamage",       ctypes.c_float * 5),
        ("numberOfTyresOut", ctypes.c_int),
        ("pitLimiterOn",    ctypes.c_int),
        ("abs",             ctypes.c_float),   # ABS intervention
        ("kersCharge",      ctypes.c_float),
        ("kersInput",       ctypes.c_float),
        ("autoShifterOn",   ctypes.c_int),
        ("rideHeight",      ctypes.c_float * 2),
        ("turboBoost",      ctypes.c_float),
        ("ballast",         ctypes.c_float),
        ("airDensity",      ctypes.c_float),
        ("airTemp",         ctypes.c_float),
        ("roadTemp",        ctypes.c_float),
        ("localAngularVel", ctypes.c_float * 3),
        ("finalFF",         ctypes.c_float),
        ("performanceMeter", ctypes.c_float),
        ("engineBrake",     ctypes.c_int),
        ("ersRecoveryLevel", ctypes.c_int),
        ("ersPowerLevel",   ctypes.c_int),
        ("ersHeatCharging", ctypes.c_int),
        ("ersIsCharging",   ctypes.c_int),
        ("kersCurrentKJ",   ctypes.c_float),
        ("drsAvailable",    ctypes.c_int),
        ("drsEnabled",      ctypes.c_int),
        ("brakeTemp",       ctypes.c_float * 4),
        ("clutch",          ctypes.c_float),
        ("tyreTempI",       ctypes.c_float * 4),
        ("tyreTempM",       ctypes.c_float * 4),
        ("tyreTempO",       ctypes.c_float * 4),
        ("isAIControlled",  ctypes.c_int),
        ("tyreContactPoint", ctypes.c_float * 12),
        ("tyreContactNormal", ctypes.c_float * 12),
        ("tyreContactHeading", ctypes.c_float * 12),
        ("brakeBias",       ctypes.c_float),
        ("localVelocity",   ctypes.c_float * 3),
    ]

class ACGraphics(ctypes.Structure):
    """Graphics page - updated at ~30Hz"""
    _fields_ = [
        ("packetId",        ctypes.c_int),
        ("status",          ctypes.c_int),     # 0=OFF 1=REPLAY 2=LIVE 3=PAUSE
        ("session",         ctypes.c_int),
        ("currentTime",     ctypes.c_wchar * 15),
        ("lastTime",        ctypes.c_wchar * 15),
        ("bestTime",        ctypes.c_wchar * 15),
        ("split",           ctypes.c_wchar * 15),
        ("completedLaps",   ctypes.c_int),
        ("position",        ctypes.c_int),
        ("iCurrentTime",    ctypes.c_int),     # ms
        ("iLastTime",       ctypes.c_int),     # ms
        ("iBestTime",       ctypes.c_int),     # ms
        ("sessionTimeLeft", ctypes.c_float),
        ("distanceTraveled", ctypes.c_float),
        ("isInPit",         ctypes.c_int),
        ("currentSectorIndex", ctypes.c_int),
        ("lastSectorTime",  ctypes.c_int),
        ("numberOfLaps",    ctypes.c_int),
        ("tyreCompound",    ctypes.c_wchar * 33),
        ("replayTimeMultiplier", ctypes.c_float),
        ("normalizedCarPosition", ctypes.c_float),  # 0-1 spline position on track
        ("carCoordinates",  ctypes.c_float * 3),    # X, Y, Z world coords
        ("penaltyTime",     ctypes.c_float),
        ("flag",            ctypes.c_int),
        ("idealLineOn",     ctypes.c_int),
        ("isInPitLane",     ctypes.c_int),
        ("surfaceGrip",     ctypes.c_float),
        ("mandatoryPitDone", ctypes.c_int),
        ("windSpeed",       ctypes.c_float),
        ("windDirection",   ctypes.c_float),
        ("isSetupMenuVisible", ctypes.c_int),
        ("mainDisplayIndex", ctypes.c_int),
        ("secondaryDisplayIndex", ctypes.c_int),
        ("tc",              ctypes.c_int),
        ("tcCut",           ctypes.c_int),
        ("engineMap",       ctypes.c_int),
        ("abs",             ctypes.c_int),
        ("fuelXLap",        ctypes.c_float),
        ("rainLights",      ctypes.c_int),
        ("flashingLights",  ctypes.c_int),
        ("lightsStage",     ctypes.c_int),
        ("exhaustTemperature", ctypes.c_float),
        ("wiperLV",         ctypes.c_int),
        ("driverStintTotalTimeLeft", ctypes.c_int),
        ("driverStintTimeLeft", ctypes.c_int),
        ("rainTyres",       ctypes.c_int),
    ]

class ACStaticInfo(ctypes.Structure):
    """Static info - set once per session"""
    _fields_ = [
        ("smVersion",       ctypes.c_wchar * 15),
        ("acVersion",       ctypes.c_wchar * 15),
        ("numberOfSessions", ctypes.c_int),
        ("numCars",         ctypes.c_int),
        ("carModel",        ctypes.c_wchar * 33),
        ("track",           ctypes.c_wchar * 33),
        ("playerName",      ctypes.c_wchar * 33),
        ("playerSurname",   ctypes.c_wchar * 33),
        ("playerNick",      ctypes.c_wchar * 33),
        ("sectorCount",     ctypes.c_int),
        ("maxTorque",       ctypes.c_float),
        ("maxPower",        ctypes.c_float),
        ("maxRpm",          ctypes.c_int),
        ("maxFuel",         ctypes.c_float),
        ("suspensionMaxTravel", ctypes.c_float * 4),
        ("tyreRadius",      ctypes.c_float * 4),
        ("maxTurboBoost",   ctypes.c_float),
        ("deprecated1",     ctypes.c_float),
        ("deprecated2",     ctypes.c_float),
        ("penaltiesEnabled", ctypes.c_int),
        ("aidFuelRate",     ctypes.c_float),
        ("aidTireRate",     ctypes.c_float),
        ("aidMechanicalDamage", ctypes.c_float),
        ("aidAllowTyreBlankets", ctypes.c_int),
        ("aidStability",    ctypes.c_float),
        ("aidAutoClutch",   ctypes.c_int),
        ("aidAutoBlip",     ctypes.c_int),
        ("hasDRS",          ctypes.c_int),
        ("hasERS",          ctypes.c_int),
        ("hasKERS",         ctypes.c_int),
        ("kersMaxJ",        ctypes.c_float),
        ("engineBrakeSettingsCount", ctypes.c_int),
        ("ersPowerControllerCount", ctypes.c_int),
        ("trackSPlineLength", ctypes.c_float),  # track length in meters
        ("trackConfiguration", ctypes.c_wchar * 33),
        ("ersMaxJ",         ctypes.c_float),
        ("isTimedRace",     ctypes.c_int),
        ("hasExtraLap",     ctypes.c_int),
        ("carSkin",         ctypes.c_wchar * 33),
        ("reversedGridPositions", ctypes.c_int),
        ("pitWindowStart",  ctypes.c_int),
        ("pitWindowEnd",    ctypes.c_int),
    ]


# ─── Database Setup ────────────────────────────────────────────────────────────

def init_db(db_path: str = "ace_telemetry.db") -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at  TEXT NOT NULL,
            car         TEXT,
            track       TEXT,
            player      TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS laps (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id      INTEGER REFERENCES sessions(id),
            lap_number      INTEGER,
            lap_time_ms     INTEGER,
            created_at      TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS telemetry (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            lap_id          INTEGER REFERENCES laps(id),
            timestamp_ms    INTEGER,
            track_position  REAL,   -- 0.0 to 1.0 normalized
            pos_x           REAL,   -- world X
            pos_y           REAL,   -- world Y
            pos_z           REAL,   -- world Z
            speed_kmh       REAL,
            throttle        REAL,   -- 0 to 1
            brake           REAL,   -- 0 to 1
            steer_angle     REAL,   -- degrees
            gear            INTEGER,
            rpm             INTEGER,
            g_lat           REAL,   -- lateral G
            g_long          REAL,   -- longitudinal G
            abs_active      REAL,
            tc_active       REAL,
            brake_temp_fl   REAL,
            brake_temp_fr   REAL,
            brake_temp_rl   REAL,
            brake_temp_rr   REAL,
            tyre_temp_fl    REAL,
            tyre_temp_fr    REAL,
            tyre_temp_rl    REAL,
            tyre_temp_rr    REAL
        )
    """)

    # Index for fast lap queries
    c.execute("CREATE INDEX IF NOT EXISTS idx_tel_lap ON telemetry(lap_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_tel_pos ON telemetry(track_position)")

    conn.commit()
    return conn


# ─── Shared Memory Reader ──────────────────────────────────────────────────────

class ACESharedMemory:
    PHYSICS_PAGE  = "Local\\acpmf_physics"
    GRAPHICS_PAGE = "Local\\acpmf_graphics"
    STATIC_PAGE   = "Local\\acpmf_static"

    def __init__(self):
        self._physics_mm  = None
        self._graphics_mm = None
        self._static_mm   = None

    def connect(self) -> bool:
        try:
            self._physics_mm  = mmap.mmap(-1, ctypes.sizeof(ACPhysics),  self.PHYSICS_PAGE)
            self._graphics_mm = mmap.mmap(-1, ctypes.sizeof(ACGraphics), self.GRAPHICS_PAGE)
            self._static_mm   = mmap.mmap(-1, ctypes.sizeof(ACStaticInfo), self.STATIC_PAGE)
            return True
        except Exception as e:
            print(f"[ERROR] Shared memory connection failed: {e}")
            print("  → Make sure Assetto Corsa Evo is running!")
            return False

    def read_physics(self) -> ACPhysics:
        self._physics_mm.seek(0)
        return ACPhysics.from_buffer_copy(self._physics_mm.read(ctypes.sizeof(ACPhysics)))

    def read_graphics(self) -> ACGraphics:
        self._graphics_mm.seek(0)
        return ACGraphics.from_buffer_copy(self._graphics_mm.read(ctypes.sizeof(ACGraphics)))

    def read_static(self) -> ACStaticInfo:
        self._static_mm.seek(0)
        return ACStaticInfo.from_buffer_copy(self._static_mm.read(ctypes.sizeof(ACStaticInfo)))

    def close(self):
        for mm in [self._physics_mm, self._graphics_mm, self._static_mm]:
            if mm: mm.close()


# ─── Telemetry Collector ───────────────────────────────────────────────────────

class TelemetryCollector:
    SAMPLE_RATE_HZ = 25  # samples per second

    def __init__(self, db_path: str = "ace_telemetry.db"):
        self.db   = init_db(db_path)
        self.shm  = ACESharedMemory()
        self.session_id   = None
        self.current_lap  = None
        self.lap_samples  = []
        self.last_lap_count = 0
        self.last_packet_id = -1

    def start(self):
        print("🏎  ACE Telemetry Collector")
        print("   Connecting to shared memory...")

        if not self.shm.connect():
            return

        static = self.shm.read_static()
        print(f"   Car:   {static.carModel}")
        print(f"   Track: {static.track} ({static.trackSPlineLength:.0f}m)")
        print(f"   Track length: {static.trackSPlineLength:.1f}m")
        print("   ✓ Connected. Waiting for session...")

        self._create_session(static)

        interval = 1.0 / self.SAMPLE_RATE_HZ
        try:
            while True:
                t_start = time.perf_counter()
                self._tick()
                elapsed = time.perf_counter() - t_start
                time.sleep(max(0, interval - elapsed))
        except KeyboardInterrupt:
            print("\n   Stopping collector...")
            self._flush_lap()
            self.shm.close()

    def _create_session(self, static: ACStaticInfo):
        c = self.db.cursor()
        c.execute(
            "INSERT INTO sessions (created_at, car, track, player) VALUES (?, ?, ?, ?)",
            (datetime.now().isoformat(), static.carModel, static.track,
             f"{static.playerName} {static.playerSurname}")
        )
        self.db.commit()
        self.session_id = c.lastrowid
        print(f"   Session ID: {self.session_id}")

    def _tick(self):
        phys = self.shm.read_physics()
        gfx  = self.shm.read_graphics()

        # Skip if same packet or not in session
        if phys.packetId == self.last_packet_id:
            return
        self.last_packet_id = phys.packetId

        # Only collect when actively driving
        if gfx.status != 2:  # 2 = LIVE
            return

        # Detect new lap
        if gfx.completedLaps > self.last_lap_count:
            self._save_lap(gfx.iLastTime)
            self.last_lap_count = gfx.completedLaps

        # Start recording new lap if needed
        if self.current_lap is None:
            self._start_new_lap(gfx.completedLaps + 1)

        # Record sample
        sample = {
            "timestamp_ms":   gfx.iCurrentTime,
            "track_position": gfx.normalizedCarPosition,
            "pos_x": gfx.carCoordinates[0],
            "pos_y": gfx.carCoordinates[1],
            "pos_z": gfx.carCoordinates[2],
            "speed_kmh":   phys.speedKmh,
            "throttle":    phys.gas,
            "brake":       phys.brake,
            "steer_angle": phys.steerAngle,
            "gear":        phys.gear,
            "rpm":         phys.rpms,
            "g_lat":       phys.accG[0],
            "g_long":      phys.accG[2],
            "abs_active":  phys.abs,
            "tc_active":   phys.tc,
            "brake_temp_fl": phys.brakeTemp[0],
            "brake_temp_fr": phys.brakeTemp[1],
            "brake_temp_rl": phys.brakeTemp[2],
            "brake_temp_rr": phys.brakeTemp[3],
            "tyre_temp_fl": phys.tyreCoreTemperature[0],
            "tyre_temp_fr": phys.tyreCoreTemperature[1],
            "tyre_temp_rl": phys.tyreCoreTemperature[2],
            "tyre_temp_rr": phys.tyreCoreTemperature[3],
        }
        self.lap_samples.append(sample)

    def _start_new_lap(self, lap_number: int):
        c = self.db.cursor()
        c.execute(
            "INSERT INTO laps (session_id, lap_number, created_at) VALUES (?, ?, ?)",
            (self.session_id, lap_number, datetime.now().isoformat())
        )
        self.db.commit()
        self.current_lap = c.lastrowid
        self.lap_samples = []
        print(f"   🔄 Lap {lap_number} started")

    def _save_lap(self, lap_time_ms: int):
        if not self.current_lap or not self.lap_samples:
            return

        # Update lap time
        c = self.db.cursor()
        c.execute("UPDATE laps SET lap_time_ms=? WHERE id=?", (lap_time_ms, self.current_lap))

        # Bulk insert telemetry
        rows = [(self.current_lap,) + tuple(s.values()) for s in self.lap_samples]
        c.executemany(
            """INSERT INTO telemetry
               (lap_id, timestamp_ms, track_position, pos_x, pos_y, pos_z,
                speed_kmh, throttle, brake, steer_angle, gear, rpm,
                g_lat, g_long, abs_active, tc_active,
                brake_temp_fl, brake_temp_fr, brake_temp_rl, brake_temp_rr,
                tyre_temp_fl, tyre_temp_fr, tyre_temp_rl, tyre_temp_rr)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            rows
        )
        self.db.commit()

        mins  = lap_time_ms // 60000
        secs  = (lap_time_ms % 60000) / 1000
        print(f"   ✅ Lap saved: {mins}:{secs:06.3f} ({len(self.lap_samples)} samples)")

        self.current_lap = None
        self.lap_samples = []

    def _flush_lap(self):
        """Save incomplete lap on exit"""
        if self.current_lap and self.lap_samples:
            self._save_lap(0)


# ─── Export to JSON for dashboard ─────────────────────────────────────────────

def export_lap_to_json(db_path: str, lap_id: int, out_path: str = None):
    """Export a lap's telemetry to JSON for use in the dashboard"""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    lap = c.execute("SELECT * FROM laps WHERE id=?", (lap_id,)).fetchone()
    if not lap:
        print(f"Lap {lap_id} not found")
        return

    samples = c.execute(
        "SELECT * FROM telemetry WHERE lap_id=? ORDER BY timestamp_ms",
        (lap_id,)
    ).fetchall()

    data = {
        "lap": dict(lap),
        "samples": [dict(s) for s in samples]
    }

    out = out_path or f"lap_{lap_id}.json"
    with open(out, "w") as f:
        json.dump(data, f)

    print(f"Exported {len(samples)} samples to {out}")
    conn.close()
    return data


# ─── Entry Point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "export":
        # Usage: python ace_telemetry_collector.py export <lap_id>
        lap_id = int(sys.argv[2]) if len(sys.argv) > 2 else 1
        export_lap_to_json("ace_telemetry.db", lap_id)
    else:
        collector = TelemetryCollector()
        collector.start()
