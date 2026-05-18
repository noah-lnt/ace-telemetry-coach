import { useState, useCallback, useRef, useEffect } from "react";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, ScatterChart, Scatter, ReferenceLine, Legend
} from "recharts";

// ─── Palette ──────────────────────────────────────────────────────────────────
const C = {
  bg:       "#0a0a0f",
  surface:  "#111118",
  panel:    "#16161f",
  border:   "#1e1e2e",
  accent:   "#e8ff3a",       // Racing yellow-green
  red:      "#ff3a3a",
  blue:     "#3af0ff",
  orange:   "#ff8c3a",
  text:     "#e8e8f0",
  muted:    "#5a5a7a",
  success:  "#3affa0",
};

// ─── Demo telemetry generator (simulates a lap on a 4-corner track) ───────────
function generateDemoLap(n = 400) {
  const samples = [];
  for (let i = 0; i < n; i++) {
    const pos = i / n;
    // Simulate 4 corners at roughly 0.15, 0.35, 0.60, 0.82
    const corners = [
      { apex: 0.15, brake_start: 0.11, accel: 0.18, min_speed: 65,  entry_speed: 145 },
      { apex: 0.35, brake_start: 0.31, accel: 0.38, min_speed: 90,  entry_speed: 170 },
      { apex: 0.60, brake_start: 0.56, accel: 0.63, min_speed: 105, entry_speed: 160 },
      { apex: 0.82, brake_start: 0.78, accel: 0.85, min_speed: 75,  entry_speed: 155 },
    ];

    let speed = 200, brake = 0, throttle = 1, gear = 6;
    let inBrakingZone = false, inCorner = false;

    for (const c of corners) {
      const dist_to_brake = pos - c.brake_start;
      const dist_to_apex  = pos - c.apex;
      const dist_to_accel = pos - c.accel;

      if (dist_to_brake >= 0 && dist_to_brake < (c.apex - c.brake_start)) {
        // Braking zone
        const t = dist_to_brake / (c.apex - c.brake_start);
        speed   = c.entry_speed - (c.entry_speed - c.min_speed) * t;
        brake   = Math.max(0, 0.9 * (1 - t * 1.2));
        throttle = 0;
        gear    = Math.max(2, Math.round(speed / 40));
        inBrakingZone = true;
      } else if (dist_to_apex >= 0 && dist_to_apex < (c.accel - c.apex)) {
        // Rotation
        const t = dist_to_apex / (c.accel - c.apex);
        speed   = c.min_speed + (c.entry_speed * 0.7 - c.min_speed) * t;
        brake   = 0;
        throttle = t * 0.5;
        inCorner = true;
      } else if (dist_to_accel >= 0 && dist_to_accel < 0.12) {
        // Acceleration
        const t = dist_to_accel / 0.12;
        speed   = c.entry_speed * 0.7 + (220 - c.entry_speed * 0.7) * t;
        throttle = 0.5 + 0.5 * t;
        brake   = 0;
        gear    = Math.min(6, Math.round(speed / 35));
        inCorner = true;
      }
    }

    if (!inBrakingZone && !inCorner) {
      speed    = 185 + Math.sin(pos * Math.PI * 8) * 20;
      throttle = 0.95 + Math.random() * 0.05;
      brake    = 0;
      gear     = 6;
    }

    const noise = () => (Math.random() - 0.5) * 4;
    samples.push({
      track_position: parseFloat(pos.toFixed(4)),
      speed_kmh:   Math.max(40, speed + noise()),
      throttle:    Math.min(1, Math.max(0, throttle + (Math.random() - 0.5) * 0.05)),
      brake:       Math.min(1, Math.max(0, brake   + (Math.random() - 0.5) * 0.05)),
      steer_angle: Math.sin(pos * Math.PI * 12) * 30 + noise(),
      gear,
      g_lat:   Math.sin(pos * Math.PI * 9) * 2.5 + noise() * 0.2,
      g_long:  -brake * 3 + throttle * 1.2 + noise() * 0.2,
      tyre_temp_fl: 85 + Math.sin(pos * 15) * 10,
      tyre_temp_fr: 88 + Math.sin(pos * 15 + 0.5) * 10,
    });
  }
  return samples;
}

const DEMO_LAP = {
  lap: { id: 1, lap_number: 3, lap_time_ms: 92340, session_id: 1 },
  samples: generateDemoLap(400),
  car:   "Ferrari 296 GT3",
  track: "Monza",
};

// ─── AI Analysis via Claude API ───────────────────────────────────────────────
async function analyzeWithClaude(lapData, userQuestion) {
  // Build a compact summary of the lap for the AI
  const samples = lapData.samples;
  const n = samples.length;

  // Detect corners (local minima of speed)
  const corners = [];
  for (let i = 5; i < n - 5; i++) {
    const s = samples[i];
    const before = samples.slice(i - 5, i).map(x => x.speed_kmh);
    const after  = samples.slice(i + 1, i + 6).map(x => x.speed_kmh);
    const isMinima = s.speed_kmh < Math.min(...before) && s.speed_kmh < Math.min(...after);
    if (isMinima && s.speed_kmh < 160) {
      // Find brake point
      let bp = i;
      while (bp > 0 && samples[bp - 1].brake > 0.05) bp--;

      corners.push({
        apex_pos:      parseFloat(s.track_position.toFixed(3)),
        apex_speed:    Math.round(s.speed_kmh),
        brake_start:   parseFloat(samples[bp].track_position.toFixed(3)),
        entry_speed:   Math.round(samples[bp].speed_kmh),
        braking_dist:  parseFloat((s.track_position - samples[bp].track_position).toFixed(3)),
        max_brake_pct: Math.round(Math.max(...samples.slice(bp, i + 1).map(x => x.brake)) * 100),
        min_lat_g:     parseFloat(Math.min(...samples.slice(bp, i + 1).map(x => x.g_lat)).toFixed(2)),
        abs_events:    samples.slice(bp, i + 1).filter(x => x.abs_active > 0.1).length,
        tc_events:     samples.slice(i, i + 20).filter(x => x.tc_active > 0.1).length,
      });
    }
  }

  // Lap summary stats
  const avgSpeed   = (samples.reduce((s, x) => s + x.speed_kmh, 0) / n).toFixed(1);
  const maxSpeed   = Math.round(Math.max(...samples.map(x => x.speed_kmh)));
  const brakingPct = (samples.filter(x => x.brake > 0.05).length / n * 100).toFixed(1);
  const fullThrottlePct = (samples.filter(x => x.throttle > 0.9).length / n * 100).toFixed(1);

  const lapMs   = lapData.lap.lap_time_ms;
  const lapTime = `${Math.floor(lapMs / 60000)}:${((lapMs % 60000) / 1000).toFixed(3).padStart(6, "0")}`;

  const summary = {
    car:   lapData.car,
    track: lapData.track,
    lap_time: lapTime,
    lap_number: lapData.lap.lap_number,
    stats: { avgSpeed, maxSpeed, brakingPct, fullThrottlePct },
    corners: corners.slice(0, 8), // max 8 corners
  };

  const systemPrompt = `Tu es un coach de pilotage expert sur simulateur de course (Assetto Corsa Evo).
Tu analyses la télémétrie d'un tour et fournis des conseils précis et actionnables.
Ton style: direct, technique, comme un ingénieur de course pro.
Formate tes réponses avec des sections claires. Utilise des emojis sparingly pour les sections.
Réponds TOUJOURS en français. Sois très spécifique aux données reçues.`;

  const userMsg = userQuestion
    ? `Télémétrie du tour:\n${JSON.stringify(summary, null, 2)}\n\nQuestion du pilote: ${userQuestion}`
    : `Analyse complète de ce tour:\n${JSON.stringify(summary, null, 2)}\n\nFais une analyse détaillée corner par corner, identifie les 3 points de gain principaux et donne des conseils précis pour améliorer le chrono.`;

  const response = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      model: "claude-sonnet-4-20250514",
      max_tokens: 1000,
      system: systemPrompt,
      messages: [{ role: "user", content: userMsg }],
    }),
  });

  const data = await response.json();
  if (data.error) throw new Error(data.error.message);
  return data.content[0].text;
}

// ─── Chart tooltip ────────────────────────────────────────────────────────────
const CustomTooltip = ({ active, payload }) => {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <div style={{
      background: C.panel, border: `1px solid ${C.border}`,
      padding: "8px 12px", borderRadius: 6, fontSize: 11,
      fontFamily: "monospace", color: C.text,
    }}>
      <div style={{ color: C.muted }}>POS {(d.track_position * 100).toFixed(1)}%</div>
      <div style={{ color: C.blue   }}>SPD {d.speed_kmh?.toFixed(0)} km/h</div>
      <div style={{ color: C.red    }}>BRK {(d.brake * 100).toFixed(0)}%</div>
      <div style={{ color: C.success}}>THR {(d.throttle * 100).toFixed(0)}%</div>
    </div>
  );
};

// ─── Corner card ──────────────────────────────────────────────────────────────
function CornerCard({ number, apex_pos, apex_speed, entry_speed, max_brake_pct, braking_dist }) {
  const quality = apex_speed > 100 ? "good" : apex_speed > 80 ? "ok" : "slow";
  const col = quality === "good" ? C.success : quality === "ok" ? C.orange : C.red;
  return (
    <div style={{
      background: C.panel, border: `1px solid ${C.border}`,
      borderLeft: `3px solid ${col}`,
      borderRadius: 8, padding: "12px 14px",
      display: "grid", gridTemplateColumns: "1fr 1fr",
      gap: 4, fontSize: 12,
    }}>
      <div style={{ gridColumn: "span 2", display: "flex", justifyContent: "space-between", marginBottom: 6 }}>
        <span style={{ color: C.accent, fontWeight: 700, fontFamily: "monospace" }}>VIRAGE {number}</span>
        <span style={{ color: C.muted, fontSize: 10 }}>@{(apex_pos * 100).toFixed(1)}%</span>
      </div>
      <div>
        <div style={{ color: C.muted, fontSize: 10 }}>VITESSE APEX</div>
        <div style={{ color: col, fontSize: 16, fontWeight: 700, fontFamily: "monospace" }}>{apex_speed} <span style={{ fontSize: 10 }}>km/h</span></div>
      </div>
      <div>
        <div style={{ color: C.muted, fontSize: 10 }}>ENTRÉE</div>
        <div style={{ color: C.text, fontSize: 16, fontWeight: 700, fontFamily: "monospace" }}>{entry_speed} <span style={{ fontSize: 10 }}>km/h</span></div>
      </div>
      <div>
        <div style={{ color: C.muted, fontSize: 10 }}>FREINAGE MAX</div>
        <div style={{ color: C.red, fontSize: 13, fontWeight: 600, fontFamily: "monospace" }}>{max_brake_pct}%</div>
      </div>
      <div>
        <div style={{ color: C.muted, fontSize: 10 }}>DIST FREINAGE</div>
        <div style={{ color: C.text, fontSize: 13, fontFamily: "monospace" }}>{(braking_dist * 100).toFixed(1)}%</div>
      </div>
    </div>
  );
}

// ─── Main Dashboard ───────────────────────────────────────────────────────────
export default function ACECoachDashboard() {
  const [lapData,   setLapData]   = useState(null);
  const [analysis,  setAnalysis]  = useState("");
  const [loading,   setLoading]   = useState(false);
  const [question,  setQuestion]  = useState("");
  const [chatHistory, setChatHistory] = useState([]);
  const [activeTab, setActiveTab] = useState("traces");
  const fileRef = useRef();

  // Auto-load demo
  useEffect(() => { setLapData(DEMO_LAP); }, []);

  // ── Detect corners from lap samples ──
  const corners = useCallback((samples) => {
    if (!samples) return [];
    const result = [];
    const n = samples.length;
    for (let i = 5; i < n - 5; i++) {
      const s = samples[i];
      const before = samples.slice(i - 5, i).map(x => x.speed_kmh);
      const after  = samples.slice(i + 1, i + 6).map(x => x.speed_kmh);
      if (s.speed_kmh < Math.min(...before) && s.speed_kmh < Math.min(...after) && s.speed_kmh < 160) {
        let bp = i;
        while (bp > 0 && samples[bp - 1].brake > 0.05) bp--;
        result.push({
          number:      result.length + 1,
          apex_pos:    parseFloat(s.track_position.toFixed(3)),
          apex_speed:  Math.round(s.speed_kmh),
          entry_speed: Math.round(samples[bp].speed_kmh),
          braking_dist: parseFloat((s.track_position - samples[bp].track_position).toFixed(3)),
          max_brake_pct: Math.round(Math.max(...samples.slice(bp, i + 1).map(x => x.brake)) * 100),
        });
      }
    }
    return result;
  }, []);

  // ── Load JSON file ──
  const handleFile = useCallback(e => {
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = ev => {
      try {
        const data = JSON.parse(ev.target.result);
        setLapData({ ...data, car: "Votre voiture", track: "Votre circuit" });
        setChatHistory([]);
        setAnalysis("");
      } catch { alert("Fichier JSON invalide"); }
    };
    reader.readAsText(file);
  }, []);

  // ── Auto analyse ──
  const runAnalysis = useCallback(async () => {
    if (!lapData) return;
    setLoading(true);
    try {
      const result = await analyzeWithClaude(lapData, null);
      setAnalysis(result);
      setChatHistory([{ role: "assistant", content: result }]);
    } catch (err) {
      setAnalysis(`Erreur: ${err.message}`);
    } finally { setLoading(false); }
  }, [lapData]);

  // ── Chat ──
  const sendQuestion = useCallback(async () => {
    if (!question.trim() || !lapData) return;
    const q = question.trim();
    setQuestion("");
    setLoading(true);
    const newHistory = [...chatHistory, { role: "user", content: q }];
    setChatHistory(newHistory);
    try {
      const result = await analyzeWithClaude(lapData, q);
      setChatHistory([...newHistory, { role: "assistant", content: result }]);
    } catch (err) {
      setChatHistory([...newHistory, { role: "assistant", content: `Erreur: ${err.message}` }]);
    } finally { setLoading(false); }
  }, [question, lapData, chatHistory]);

  const samples = lapData?.samples || [];
  const detected = corners(samples);

  // Stats
  const avgSpeed = samples.length
    ? (samples.reduce((s, x) => s + x.speed_kmh, 0) / samples.length).toFixed(1)
    : "--";
  const maxSpeed = samples.length
    ? Math.round(Math.max(...samples.map(x => x.speed_kmh)))
    : "--";
  const lapMs   = lapData?.lap?.lap_time_ms;
  const lapTime = lapMs
    ? `${Math.floor(lapMs / 60000)}:${((lapMs % 60000) / 1000).toFixed(3).padStart(6, "0")}`
    : "--";

  // Downsample for charts
  const chartData = samples.filter((_, i) => i % 2 === 0);

  return (
    <div style={{
      fontFamily: "'JetBrains Mono', 'Courier New', monospace",
      background: C.bg, color: C.text,
      minHeight: "100vh", padding: "0",
    }}>
      {/* ── Header ── */}
      <div style={{
        background: C.surface,
        borderBottom: `1px solid ${C.border}`,
        padding: "0 24px",
        display: "flex", alignItems: "center", justifyContent: "space-between",
        height: 52,
      }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <div style={{
            width: 28, height: 28, background: C.accent,
            borderRadius: 4, display: "flex", alignItems: "center", justifyContent: "center",
            fontSize: 14, fontWeight: 900, color: C.bg,
          }}>▶</div>
          <div>
            <span style={{ color: C.accent, fontWeight: 700, fontSize: 13, letterSpacing: 2 }}>ACE COACH</span>
            <span style={{ color: C.muted, fontSize: 11, marginLeft: 8 }}>AI TELEMETRY ANALYSIS</span>
          </div>
        </div>
        <div style={{ display: "flex", gap: 16, alignItems: "center" }}>
          {lapData && (
            <div style={{ textAlign: "right" }}>
              <div style={{ color: C.muted, fontSize: 10 }}>{lapData.car} · {lapData.track} · LAP {lapData.lap?.lap_number}</div>
              <div style={{ color: C.accent, fontSize: 16, fontWeight: 700 }}>{lapTime}</div>
            </div>
          )}
          <button
            onClick={() => fileRef.current.click()}
            style={{
              background: "transparent", border: `1px solid ${C.border}`,
              color: C.text, padding: "6px 12px", borderRadius: 6,
              fontSize: 11, cursor: "pointer", letterSpacing: 1,
            }}
          >CHARGER JSON</button>
          <input ref={fileRef} type="file" accept=".json" style={{ display: "none" }} onChange={handleFile} />
        </div>
      </div>

      <div style={{ padding: "20px 24px", display: "flex", flexDirection: "column", gap: 20 }}>

        {/* ── KPI row ── */}
        <div style={{ display: "grid", gridTemplateColumns: "repeat(5, 1fr)", gap: 12 }}>
          {[
            { label: "CHRONO",     value: lapTime,                    color: C.accent },
            { label: "VIT. MAX",   value: `${maxSpeed} km/h`,         color: C.blue   },
            { label: "VIT. MOY",   value: `${avgSpeed} km/h`,         color: C.text   },
            { label: "VIRAGES",    value: detected.length,            color: C.orange },
            { label: "DONNÉES",    value: `${samples.length} pts`,    color: C.muted  },
          ].map(({ label, value, color }) => (
            <div key={label} style={{
              background: C.panel, border: `1px solid ${C.border}`,
              borderRadius: 8, padding: "12px 16px",
            }}>
              <div style={{ color: C.muted, fontSize: 10, letterSpacing: 1.5, marginBottom: 4 }}>{label}</div>
              <div style={{ color, fontSize: 18, fontWeight: 700 }}>{value}</div>
            </div>
          ))}
        </div>

        {/* ── Main content ── */}
        <div style={{ display: "grid", gridTemplateColumns: "1fr 360px", gap: 20 }}>

          {/* Left: charts + corners */}
          <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>

            {/* Tabs */}
            <div style={{ display: "flex", gap: 2 }}>
              {["traces", "corners"].map(tab => (
                <button key={tab} onClick={() => setActiveTab(tab)} style={{
                  background: activeTab === tab ? C.accent : "transparent",
                  color: activeTab === tab ? C.bg : C.muted,
                  border: "none", padding: "6px 16px", borderRadius: 6,
                  fontSize: 11, fontWeight: 700, cursor: "pointer", letterSpacing: 1.5,
                  textTransform: "uppercase",
                }}>
                  {tab}
                </button>
              ))}
            </div>

            {activeTab === "traces" && (
              <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                {/* Speed + Brake/Throttle chart */}
                <div style={{
                  background: C.panel, border: `1px solid ${C.border}`,
                  borderRadius: 10, padding: "16px 12px 8px",
                }}>
                  <div style={{ color: C.muted, fontSize: 10, letterSpacing: 1.5, marginBottom: 10, paddingLeft: 8 }}>
                    VITESSE — FREINAGE — ACCÉLÉRATEUR
                  </div>
                  <ResponsiveContainer width="100%" height={220}>
                    <LineChart data={chartData} margin={{ top: 0, right: 8, bottom: 0, left: 0 }}>
                      <CartesianGrid strokeDasharray="2 4" stroke={C.border} />
                      <XAxis
                        dataKey="track_position"
                        tickFormatter={v => `${(v * 100).toFixed(0)}%`}
                        tick={{ fill: C.muted, fontSize: 10 }} stroke={C.border}
                      />
                      <YAxis yAxisId="speed" domain={[0, 250]}
                        tick={{ fill: C.muted, fontSize: 10 }} stroke={C.border} />
                      <YAxis yAxisId="pct" orientation="right" domain={[0, 1]}
                        tickFormatter={v => `${(v * 100).toFixed(0)}%`}
                        tick={{ fill: C.muted, fontSize: 10 }} stroke={C.border} />
                      <Tooltip content={<CustomTooltip />} />
                      <Legend wrapperStyle={{ fontSize: 10, color: C.muted }} />
                      <Line yAxisId="speed" type="monotone" dataKey="speed_kmh" name="Vitesse (km/h)"
                        stroke={C.blue} dot={false} strokeWidth={2} />
                      <Line yAxisId="pct" type="monotone" dataKey="throttle" name="Accélérateur"
                        stroke={C.success} dot={false} strokeWidth={1.5} />
                      <Line yAxisId="pct" type="monotone" dataKey="brake" name="Frein"
                        stroke={C.red} dot={false} strokeWidth={1.5} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>

                {/* G-force chart */}
                <div style={{
                  background: C.panel, border: `1px solid ${C.border}`,
                  borderRadius: 10, padding: "16px 12px 8px",
                }}>
                  <div style={{ color: C.muted, fontSize: 10, letterSpacing: 1.5, marginBottom: 10, paddingLeft: 8 }}>
                    FORCES G (LATÉRAL / LONGITUDINAL)
                  </div>
                  <ResponsiveContainer width="100%" height={130}>
                    <LineChart data={chartData} margin={{ top: 0, right: 8, bottom: 0, left: 0 }}>
                      <CartesianGrid strokeDasharray="2 4" stroke={C.border} />
                      <XAxis
                        dataKey="track_position"
                        tickFormatter={v => `${(v * 100).toFixed(0)}%`}
                        tick={{ fill: C.muted, fontSize: 10 }} stroke={C.border}
                      />
                      <YAxis domain={[-4, 4]} tick={{ fill: C.muted, fontSize: 10 }} stroke={C.border} />
                      <ReferenceLine y={0} stroke={C.border} />
                      <Tooltip contentStyle={{ background: C.panel, border: `1px solid ${C.border}`, fontSize: 11 }} />
                      <Line type="monotone" dataKey="g_lat"  name="G Latéral"      stroke={C.orange} dot={false} strokeWidth={1.5} />
                      <Line type="monotone" dataKey="g_long" name="G Longitudinal"  stroke={C.accent} dot={false} strokeWidth={1.5} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}

            {activeTab === "corners" && (
              <div style={{
                display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 10,
              }}>
                {detected.map(c => <CornerCard key={c.number} {...c} />)}
                {detected.length === 0 && (
                  <div style={{ gridColumn: "span 2", color: C.muted, textAlign: "center", padding: 40 }}>
                    Aucun virage détecté
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Right: AI Chat */}
          <div style={{
            background: C.panel, border: `1px solid ${C.border}`,
            borderRadius: 10, display: "flex", flexDirection: "column",
            height: 540,
          }}>
            <div style={{
              padding: "14px 16px",
              borderBottom: `1px solid ${C.border}`,
              display: "flex", justifyContent: "space-between", alignItems: "center",
            }}>
              <div>
                <div style={{ color: C.accent, fontSize: 12, fontWeight: 700, letterSpacing: 1.5 }}>IA COACH</div>
                <div style={{ color: C.muted, fontSize: 10 }}>Powered by Claude</div>
              </div>
              <button onClick={runAnalysis} disabled={loading || !lapData} style={{
                background: loading ? C.border : C.accent,
                color: C.bg, border: "none", padding: "6px 14px",
                borderRadius: 6, fontSize: 11, fontWeight: 700, cursor: "pointer",
                letterSpacing: 1, opacity: loading ? 0.6 : 1,
              }}>
                {loading ? "..." : "ANALYSER"}
              </button>
            </div>

            {/* Chat messages */}
            <div style={{
              flex: 1, overflowY: "auto", padding: 12,
              display: "flex", flexDirection: "column", gap: 10,
            }}>
              {chatHistory.length === 0 && (
                <div style={{ color: C.muted, fontSize: 12, textAlign: "center", marginTop: 20 }}>
                  Clique sur ANALYSER pour une analyse complète du tour,<br />
                  ou pose une question directement.
                </div>
              )}
              {chatHistory.map((msg, i) => (
                <div key={i} style={{
                  background: msg.role === "user" ? C.surface : "transparent",
                  border: msg.role === "user" ? `1px solid ${C.border}` : "none",
                  borderRadius: 8, padding: msg.role === "user" ? "8px 12px" : "0",
                  alignSelf: msg.role === "user" ? "flex-end" : "flex-start",
                  maxWidth: "100%",
                }}>
                  {msg.role === "assistant" && (
                    <div style={{ color: C.accent, fontSize: 9, letterSpacing: 1.5, marginBottom: 6 }}>
                      ◆ COACH IA
                    </div>
                  )}
                  <div style={{
                    fontSize: 12, lineHeight: 1.6, color: C.text,
                    whiteSpace: "pre-wrap",
                  }}>
                    {msg.content}
                  </div>
                </div>
              ))}
              {loading && (
                <div style={{ color: C.muted, fontSize: 11 }}>
                  <span style={{ color: C.accent }}>◆</span> Analyse en cours...
                </div>
              )}
            </div>

            {/* Input */}
            <div style={{
              borderTop: `1px solid ${C.border}`, padding: 10,
              display: "flex", gap: 8,
            }}>
              <input
                value={question}
                onChange={e => setQuestion(e.target.value)}
                onKeyDown={e => e.key === "Enter" && sendQuestion()}
                placeholder="Ex: Que faire au virage 3 ?"
                style={{
                  flex: 1, background: C.surface, border: `1px solid ${C.border}`,
                  borderRadius: 6, padding: "7px 10px",
                  color: C.text, fontSize: 12, fontFamily: "inherit",
                  outline: "none",
                }}
              />
              <button onClick={sendQuestion} disabled={loading} style={{
                background: C.accent, color: C.bg, border: "none",
                borderRadius: 6, padding: "7px 14px", fontSize: 11,
                fontWeight: 700, cursor: "pointer",
              }}>↑</button>
            </div>
          </div>
        </div>

        {/* ── Footer ── */}
        <div style={{
          borderTop: `1px solid ${C.border}`, paddingTop: 12,
          display: "flex", justifyContent: "space-between",
          color: C.muted, fontSize: 10,
        }}>
          <span>ACE Coach · Python collector → SQLite → JSON export → Dashboard</span>
          <span>
            Pour brancher vos vraies données: <code style={{ color: C.accent }}>python ace_telemetry_collector.py export &lt;lap_id&gt;</code>
          </span>
        </div>
      </div>
    </div>
  );
}
