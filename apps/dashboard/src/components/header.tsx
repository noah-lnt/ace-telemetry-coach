import { useCollectorStatus, useHealth } from "@/hooks/use-collector-status";
import { cn } from "@/lib/utils";

function statusDotColor(value: string): string {
  return value === "ok" || value === "running" ? "bg-green" : "bg-red";
}

export function Header() {
  const { data: status } = useCollectorStatus();
  const { data: health } = useHealth();

  const aceLabel = status?.ace_status_label ?? "OFF";
  const aceLive = status?.ace_status === 2;

  return (
    <header className="flex h-12 items-center justify-between border-b border-border bg-surface px-4">
      <div className="flex items-center gap-3 text-xs">
        <StatusDot label="API" value={health?.api === "ok" ? "ok" : "down"} />
        <StatusDot label="DB" value={health?.database === "ok" ? "ok" : "down"} />
        <StatusDot
          label="Collector"
          value={status?.running ? "running" : "stopped"}
        />
        <StatusDot label="Ollama" value={health?.ollama === "ok" ? "ok" : "down"} />
      </div>

      <div className="flex items-center gap-4 text-xs">
        {status?.car && status.track && (
          <div className="hidden flex-col items-end text-right md:flex">
            <span className="text-[10px] uppercase tracking-wider text-muted">
              Session
            </span>
            <span className="font-semibold tabular-nums">
              {status.car} · {status.track}
            </span>
          </div>
        )}
        <div
          className={cn(
            "inline-flex items-center gap-2 rounded-md border px-2 py-1 font-mono text-[10px] uppercase tracking-widest",
            aceLive
              ? "border-green/40 bg-green/10 text-green"
              : "border-border bg-surface text-muted",
          )}
        >
          <span className={cn("h-1.5 w-1.5 rounded-full", aceLive ? "bg-green race-pulse-dot" : "bg-muted")} />
          ACE · {aceLabel}
        </div>
      </div>
    </header>
  );
}

function StatusDot({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center gap-1.5">
      <span className={cn("h-2 w-2 rounded-full", statusDotColor(value))} />
      <span className="text-muted">{label}</span>
    </div>
  );
}
