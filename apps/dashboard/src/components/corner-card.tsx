import type { Corner } from "@/lib/types";
import { cn } from "@/lib/utils";

export function CornerCard({ corner }: { corner: Corner }) {
  const quality =
    corner.apex_speed_kmh > 120
      ? "good"
      : corner.apex_speed_kmh > 80
        ? "medium"
        : "slow";
  const col =
    quality === "good"
      ? "border-l-green text-green"
      : quality === "medium"
        ? "border-l-orange text-orange"
        : "border-l-red text-red";

  return (
    <div className={cn("rounded-md border border-border bg-panel p-3 border-l-2", col)}>
      <div className="mb-2 flex items-center justify-between">
        <span className="font-mono text-xs font-bold tracking-widest text-accent">
          VIRAGE {corner.number}
        </span>
        <span className="text-[10px] uppercase tracking-widest text-muted">
          @ {(corner.apex_pos * 100).toFixed(1)}%
        </span>
      </div>

      <div className="grid grid-cols-2 gap-x-3 gap-y-2 text-xs">
        <Field
          label="Vit. apex"
          value={`${corner.apex_speed_kmh} km/h`}
          highlight
        />
        <Field label="Vit. entrée" value={`${corner.entry_speed_kmh} km/h`} />
        <Field
          label="Freinage max"
          value={`${corner.max_brake_pct}%`}
          color="text-red"
        />
        <Field
          label="Dist. freinage"
          value={`${(corner.braking_dist_pct * 100).toFixed(1)}%`}
        />
        <Field label="G lat min" value={corner.min_lat_g.toFixed(2)} />
        <Field label="Vit. sortie" value={`${corner.exit_speed_kmh} km/h`} />
        {corner.abs_events > 0 && (
          <Field
            label="ABS"
            value={`${corner.abs_events} events`}
            color="text-orange"
          />
        )}
        {corner.tc_events > 0 && (
          <Field
            label="TC"
            value={`${corner.tc_events} events`}
            color="text-orange"
          />
        )}
      </div>
    </div>
  );
}

function Field({
  label,
  value,
  highlight,
  color,
}: {
  label: string;
  value: string;
  highlight?: boolean;
  color?: string;
}) {
  return (
    <div>
      <div className="text-[10px] uppercase tracking-wider text-muted">{label}</div>
      <div
        className={cn(
          "font-mono tabular-nums",
          highlight ? "text-base font-bold" : "text-sm",
          color,
        )}
      >
        {value}
      </div>
    </div>
  );
}
