import { cn } from "@/lib/utils";

export interface KpiTile {
  label: string;
  value: React.ReactNode;
  hint?: React.ReactNode;
  color?: "accent" | "blue" | "green" | "red" | "orange" | "default";
}

const COLOR_CLASS: Record<NonNullable<KpiTile["color"]>, string> = {
  accent: "text-accent",
  blue: "text-blue",
  green: "text-green",
  red: "text-red",
  orange: "text-orange",
  default: "text-text",
};

export function KpiRow({ tiles }: { tiles: KpiTile[] }) {
  return (
    <div
      className="grid gap-3"
      style={{ gridTemplateColumns: `repeat(${tiles.length}, minmax(0, 1fr))` }}
    >
      {tiles.map((t) => (
        <div
          key={t.label}
          className="rounded-md border border-border bg-panel px-3 py-2.5"
        >
          <div className="text-[10px] uppercase tracking-widest text-muted">
            {t.label}
          </div>
          <div
            className={cn(
              "text-lg font-bold tabular-nums",
              COLOR_CLASS[t.color || "default"],
            )}
          >
            {t.value}
          </div>
          {t.hint && <div className="mt-0.5 text-[10px] text-muted">{t.hint}</div>}
        </div>
      ))}
    </div>
  );
}
