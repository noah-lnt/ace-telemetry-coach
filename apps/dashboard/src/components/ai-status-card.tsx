import { useAIStatus } from "@/hooks/use-collector-status";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { bytesToSize } from "@/lib/format";

export function AIStatusCard() {
  const { data, isLoading } = useAIStatus();

  return (
    <Card>
      <CardHeader className="flex-row items-center justify-between space-y-0">
        <CardTitle>Ollama (LLM local)</CardTitle>
        {isLoading ? (
          <Badge variant="muted">CHECKING…</Badge>
        ) : data?.reachable ? (
          <Badge variant="success">OK</Badge>
        ) : (
          <Badge variant="danger">DOWN</Badge>
        )}
      </CardHeader>
      <CardContent className="space-y-3 text-xs">
        <div className="flex justify-between">
          <span className="text-muted">URL</span>
          <span className="font-mono">{data?.base_url || "—"}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-muted">Modèle par défaut</span>
          <span className="font-mono text-accent">{data?.default_model || "—"}</span>
        </div>

        {data?.error && (
          <div className="rounded-md border border-red/30 bg-red/10 p-2 text-red">
            {data.error}
          </div>
        )}

        {data?.reachable && (
          <div>
            <div className="mb-1 text-[10px] uppercase tracking-widest text-muted">
              Modèles installés ({data.models.length})
            </div>
            <div className="max-h-32 space-y-1 overflow-y-auto">
              {data.models.length === 0 && (
                <div className="text-muted">
                  Aucun modèle. Installe-en un avec{" "}
                  <code className="text-accent">ollama pull qwen3:32b</code>.
                </div>
              )}
              {data.models.map((m) => (
                <div
                  key={m.name}
                  className="flex justify-between rounded border border-border/60 bg-surface px-2 py-1 font-mono text-[11px]"
                >
                  <span>{m.name}</span>
                  <span className="text-muted">
                    {m.parameter_size || ""} · {bytesToSize(m.size_bytes)}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
