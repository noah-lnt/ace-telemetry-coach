import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { LapCompareEntry, TelemetrySample } from "@/lib/types";
import { compareColor } from "@/lib/compare-colors";
import { formatLapTime } from "@/lib/format";

const COLORS = {
  lat: "#ff8c3a",
  long: "#e8ff3a",
  border: "#1e1e2e",
  muted: "#5a5a7a",
  panel: "#16161f",
};

interface GForceTraceProps {
  samples: TelemetrySample[];
  /** Optional comparison laps. When provided, only `g_long` is shown per lap
   *  (most useful for comparing braking points). */
  comparison?: LapCompareEntry[];
  currentLapTimeMs?: number | null;
  currentLapNumber?: number;
}

export function GForceTrace({
  samples,
  comparison = [],
  currentLapTimeMs,
  currentLapNumber,
}: GForceTraceProps) {
  const comparing = comparison.length > 0;
  const currentName = comparing
    ? `Tour #${currentLapNumber ?? "?"} G long (${formatLapTime(currentLapTimeMs)})`
    : "G Longitudinal";

  return (
    <ResponsiveContainer width="100%" height={160}>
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
          domain={[-4, 4]}
          tick={{ fill: COLORS.muted, fontSize: 10 }}
          stroke={COLORS.border}
          width={36}
        />
        <ReferenceLine y={0} stroke={COLORS.border} />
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

        {!comparing && (
          <Line
            data={samples}
            type="monotone"
            dataKey="g_lat"
            name="G Latéral"
            stroke={COLORS.lat}
            dot={false}
            strokeWidth={1.3}
            isAnimationActive={false}
          />
        )}
        <Line
          data={samples}
          type="monotone"
          dataKey="g_long"
          name={currentName}
          stroke={comparing ? compareColor(0) : COLORS.long}
          dot={false}
          strokeWidth={1.3}
          isAnimationActive={false}
        />
        {comparison.map((lap, i) => (
          <Line
            key={lap.lap_id}
            data={lap.samples}
            type="monotone"
            dataKey="g_long"
            name={`Tour #${lap.lap_number} G long (${formatLapTime(lap.lap_time_ms)})`}
            stroke={compareColor(i + 1)}
            dot={false}
            strokeWidth={1.2}
            isAnimationActive={false}
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}
