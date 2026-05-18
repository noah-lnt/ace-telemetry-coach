import { createFileRoute, Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight } from "lucide-react";
import { api } from "@/lib/api";
import { useCollectorStatus } from "@/hooks/use-collector-status";
import { CollectorControl } from "@/components/collector-control";
import { AIStatusCard } from "@/components/ai-status-card";
import { CollectorLogs } from "@/components/collector-logs";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { formatLapTime, formatDate } from "@/lib/format";

export const Route = createFileRoute("/live")({
  component: LiveRoute,
});

function LiveRoute() {
  const { data: status } = useCollectorStatus();
  const { data: sessions } = useQuery({
    queryKey: ["sessions", "recent"],
    queryFn: () => api.sessions.list({ limit: 5 }),
    refetchInterval: 5000,
  });

  const currentSession = sessions?.find((s) => s.id === status?.session_id);
  const recent = sessions?.filter((s) => s.id !== status?.session_id).slice(0, 4);

  return (
    <div className="grid gap-5 md:grid-cols-3">
      <div className="md:col-span-1 space-y-5">
        <CollectorControl />
        <AIStatusCard />
      </div>

      <div className="space-y-5 md:col-span-2">
        {currentSession && (
          <Card>
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <CardTitle>Session en cours</CardTitle>
              <Badge variant="live">EN COURS</Badge>
            </CardHeader>
            <CardContent className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              <Metric label="Voiture" value={currentSession.car} />
              <Metric label="Circuit" value={currentSession.track} />
              <Metric label="Tours" value={currentSession.lap_count} />
              <Metric
                label="Meilleur"
                value={formatLapTime(currentSession.best_lap_time_ms)}
                highlight
              />
              <div className="col-span-2 sm:col-span-4">
                <Button asChild variant="secondary" size="sm">
                  <Link to="/sessions/$sessionId" params={{ sessionId: String(currentSession.id) }}>
                    Voir les tours <ArrowRight className="h-4 w-4" />
                  </Link>
                </Button>
              </div>
            </CardContent>
          </Card>
        )}

        <CollectorLogs />

        {recent && recent.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle>Sessions récentes</CardTitle>
            </CardHeader>
            <CardContent className="p-0">
              <div className="divide-y divide-border">
                {recent.map((s) => (
                  <Link
                    key={s.id}
                    to="/sessions/$sessionId"
                    params={{ sessionId: String(s.id) }}
                    className="flex items-center justify-between gap-4 px-4 py-2.5 text-sm transition-colors hover:bg-surface"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="truncate font-medium">{s.car}</div>
                      <div className="text-xs text-muted">
                        {s.track} · {s.lap_count} tours · {formatDate(s.created_at)}
                      </div>
                    </div>
                    <div className="font-mono text-sm tabular-nums text-accent">
                      {formatLapTime(s.best_lap_time_ms)}
                    </div>
                  </Link>
                ))}
              </div>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}

function Metric({
  label,
  value,
  highlight,
}: {
  label: string;
  value: React.ReactNode;
  highlight?: boolean;
}) {
  return (
    <div>
      <div className="text-[10px] uppercase tracking-widest text-muted">{label}</div>
      <div
        className={
          highlight
            ? "font-mono text-lg font-bold tabular-nums text-accent"
            : "text-sm font-medium"
        }
      >
        {value}
      </div>
    </div>
  );
}
