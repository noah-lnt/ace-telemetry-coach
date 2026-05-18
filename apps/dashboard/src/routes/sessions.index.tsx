import { useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { api } from "@/lib/api";
import { Input } from "@/components/ui/input";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { formatDate, formatLapTime } from "@/lib/format";

export const Route = createFileRoute("/sessions/")({
  component: SessionsList,
});

function SessionsList() {
  const [filter, setFilter] = useState("");
  const { data, isLoading } = useQuery({
    queryKey: ["sessions"],
    queryFn: () => api.sessions.list({ limit: 200 }),
  });

  const filtered = (data || []).filter((s) => {
    if (!filter) return true;
    const q = filter.toLowerCase();
    return (
      s.car.toLowerCase().includes(q) ||
      s.track.toLowerCase().includes(q) ||
      (s.player || "").toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between gap-4">
        <h1 className="text-xl font-semibold tracking-tight">Sessions</h1>
        <div className="relative w-64">
          <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted" />
          <Input
            placeholder="Voiture, circuit…"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            className="pl-8"
          />
        </div>
      </div>

      <Card className="overflow-hidden">
        <CardContent className="p-0">
          <table className="w-full text-sm">
            <thead className="border-b border-border bg-surface text-[10px] uppercase tracking-widest text-muted">
              <tr>
                <th className="px-4 py-2 text-left">Date</th>
                <th className="px-4 py-2 text-left">Voiture</th>
                <th className="px-4 py-2 text-left">Circuit</th>
                <th className="px-4 py-2 text-center">Tours</th>
                <th className="px-4 py-2 text-right">Meilleur</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-muted">
                    Chargement…
                  </td>
                </tr>
              )}
              {!isLoading && filtered.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-muted">
                    Aucune session enregistrée. Démarre le collector depuis l'onglet{" "}
                    <Link to="/live" className="text-accent">
                      Live
                    </Link>
                    .
                  </td>
                </tr>
              )}
              {filtered.map((s) => (
                <tr
                  key={s.id}
                  className="border-b border-border last:border-b-0 transition-colors hover:bg-surface"
                >
                  <td className="px-4 py-2.5 text-xs text-muted">
                    {formatDate(s.created_at)}
                  </td>
                  <td className="px-4 py-2.5">
                    <Link
                      to="/sessions/$sessionId"
                      params={{ sessionId: String(s.id) }}
                      className="font-medium text-accent hover:underline"
                    >
                      {s.car}
                    </Link>
                  </td>
                  <td className="px-4 py-2.5">{s.track}</td>
                  <td className="px-4 py-2.5 text-center">
                    <Badge variant="secondary">{s.lap_count}</Badge>
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums text-accent">
                    {formatLapTime(s.best_lap_time_ms)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}
