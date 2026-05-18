import { createFileRoute, Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ChevronRight } from "lucide-react";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { formatDate, formatLapTime } from "@/lib/format";

export const Route = createFileRoute("/sessions/$sessionId")({
  component: SessionDetail,
});

function SessionDetail() {
  const { sessionId } = Route.useParams();
  const id = Number(sessionId);

  const { data: session } = useQuery({
    queryKey: ["session", id],
    queryFn: () => api.sessions.get(id),
  });

  const { data: laps } = useQuery({
    queryKey: ["session", id, "laps"],
    queryFn: () => api.sessions.laps(id),
    refetchInterval: 3000,
  });

  const best = laps?.reduce<number | null>((min, l) => {
    if (!l.lap_time_ms || !l.is_valid) return min;
    return min == null || l.lap_time_ms < min ? l.lap_time_ms : min;
  }, null);

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-3">
        <Button asChild variant="ghost" size="icon">
          <Link to="/sessions">
            <ArrowLeft className="h-4 w-4" />
          </Link>
        </Button>
        <div>
          <h1 className="text-xl font-semibold">
            {session?.car || "—"} · {session?.track || "—"}
          </h1>
          <p className="text-xs text-muted">
            {session && formatDate(session.created_at)} · {session?.lap_count || 0} tours
          </p>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Tours</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <table className="w-full text-sm">
            <thead className="border-b border-border bg-surface text-[10px] uppercase tracking-widest text-muted">
              <tr>
                <th className="px-4 py-2 text-left">#</th>
                <th className="px-4 py-2 text-right">Chrono</th>
                <th className="px-4 py-2 text-right">Δ best</th>
                <th className="px-4 py-2 text-center">Valide</th>
                <th className="px-4 py-2 text-right">Samples</th>
                <th className="px-4 py-2"></th>
              </tr>
            </thead>
            <tbody>
              {(!laps || laps.length === 0) && (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-muted">
                    Pas encore de tour enregistré.
                  </td>
                </tr>
              )}
              {laps?.map((lap) => {
                const isBest = lap.lap_time_ms && lap.lap_time_ms === best;
                const delta =
                  lap.lap_time_ms && best ? lap.lap_time_ms - best : null;
                return (
                  <tr
                    key={lap.id}
                    className="border-b border-border last:border-b-0 transition-colors hover:bg-surface"
                  >
                    <td className="px-4 py-2.5 font-mono text-muted">
                      {lap.lap_number}
                    </td>
                    <td
                      className={`px-4 py-2.5 text-right font-mono tabular-nums ${
                        isBest ? "text-accent font-bold" : ""
                      }`}
                    >
                      {formatLapTime(lap.lap_time_ms)}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums text-muted">
                      {delta == null
                        ? "—"
                        : delta === 0
                          ? <span className="text-accent">BEST</span>
                          : `+${(delta / 1000).toFixed(3)}`}
                    </td>
                    <td className="px-4 py-2.5 text-center">
                      {lap.is_valid ? (
                        <Badge variant="success">OK</Badge>
                      ) : (
                        <Badge variant="warning">INV</Badge>
                      )}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono text-xs text-muted tabular-nums">
                      {lap.sample_count.toLocaleString()}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <Button asChild size="sm" variant="ghost">
                        <Link to="/laps/$lapId" params={{ lapId: String(lap.id) }}>
                          Analyser <ChevronRight className="h-3 w-3" />
                        </Link>
                      </Button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}
