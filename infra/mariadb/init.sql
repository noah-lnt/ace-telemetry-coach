-- ─────────────────────────────────────────────────────────────────────────────
-- ACE Telemetry Coach — MariaDB schema (executed once on container init)
-- ─────────────────────────────────────────────────────────────────────────────

CREATE DATABASE IF NOT EXISTS ace_telemetry
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE ace_telemetry;

-- ── Sessions ────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS sessions (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  created_at    DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  ended_at      DATETIME(3) NULL,
  car           VARCHAR(128) NOT NULL,
  track         VARCHAR(128) NOT NULL,
  track_length  FLOAT NULL,
  player        VARCHAR(128) NULL,
  notes         TEXT NULL,
  INDEX idx_sessions_track (track),
  INDEX idx_sessions_car   (car),
  INDEX idx_sessions_date  (created_at)
) ENGINE=InnoDB;

-- ── Laps ────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS laps (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  session_id    INT UNSIGNED NOT NULL,
  lap_number    INT NOT NULL,
  lap_time_ms   INT UNSIGNED NULL,
  is_valid      BOOLEAN NOT NULL DEFAULT TRUE,
  is_outlap     BOOLEAN NOT NULL DEFAULT FALSE,
  fuel_used     FLOAT NULL,
  created_at    DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),

  CONSTRAINT fk_laps_session
    FOREIGN KEY (session_id) REFERENCES sessions(id)
    ON DELETE CASCADE,

  INDEX idx_laps_session (session_id),
  INDEX idx_laps_time    (lap_time_ms)
) ENGINE=InnoDB;

-- ── Telemetry samples ───────────────────────────────────────────────────────
-- ~2500 rows per lap at 25 Hz. Keep narrow + indexed for fast lap reads.
CREATE TABLE IF NOT EXISTS telemetry (
  id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  lap_id          INT UNSIGNED NOT NULL,
  timestamp_ms    INT UNSIGNED NOT NULL,
  track_position  FLOAT NOT NULL,   -- 0.0 to 1.0 normalized spline

  pos_x           FLOAT NULL,
  pos_y           FLOAT NULL,
  pos_z           FLOAT NULL,

  speed_kmh       FLOAT NOT NULL,
  throttle        FLOAT NOT NULL,   -- 0..1
  brake           FLOAT NOT NULL,   -- 0..1
  clutch          FLOAT NULL,
  steer_angle     FLOAT NULL,       -- degrees
  gear            TINYINT NULL,
  rpm             SMALLINT UNSIGNED NULL,

  g_lat           FLOAT NULL,
  g_long          FLOAT NULL,
  g_vert          FLOAT NULL,

  abs_active      FLOAT NULL,
  tc_active       FLOAT NULL,

  brake_temp_fl   FLOAT NULL,
  brake_temp_fr   FLOAT NULL,
  brake_temp_rl   FLOAT NULL,
  brake_temp_rr   FLOAT NULL,

  tyre_temp_fl    FLOAT NULL,
  tyre_temp_fr    FLOAT NULL,
  tyre_temp_rl    FLOAT NULL,
  tyre_temp_rr    FLOAT NULL,

  CONSTRAINT fk_telemetry_lap
    FOREIGN KEY (lap_id) REFERENCES laps(id)
    ON DELETE CASCADE,

  INDEX idx_telemetry_lap     (lap_id),
  INDEX idx_telemetry_lap_pos (lap_id, track_position)
) ENGINE=InnoDB;

-- ── AI analyses (cached lap analyses) ───────────────────────────────────────
CREATE TABLE IF NOT EXISTS ai_analyses (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  lap_id        INT UNSIGNED NOT NULL,
  model         VARCHAR(64) NOT NULL,
  system_prompt TEXT NOT NULL,
  user_prompt   MEDIUMTEXT NOT NULL,
  response      MEDIUMTEXT NOT NULL,
  duration_ms   INT UNSIGNED NULL,
  created_at    DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),

  CONSTRAINT fk_analyses_lap
    FOREIGN KEY (lap_id) REFERENCES laps(id)
    ON DELETE CASCADE,

  INDEX idx_analyses_lap (lap_id, created_at)
) ENGINE=InnoDB;

-- ── App settings (key/value store, managed from dashboard) ──────────────────
CREATE TABLE IF NOT EXISTS settings (
  setting_key   VARCHAR(64) PRIMARY KEY,
  value         TEXT NOT NULL,
  updated_at    DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3)
) ENGINE=InnoDB;

-- Default settings (idempotent)
INSERT IGNORE INTO settings (setting_key, value) VALUES
  ('ai_model',           'qwen3:32b'),
  ('ai_system_prompt',   'Tu es un coach de pilotage expert sur simulateur de course (Assetto Corsa Evo). Tu analyses la télémétrie d''un tour et fournis des conseils précis et actionnables. Style: direct, technique, comme un ingénieur de course pro. Réponds toujours en français.'),
  ('collector_sample_rate_hz', '25'),
  ('corner_speed_threshold_kmh', '160');
