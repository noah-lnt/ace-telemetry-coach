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
import type { TelemetrySample } from "@/lib/types";

const COLORS = {
  fl: "#3af0ff",
  fr: "#e8ff3a",
  rl: "#3affa0",
  rr: "#ff8c3a",
  border: "#1e1e2e",
  muted: "#5a5a7a",
  panel: "#16161f",
};

export function TemperatureTrace({ samples }: { samples: TelemetrySample[] }) {
  return (
    <ResponsiveContainer width="100%" height={180}>
      <LineChart data={samples} margin={{ top: 4, right: 8, bottom: 0, left: 0 }}>
        <CartesianGrid strokeDasharray="2 4" stroke={COLORS.border} />
        <XAxis
          dataKey="track_position"
          type="number"
          domain={[0, 1]}
          tickFormatter={(v: number) => `${(v * 100).toFixed(0)}%`}
          tick={{ fill: COLORS.muted, fontSize: 10 }}
          stroke={COLORS.border}
        />
        <YAxis
          domain={["auto", "auto"]}
          tick={{ fill: COLORS.muted, fontSize: 10 }}
          stroke={COLORS.border}
          width={36}
          unit="°"
        />
        <Tooltip
          contentStyle={{
            background: COLORS.panel,
            border: `1px solid ${COLORS.border}`,
            borderRadius: 6,
            fontSize: 11,
          }}
        />
        <Legend wrapperStyle={{ fontSize: 10, color: COLORS.muted }} />
        <Line type="monotone" dataKey="tyre_temp_fl" name="Pneu AvG" stroke={COLORS.fl} dot={false} strokeWidth={1.2} isAnimationActive={false} />
        <Line type="monotone" dataKey="tyre_temp_fr" name="Pneu AvD" stroke={COLORS.fr} dot={false} strokeWidth={1.2} isAnimationActive={false} />
        <Line type="monotone" dataKey="tyre_temp_rl" name="Pneu ArG" stroke={COLORS.rl} dot={false} strokeWidth={1.2} isAnimationActive={false} />
        <Line type="monotone" dataKey="tyre_temp_rr" name="Pneu ArD" stroke={COLORS.rr} dot={false} strokeWidth={1.2} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}
