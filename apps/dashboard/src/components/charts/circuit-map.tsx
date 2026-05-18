import { useMemo } from "react";
import type { TelemetrySample } from "@/lib/types";

interface Props {
  samples: TelemetrySample[];
  height?: number;
}

/**
 * Top-down circuit map rendered from XYZ coordinates.
 * Colors the racing line by speed (cool = slow, warm = fast).
 */
export function CircuitMap({ samples, height = 280 }: Props) {
  const data = useMemo(() => {
    const valid = samples.filter(
      (s): s is TelemetrySample & { pos_x: number; pos_z: number } =>
        s.pos_x != null && s.pos_z != null,
    );
    if (valid.length < 2) return null;

    const xs = valid.map((s) => s.pos_x);
    const zs = valid.map((s) => s.pos_z);
    const speeds = valid.map((s) => s.speed_kmh);
    const minX = Math.min(...xs);
    const maxX = Math.max(...xs);
    const minZ = Math.min(...zs);
    const maxZ = Math.max(...zs);
    const maxSpeed = Math.max(...speeds);

    return { valid, minX, maxX, minZ, maxZ, maxSpeed };
  }, [samples]);

  if (!data) {
    return (
      <div
        className="flex items-center justify-center rounded-md border border-border bg-panel text-xs text-muted"
        style={{ height }}
      >
        Pas de coordonnées XYZ disponibles
      </div>
    );
  }

  const w = 600;
  const h = height;
  const padding = 16;
  const xRange = data.maxX - data.minX || 1;
  const zRange = data.maxZ - data.minZ || 1;

  const scale = Math.min(
    (w - padding * 2) / xRange,
    (h - padding * 2) / zRange,
  );

  const offsetX = (w - xRange * scale) / 2;
  const offsetY = (h - zRange * scale) / 2;

  const project = (x: number, z: number) => ({
    x: (x - data.minX) * scale + offsetX,
    // Flip Z (Z increases "north" in ACE; we want north at top)
    y: h - ((z - data.minZ) * scale + offsetY),
  });

  // Color by speed (blue → green → yellow → red)
  const speedColor = (kmh: number) => {
    const t = Math.max(0, Math.min(1, kmh / data.maxSpeed));
    // 4-stop gradient
    if (t < 0.33) {
      const k = t / 0.33;
      return `rgb(${Math.round(58)}, ${Math.round(240 - 168 * k)}, ${Math.round(255 - 95 * k)})`;
    }
    if (t < 0.66) {
      const k = (t - 0.33) / 0.33;
      return `rgb(${Math.round(58 + 174 * k)}, ${Math.round(72 + 183 * k)}, ${Math.round(160 - 102 * k)})`;
    }
    const k = (t - 0.66) / 0.34;
    return `rgb(${Math.round(232 + 23 * k)}, ${Math.round(255 - 197 * k)}, ${Math.round(58 - 0)})`;
  };

  // Render as small line segments colored by speed
  return (
    <svg
      viewBox={`0 0 ${w} ${h}`}
      width="100%"
      height={h}
      className="rounded-md border border-border bg-panel"
    >
      <defs>
        <linearGradient id="legend-grad" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stopColor="rgb(58,240,255)" />
          <stop offset="33%" stopColor="rgb(58,72,160)" />
          <stop offset="66%" stopColor="rgb(232,255,58)" />
          <stop offset="100%" stopColor="rgb(255,58,58)" />
        </linearGradient>
      </defs>

      {data.valid.slice(0, -1).map((s, i) => {
        const next = data.valid[i + 1];
        if (!next) return null;
        const a = project(s.pos_x, s.pos_z);
        const b = project(next.pos_x, next.pos_z);
        return (
          <line
            key={i}
            x1={a.x}
            y1={a.y}
            x2={b.x}
            y2={b.y}
            stroke={speedColor(s.speed_kmh)}
            strokeWidth={2}
            strokeLinecap="round"
          />
        );
      })}

      {/* Start/finish marker */}
      {data.valid[0] && (
        <circle
          cx={project(data.valid[0].pos_x, data.valid[0].pos_z).x}
          cy={project(data.valid[0].pos_x, data.valid[0].pos_z).y}
          r={5}
          fill="#e8ff3a"
          stroke="#0a0a0f"
          strokeWidth={1.5}
        />
      )}

      {/* Legend */}
      <g transform={`translate(${padding}, ${h - 26})`}>
        <text x={0} y={0} fontSize="9" fill="#5a5a7a" letterSpacing="1.5">
          0 km/h
        </text>
        <rect x={48} y={-9} width={120} height={6} fill="url(#legend-grad)" rx={2} />
        <text x={176} y={0} fontSize="9" fill="#5a5a7a" letterSpacing="1.5">
          {Math.round(data.maxSpeed)} km/h
        </text>
      </g>
    </svg>
  );
}
