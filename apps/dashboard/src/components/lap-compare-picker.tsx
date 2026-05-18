import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { api } from "@/lib/api";
import { compareColor } from "@/lib/compare-colors";
import { formatLapTime } from "@/lib/format";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

interface LapComparePickerProps {
  currentLapId: number;
  track: string | null | undefined;
  car: string | null | undefined;
  selectedIds: number[];
  onChange: (ids: number[]) => void;
  /** Max comparison laps (excluding current). Default 3. */
  max?: number;
}

export function LapComparePicker({
  currentLapId,
  track,
  car,
  selectedIds,
  onChange,
  max = 3,
}: LapComparePickerProps) {
  const enabled = Boolean(track);
  const { data: candidates, isLoading } = useQuery({
    queryKey: ["laps", "same-track", track, car],
    queryFn: () =>
      api.laps.list({
        track: track ?? undefined,
        car: car ?? undefined,
        exclude: currentLapId,
        limit: 20,
        order: "time",
      }),
    enabled,
  });

  const toggle = (id: number) => {
    if (selectedIds.includes(id)) {
      onChange(selectedIds.filter((x) => x !== id));
    } else if (selectedIds.length < max) {
      onChange([...selectedIds, id]);
    }
  };

  const clear = () => onChange([]);

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between gap-2 space-y-0">
        <CardTitle>Comparer avec…</CardTitle>
        {selectedIds.length > 0 && (
          <Button variant="ghost" size="sm" onClick={clear}>
            <X className="h-3 w-3" />
            Tout effacer
          </Button>
        )}
      </CardHeader>
      <CardContent>
        {!enabled ? (
          <p className="text-xs text-muted">
            Aucun circuit identifié pour ce tour.
          </p>
        ) : isLoading ? (
          <p className="text-xs text-muted">Chargement…</p>
        ) : !candidates || candidates.length === 0 ? (
          <p className="text-xs text-muted">
            Aucun autre tour valide sur ce circuit
            {car && ` avec la ${car}`}.
          </p>
        ) : (
          <ul className="space-y-1">
            {candidates.map((lap) => {
              const idx = selectedIds.indexOf(lap.id);
              const selected = idx >= 0;
              const colorIdx = selected ? idx + 1 : -1;
              const atMax = !selected && selectedIds.length >= max;
              return (
                <li key={lap.id}>
                  <button
                    type="button"
                    onClick={() => toggle(lap.id)}
                    disabled={atMax}
                    className={`flex w-full items-center justify-between gap-2 rounded-md border px-2 py-1.5 text-left transition ${
                      selected
                        ? "border-accent/60 bg-accent/5"
                        : atMax
                          ? "cursor-not-allowed border-border/50 bg-surface/30 opacity-40"
                          : "border-border bg-surface/40 hover:border-border hover:bg-surface"
                    }`}
                  >
                    <div className="flex items-center gap-2">
                      <span
                        className="h-2 w-2 rounded-full"
                        style={{
                          background: selected
                            ? compareColor(colorIdx)
                            : "transparent",
                          border: selected
                            ? "none"
                            : "1px solid var(--color-border)",
                        }}
                      />
                      <span className="text-xs font-medium">
                        Tour #{lap.lap_number}
                      </span>
                      <span className="font-mono text-[11px] text-muted">
                        {formatLapTime(lap.lap_time_ms)}
                      </span>
                    </div>
                    {lap.car && (
                      <span className="truncate text-[10px] uppercase tracking-wider text-muted">
                        {lap.car}
                      </span>
                    )}
                  </button>
                </li>
              );
            })}
          </ul>
        )}
        {selectedIds.length > 0 && (
          <p className="mt-2 text-[11px] text-muted">
            {selectedIds.length}/{max} tour{selectedIds.length > 1 ? "s" : ""} comparé
            {selectedIds.length > 1 ? "s" : ""}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
