import { useEffect, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Save } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useAIStatus } from "@/hooks/use-collector-status";

export const Route = createFileRoute("/settings")({
  component: SettingsPage,
});

interface SettingsForm {
  ai_model: string;
  ai_system_prompt: string;
  corner_speed_threshold_kmh: string;
  collector_sample_rate_hz: string;
  manual_car: string;
}

function SettingsPage() {
  const qc = useQueryClient();
  const { data: settings } = useQuery({
    queryKey: ["settings"],
    queryFn: () => api.settings.list(),
  });
  const { data: aiStatus } = useAIStatus();

  const [form, setForm] = useState<SettingsForm>({
    ai_model: "qwen3:32b",
    ai_system_prompt: "",
    corner_speed_threshold_kmh: "160",
    collector_sample_rate_hz: "25",
    manual_car: "",
  });

  useEffect(() => {
    if (settings) {
      setForm({
        ai_model: settings.ai_model ?? "qwen3:32b",
        ai_system_prompt: settings.ai_system_prompt ?? "",
        corner_speed_threshold_kmh: settings.corner_speed_threshold_kmh ?? "160",
        collector_sample_rate_hz: settings.collector_sample_rate_hz ?? "25",
        manual_car: settings.manual_car ?? "",
      });
    }
  }, [settings]);

  const save = useMutation({
    mutationFn: async () => {
      await Promise.all([
        api.settings.update("ai_model", form.ai_model),
        api.settings.update("ai_system_prompt", form.ai_system_prompt),
        api.settings.update("corner_speed_threshold_kmh", form.corner_speed_threshold_kmh),
        api.settings.update("collector_sample_rate_hz", form.collector_sample_rate_hz),
        api.settings.update("manual_car", form.manual_car),
      ]);
    },
    onSuccess: () => {
      toast.success("Réglages sauvegardés");
      qc.invalidateQueries({ queryKey: ["settings"] });
      qc.invalidateQueries({ queryKey: ["ai", "status"] });
    },
    onError: (e: Error) => toast.error(e.message),
  });

  return (
    <div className="max-w-3xl space-y-5">
      <h1 className="text-xl font-semibold">Réglages</h1>

      <Card>
        <CardHeader>
          <CardTitle>Modèle IA (Ollama)</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div>
            <label className="mb-1.5 block text-[10px] uppercase tracking-widest text-muted">
              Modèle par défaut
            </label>
            <Select
              value={form.ai_model}
              onValueChange={(v) => setForm({ ...form, ai_model: v })}
            >
              <SelectTrigger>
                <SelectValue placeholder="Choisir un modèle" />
              </SelectTrigger>
              <SelectContent>
                {(aiStatus?.models?.length || 0) === 0 ? (
                  <SelectItem value={form.ai_model || "qwen3:32b"}>
                    {form.ai_model || "qwen3:32b"} (non installé)
                  </SelectItem>
                ) : (
                  aiStatus?.models?.map((m) => (
                    <SelectItem key={m.name} value={m.name}>
                      {m.name}{m.parameter_size ? ` (${m.parameter_size})` : ""}
                    </SelectItem>
                  ))
                )}
              </SelectContent>
            </Select>
            <p className="mt-1 text-[11px] text-muted">
              Pour installer un modèle : <code className="text-accent">ollama pull {form.ai_model}</code>
            </p>
          </div>

          <div>
            <label className="mb-1.5 block text-[10px] uppercase tracking-widest text-muted">
              System prompt
            </label>
            <Textarea
              rows={6}
              value={form.ai_system_prompt}
              onChange={(e) => setForm({ ...form, ai_system_prompt: e.target.value })}
            />
            <p className="mt-1 text-[11px] text-muted">
              Persona du coach. Sera prepended à chaque conversation.
            </p>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Voiture</CardTitle>
        </CardHeader>
        <CardContent>
          <div>
            <label className="mb-1.5 block text-[10px] uppercase tracking-widest text-muted">
              Voiture courante (override)
            </label>
            <Input
              placeholder="ex. BMW M2 CS Racing"
              value={form.manual_car}
              onChange={(e) => setForm({ ...form, manual_car: e.target.value })}
            />
            <p className="mt-1 text-[11px] text-muted">
              ACE Evo 0.6.3 ne publie pas le nom de la voiture dans la shared memory.
              Renseigne-le ici pour que le coach IA en ait connaissance. Pris en compte
              au prochain démarrage du collector.
            </p>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Analyse</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-[10px] uppercase tracking-widest text-muted">
              Seuil vitesse virage (km/h)
            </label>
            <Input
              type="number"
              value={form.corner_speed_threshold_kmh}
              onChange={(e) =>
                setForm({ ...form, corner_speed_threshold_kmh: e.target.value })
              }
            />
            <p className="mt-1 text-[11px] text-muted">
              Les passages plus rapides sont ignorés lors de la détection de virages.
            </p>
          </div>
          <div>
            <label className="mb-1.5 block text-[10px] uppercase tracking-widest text-muted">
              Fréquence collector (Hz)
            </label>
            <Input
              type="number"
              value={form.collector_sample_rate_hz}
              onChange={(e) =>
                setForm({ ...form, collector_sample_rate_hz: e.target.value })
              }
            />
            <p className="mt-1 text-[11px] text-muted">
              Effectif après redémarrage du collector.
            </p>
          </div>
        </CardContent>
      </Card>

      <div>
        <Button onClick={() => save.mutate()} disabled={save.isPending}>
          <Save className="h-4 w-4" />
          Enregistrer
        </Button>
      </div>
    </div>
  );
}
