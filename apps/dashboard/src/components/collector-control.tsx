import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Pause, Play, RotateCw } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { useCollectorStatus } from "@/hooks/use-collector-status";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { formatLapTime } from "@/lib/format";

export function CollectorControl() {
  const { data: status } = useCollectorStatus();
  const qc = useQueryClient();

  const start = useMutation({
    mutationFn: () => api.collector.start(),
    onSuccess: (r) => {
      toast(r.message);
      qc.invalidateQueries({ queryKey: ["collector", "status"] });
    },
    onError: (e: Error) => toast.error(e.message),
  });
  const stop = useMutation({
    mutationFn: () => api.collector.stop(),
    onSuccess: (r) => {
      toast(r.message);
      qc.invalidateQueries({ queryKey: ["collector", "status"] });
    },
    onError: (e: Error) => toast.error(e.message),
  });
  const restart = useMutation({
    mutationFn: () => api.collector.restart(),
    onSuccess: (r) => {
      toast(r.message);
      qc.invalidateQueries({ queryKey: ["collector", "status"] });
    },
    onError: (e: Error) => toast.error(e.message),
  });

  const running = !!status?.running;
  const live = running && status?.connected && status?.ace_status === 2;
  const pending = start.isPending || stop.isPending || restart.isPending;

  return (
    <Card>
      <CardHeader className="flex-row items-center justify-between space-y-0">
        <CardTitle>Collector</CardTitle>
        {running ? (
          live ? (
            <Badge variant="live">LIVE</Badge>
          ) : status?.stale ? (
            <Badge variant="danger">STALE</Badge>
          ) : (
            <Badge variant="warning">IDLE</Badge>
          )
        ) : (
          <Badge variant="muted">STOPPED</Badge>
        )}
      </CardHeader>
      <CardContent className="grid grid-cols-2 gap-3 text-xs">
        <Metric label="PID" value={status?.pid ?? "—"} />
        <Metric label="Sample rate" value={status ? `${status.sample_rate_hz} Hz` : "—"} />
        <Metric label="ACE status" value={status?.ace_status_label ?? "—"} />
        <Metric label="Connected" value={status?.connected ? "Oui" : "Non"} />
        <Metric label="Voiture" value={status?.car || "—"} />
        <Metric label="Circuit" value={status?.track || "—"} />
        <Metric
          label="Tour courant"
          value={status?.current_lap_number ? `#${status.current_lap_number}` : "—"}
        />
        <Metric
          label="Samples (tour)"
          value={status?.samples_in_current_lap?.toLocaleString() ?? "—"}
        />
        {status?.last_completed_lap_time_ms ? (
          <Metric
            className="col-span-2"
            label="Dernier chrono"
            value={formatLapTime(status.last_completed_lap_time_ms)}
            highlight
          />
        ) : null}
        {status?.last_error ? (
          <div className="col-span-2 rounded-md border border-red/30 bg-red/10 p-2 text-red">
            {status.last_error}
          </div>
        ) : null}

        <div className="col-span-2 flex gap-2 pt-1">
          {!running ? (
            <Button
              onClick={() => start.mutate()}
              disabled={pending}
              className="flex-1"
            >
              <Play className="h-4 w-4" />
              Démarrer
            </Button>
          ) : (
            <>
              <Button
                variant="destructive"
                onClick={() => stop.mutate()}
                disabled={pending}
                className="flex-1"
              >
                <Pause className="h-4 w-4" />
                Arrêter
              </Button>
              <Button
                variant="secondary"
                onClick={() => restart.mutate()}
                disabled={pending}
                size="icon"
                title="Redémarrer"
              >
                <RotateCw className="h-4 w-4" />
              </Button>
            </>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

function Metric({
  label,
  value,
  highlight,
  className,
}: {
  label: string;
  value: React.ReactNode;
  highlight?: boolean;
  className?: string;
}) {
  return (
    <div className={className}>
      <div className="text-[10px] uppercase tracking-widest text-muted">{label}</div>
      <div
        className={
          highlight
            ? "text-base font-bold tabular-nums text-accent"
            : "text-sm font-medium tabular-nums"
        }
      >
        {value}
      </div>
    </div>
  );
}
