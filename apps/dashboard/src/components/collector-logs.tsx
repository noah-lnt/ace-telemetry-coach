import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export function CollectorLogs() {
  const { data } = useQuery({
    queryKey: ["collector", "logs"],
    queryFn: () => api.collector.logs(200),
    refetchInterval: 3000,
  });

  return (
    <Card className="overflow-hidden">
      <CardHeader>
        <CardTitle>Logs du collector</CardTitle>
      </CardHeader>
      <CardContent className="p-0">
        <pre className="max-h-72 overflow-auto bg-bg p-3 text-[11px] leading-relaxed text-dimmer">
          {data?.log?.trim() || "(aucun log pour l'instant)"}
        </pre>
      </CardContent>
    </Card>
  );
}
