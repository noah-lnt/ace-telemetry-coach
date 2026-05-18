// Wire types — kept in sync with apps/api/src/ace_api/schemas.py
// If you change one, change the other.

export interface SessionOut {
  id: number;
  created_at: string;
  ended_at: string | null;
  car: string;
  track: string;
  track_length: number | null;
  player: string | null;
  notes: string | null;
  lap_count: number;
  best_lap_time_ms: number | null;
}

export interface LapOut {
  id: number;
  session_id: number;
  lap_number: number;
  lap_time_ms: number | null;
  is_valid: boolean;
  is_outlap: boolean;
  fuel_used: number | null;
  created_at: string;
  sample_count: number;
}

export interface LapWithSession extends LapOut {
  car: string | null;
  track: string | null;
}

export interface TelemetrySample {
  track_position: number;
  timestamp_ms: number;
  pos_x: number | null;
  pos_y: number | null;
  pos_z: number | null;
  speed_kmh: number;
  throttle: number;
  brake: number;
  clutch: number | null;
  steer_angle: number | null;
  gear: number | null;
  rpm: number | null;
  g_lat: number | null;
  g_long: number | null;
  g_vert: number | null;
  abs_active: number | null;
  tc_active: number | null;
  brake_temp_fl: number | null;
  brake_temp_fr: number | null;
  brake_temp_rl: number | null;
  brake_temp_rr: number | null;
  tyre_temp_fl: number | null;
  tyre_temp_fr: number | null;
  tyre_temp_rl: number | null;
  tyre_temp_rr: number | null;
}

export interface Corner {
  number: number;
  apex_pos: number;
  apex_speed_kmh: number;
  entry_speed_kmh: number;
  exit_speed_kmh: number;
  brake_start_pos: number;
  braking_dist_pct: number;
  max_brake_pct: number;
  min_lat_g: number;
  abs_events: number;
  tc_events: number;
  avg_apex_steer_deg: number;
}

export interface BestLapRef {
  lap_id: number;
  lap_time_ms: number;
  lap_time: string;
}

export interface DeltaVsBest {
  delta_ms: number;
  delta_seconds_pretty: string;
}

export interface LapSummary {
  car: string;
  track: string;
  track_length_m: number | null;
  lap_number: number;
  lap_time: string;
  lap_time_ms: number | null;
  is_valid: boolean;
  stats: Record<string, number | string | null>;
  corners: Corner[];
  best_lap: BestLapRef | null;
  delta_vs_best: DeltaVsBest | null;
}

export interface LapCompareEntry {
  lap_id: number;
  lap_number: number;
  lap_time_ms: number | null;
  car: string | null;
  track: string | null;
  samples: TelemetrySample[];
}

export interface CollectorStatus {
  running: boolean;
  pid: number | null;
  started_at: string | null;
  last_tick_at: string | null;
  stale: boolean;
  connected: boolean;
  ace_status: number;
  ace_status_label: string;
  car: string;
  track: string;
  session_id: number | null;
  current_lap_id: number | null;
  current_lap_number: number;
  samples_in_current_lap: number;
  last_completed_lap_time_ms: number | null;
  last_error: string;
  sample_rate_hz: number;
}

export interface CollectorStartResponse {
  ok: boolean;
  pid: number | null;
  message: string;
}

export interface OllamaModel {
  name: string;
  size_bytes: number | null;
  modified_at: string | null;
  parameter_size: string | null;
  quantization: string | null;
}

export interface AIStatus {
  reachable: boolean;
  base_url: string;
  default_model: string;
  models: OllamaModel[];
  error: string | null;
}

export interface AnalysisOut {
  id: number;
  lap_id: number;
  model: string;
  response: string;
  duration_ms: number | null;
  created_at: string;
}

export interface ChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
}

export interface ChatResponse {
  response: string;
  duration_ms: number;
  model: string;
}

export interface HealthOut {
  api: string;
  database: string;
  collector: string;
  ollama: string;
}
