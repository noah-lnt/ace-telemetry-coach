import { useMemo, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { KpiRow } from "@/components/kpi-row";
import { CornerCard } from "@/components/corner-card";
import { AIChat } from "@/components/ai-chat";
import { InputsTrace } from "@/components/charts/inputs-trace";
import { GForceTrace } from "@/components/charts/g-force-trace";
import { TemperatureTrace } from "@/components/charts/temperature-trace";
import { CircuitMap } from "@/components/charts/circuit-map";
import { LapComparePicker } from "@/components/lap-compare-picker";
import { formatLapTime } from "@/lib/format";

export const Route = createFileRoute("/laps/$lapId")({
  component: LapDetail,
});

function LapDetail() {
  const { lapId } = Route.useParams();
  const id = Number(lapId);
  const [compareIds, setCompareIds] = useState<number[]>([]);

  const { data: lap } = useQuery({
    queryKey: ["lap", id],
    queryFn: () => api.laps.get(id),
  });
  const { data: samples } = useQuery({
    queryKey: ["lap", id, "samples"],
    // ~25 Hz raw → downsample by 2 for charts (~12 Hz, plenty for visualization)
    queryFn: () => api.laps.samples(id, 2),
  });
  const { data: corners } = useQuery({
    queryKey: ["lap", id, "corners"],
    queryFn: () => api.laps.corners(id),
  });
  const { data: comparison } = useQuery({
    queryKey: ["lap-compare", compareIds],
    queryFn: () => api.laps.compare(compareIds, 3),
    enabled: compareIds.length > 0,
  });

  const stats = useMemo(() => {
    if (!samples || samples.length === 0) return null;
    const speeds = samples.map((s) => s.speed_kmh);
    const throttles = samples.map((s) => s.throttle);
    const brakes = samples.map((s) => s.brake);
    return {
      avgSpeed: speeds.reduce((a, b) => a + b, 0) / speeds.length,
      maxSpeed: Math.max(...speeds),
      brakingPct:
        brakes.filter((b) => b > 0.05).length / brakes.length,
      fullThrottlePct:
        throttles.filter((t) => t > 0.9).length / throttles.length,
    };
  }, [samples]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <Button asChild variant="ghost" size="icon">
            <Link
              to="/sessions/$sessionId"
              params={{ sessionId: String(lap?.session_id || "") }}
            >
              <ArrowLeft className="h-4 w-4" />
            </Link>
          </Button>
          <div>
            <h1 className="text-xl font-semibold">
              Tour #{lap?.lap_number} ·{" "}
              <span className="font-mono text-accent">
                {formatLapTime(lap?.lap_time_ms)}
              </span>
            </h1>
            <p className="text-xs text-muted">
              {lap?.car} · {lap?.track} · {lap?.sample_count.toLocaleString()} samples
            </p>
          </div>
        </div>
        {lap?.is_valid ? (
          <Badge variant="success">VALIDE</Badge>
        ) : (
          <Badge variant="warning">NON VALIDE</Badge>
        )}
      </div>

      <KpiRow
        tiles={[
          {
            label: "Chrono",
            value: formatLapTime(lap?.lap_time_ms),
            color: "accent",
          },
          {
            label: "Vit. max",
            value: stats ? `${Math.round(stats.maxSpeed)} km/h` : "—",
            color: "blue",
          },
          {
            label: "Vit. moy",
            value: stats ? `${stats.avgSpeed.toFixed(1)} km/h` : "—",
          },
          {
            label: "% freinage",
            value: stats ? `${(stats.brakingPct * 100).toFixed(1)}%` : "—",
            color: "red",
          },
          {
            label: "% pleine charge",
            value: stats ? `${(stats.fullThrottlePct * 100).toFixed(1)}%` : "—",
            color: "green",
          },
          {
            label: "Virages",
            value: corners?.length ?? 0,
            color: "orange",
          },
        ]}
      />

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_380px]">
        <div className="space-y-4">
          <Tabs defaultValue="traces" className="w-full">
            <TabsList>
              <TabsTrigger value="traces">Traces</TabsTrigger>
              <TabsTrigger value="map">Circuit</TabsTrigger>
              <TabsTrigger value="corners">Virages</TabsTrigger>
              <TabsTrigger value="temps">Températures</TabsTrigger>
            </TabsList>

            <TabsContent value="traces" className="space-y-4">
              <Card>
                <CardHeader>
                  <CardTitle>Vitesse · Freinage · Accélérateur</CardTitle>
                </CardHeader>
                <CardContent className="pl-0">
                  {samples ? (
                    <InputsTrace
                      samples={samples}
                      comparison={comparison ?? []}
                      currentLapTimeMs={lap?.lap_time_ms}
                      currentLapNumber={lap?.lap_number}
                    />
                  ) : (
                    <ChartSkeleton />
                  )}
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle>Forces G</CardTitle>
                </CardHeader>
                <CardContent className="pl-0">
                  {samples ? (
                    <GForceTrace
                      samples={samples}
                      comparison={comparison ?? []}
                      currentLapTimeMs={lap?.lap_time_ms}
                      currentLapNumber={lap?.lap_number}
                    />
                  ) : (
                    <ChartSkeleton />
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="map">
              <Card>
                <CardHeader>
                  <CardTitle>Tracé du tour (vue de dessus)</CardTitle>
                </CardHeader>
                <CardContent>
                  {samples ? <CircuitMap samples={samples} /> : <ChartSkeleton />}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="corners">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {corners?.length ? (
                  corners.map((c) => <CornerCard key={c.number} corner={c} />)
                ) : (
                  <div className="col-span-full rounded-md border border-dashed border-border bg-surface/40 p-8 text-center text-xs text-muted">
                    Aucun virage détecté (ajuste le seuil dans Réglages).
                  </div>
                )}
              </div>
            </TabsContent>

            <TabsContent value="temps">
              <Card>
                <CardHeader>
                  <CardTitle>Températures des pneus</CardTitle>
                </CardHeader>
                <CardContent className="pl-0">
                  {samples ? <TemperatureTrace samples={samples} /> : <ChartSkeleton />}
                </CardContent>
              </Card>
            </TabsContent>
          </Tabs>
        </div>

        <div className="space-y-4">
          <LapComparePicker
            currentLapId={id}
            track={lap?.track}
            car={lap?.car}
            selectedIds={compareIds}
            onChange={setCompareIds}
          />
          <AIChat lapId={id} />
        </div>
      </div>
    </div>
  );
}

function ChartSkeleton() {
  return (
    <div className="flex h-48 items-center justify-center text-xs text-muted">
      Chargement…
    </div>
  );
}
