import { useState, useRef, useEffect } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Send, Sparkles, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import type { ChatMessage } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export function AIChat({ lapId }: { lapId: number }) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);
  const qc = useQueryClient();

  const { data: cached } = useQuery({
    queryKey: ["lap", lapId, "analyses"],
    queryFn: () => api.ai.analyses(lapId),
  });

  // Seed messages with the latest cached analysis if any
  useEffect(() => {
    if (cached && cached.length > 0 && messages.length === 0) {
      const latest = cached[0];
      if (latest) {
        setMessages([{ role: "assistant", content: latest.response }]);
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cached]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight });
  }, [messages]);

  const analyze = useMutation({
    mutationFn: (force: boolean) =>
      api.ai.analyze(lapId, { force_refresh: force }),
    onSuccess: (r) => {
      setMessages([{ role: "assistant", content: r.response }]);
      qc.invalidateQueries({ queryKey: ["lap", lapId, "analyses"] });
    },
    onError: (e: Error) => toast.error(e.message),
  });

  const chat = useMutation({
    mutationFn: (msgs: ChatMessage[]) => api.ai.chat(lapId, msgs),
    onSuccess: (r) => {
      setMessages((prev) => [...prev, { role: "assistant", content: r.response }]);
    },
    onError: (e: Error) => {
      toast.error(e.message);
      setMessages((prev) => prev.slice(0, -1));
    },
  });

  const send = () => {
    const text = input.trim();
    if (!text || chat.isPending) return;
    const next: ChatMessage[] = [...messages, { role: "user", content: text }];
    setMessages(next);
    setInput("");
    chat.mutate(next);
  };

  const pending = analyze.isPending || chat.isPending;

  return (
    <Card className="flex h-full flex-col">
      <CardHeader className="flex-row items-center justify-between space-y-0 border-b border-border">
        <div>
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-3 w-3 text-accent" /> Coach IA
          </CardTitle>
          <p className="mt-0.5 text-[10px] text-muted">Powered by Ollama (local)</p>
        </div>
        <div className="flex gap-2">
          <Button
            size="sm"
            onClick={() => analyze.mutate(false)}
            disabled={pending}
          >
            {analyze.isPending ? "..." : "Analyser"}
          </Button>
          <Button
            size="icon"
            variant="ghost"
            title="Forcer une nouvelle analyse"
            onClick={() => analyze.mutate(true)}
            disabled={pending}
          >
            <RefreshCw className="h-3.5 w-3.5" />
          </Button>
        </div>
      </CardHeader>

      <CardContent className="flex min-h-0 flex-1 flex-col gap-2 p-0">
        <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto p-3">
          {messages.length === 0 && (
            <div className="rounded-md border border-dashed border-border bg-surface/40 p-4 text-center text-xs text-muted">
              Lance une analyse complète ou pose une question (ex&nbsp;: «&nbsp;Que
              faire au virage 3&nbsp;?&nbsp;»).
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i}>
              {m.role === "assistant" ? (
                <div className="space-y-1">
                  <Badge variant="secondary">◆ COACH</Badge>
                  <div className="whitespace-pre-wrap text-sm leading-relaxed">
                    {m.content}
                  </div>
                </div>
              ) : (
                <div className="ml-auto max-w-[85%] rounded-md border border-border bg-surface px-3 py-2 text-sm">
                  {m.content}
                </div>
              )}
            </div>
          ))}
          {pending && (
            <div className="text-xs text-muted">
              <span className="text-accent">◆</span> Analyse en cours…
            </div>
          )}
        </div>

        <div className="border-t border-border p-2">
          <div className="flex gap-2">
            <Textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  send();
                }
              }}
              placeholder="Pose une question au coach…"
              rows={1}
              className="resize-none min-h-9"
            />
            <Button size="icon" onClick={send} disabled={pending || !input.trim()}>
              <Send className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
