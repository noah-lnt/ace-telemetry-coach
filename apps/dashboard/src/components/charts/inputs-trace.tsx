import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { LapCompareEntry, TelemetrySample } from "@/lib/types";
import { compareColor } from "@/lib/compare-colors";
import { formatLapTime } from "@/lib/format";

const COLORS = {
  speed: "#3af0ff",
  throttle: "#3affa0",
  brake: "#ff3a3a",
  border: "#1e1e2e",
  muted: "#5a5a7a",
  panel: "#16161f",
};

interface InputsTraceProps {
  samples: TelemetrySample[];
  /** Optional comparison laps. When provided, all laps' speed traces are shown
   *  with distinct colors, and throttle/brake are kept only for the current lap. */
  comparison?: LapCompareEntry[];
  /** Lap time of the current lap (used in legend when comparing). */
  currentLapTimeMs?: number | null;
  currentLapNumber?: number;
}

export function InputsTrace({
  samples,
  comparison = [],
  currentLapTimeMs,
  currentLapNumber,
}: InputsTraceProps) {
  const comparing = comparison.length > 0;
  const currentName = comparing
    ? `Tour #${currentLapNumber ?? "?"} (${formatLapTime(currentLapTimeMs)})`
    : "Vitesse (km/h)";

  return (
    <ResponsiveContainer width="100%" height={240}>
      <LineChart margin={{ top: 4, right: 8, bottom: 0, left: 0 }}>
        <CartesianGrid strokeDasharray="2 4" stroke={COLORS.border} />
        <XAxis
          dataKey="track_position"
          type="number"
          domain={[0, 1]}
          tickFormatter={(v: number) => `${(v * 100).toFixed(0)}%`}
          tick={{ fill: COLORS.muted, fontSize: 10 }}
          stroke={COLORS.border}
          allowDuplicatedCategory={false}
        />
        <YAxis
          yAxisId="speed"
          domain={[0, "auto"]}
          tick={{ fill: COLORS.muted, fontSize: 10 }}
          stroke={COLORS.border}
          width={36}
        />
        <YAxis
          yAxisId="pct"
          orientation="right"
          domain={[0, 1]}
          tickFormatter={(v: number) => `${(v * 100).toFixed(0)}%`}
          tick={{ fill: COLORS.muted, fontSize: 10 }}
          stroke={COLORS.border}
          width={36}
        />
        <Tooltip
          contentStyle={{
            background: COLORS.panel,
            border: `1px solid ${COLORS.border}`,
            borderRadius: 6,
            fontSize: 11,
          }}
          labelFormatter={(v) => `Position ${(Number(v) * 100).toFixed(1)}%`}
        />
        <Legend wrapperStyle={{ fontSize: 10, color: COLORS.muted }} />

        {/* Current lap speed — accent color when comparing, cyan otherwise. */}
        <Line
          data={samples}
          yAxisId="speed"
          type="monotone"
          dataKey="speed_kmh"
          name={currentName}
          stroke={comparing ? compareColor(0) : COLORS.speed}
          dot={false}
          strokeWidth={1.8}
          isAnimationActive={false}
        />

        {/* Comparison laps: speed only, distinct colors. */}
        {comparison.map((lap, i) => (
          <Line
            key={lap.lap_id}
            data={lap.samples}
            yAxisId="speed"
            type="monotone"
            dataKey="speed_kmh"
            name={`Tour #${lap.lap_number} (${formatLapTime(lap.lap_time_ms)})`}
            stroke={compareColor(i + 1)}
            dot={false}
            strokeWidth={1.4}
            isAnimationActive={false}
          />
        ))}

        {/* Throttle/brake only when not comparing — too noisy otherwise. */}
        {!comparing && (
          <Line
            data={samples}
            yAxisId="pct"
            type="monotone"
            dataKey="throttle"
            name="Accélérateur"
            stroke={COLORS.throttle}
            dot={false}
            strokeWidth={1.3}
            isAnimationActive={false}
          />
        )}
        {!comparing && (
          <Line
            data={samples}
            yAxisId="pct"
            type="monotone"
            dataKey="brake"
            name="Frein"
            stroke={COLORS.brake}
            dot={false}
            strokeWidth={1.3}
            isAnimationActive={false}
          />
        )}
      </LineChart>
    </ResponsiveContainer>
  );
}
