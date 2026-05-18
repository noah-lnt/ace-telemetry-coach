// Thin fetch wrapper around the FastAPI backend.
// In dev: Vite proxies /api → http://localhost:8000 (see vite.config.ts).
// In prod: VITE_API_BASE is baked into the build.

import type {
  AIStatus,
  AnalysisOut,
  ChatMessage,
  ChatResponse,
  CollectorStartResponse,
  CollectorStatus,
  Corner,
  HealthOut,
  LapCompareEntry,
  LapSummary,
  LapWithSession,
  LapOut,
  SessionOut,
  TelemetrySample,
} from "./types";

const BASE = import.meta.env.VITE_API_BASE || "/api";

async function request<T>(
  path: string,
  opts: RequestInit = {},
): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  if (!res.ok) {
    let detail: string | undefined;
    try {
      const body = await res.json();
      detail = body?.detail || JSON.stringify(body);
    } catch {
      detail = await res.text();
    }
    throw new Error(`${res.status} ${res.statusText}: ${detail}`);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<HealthOut>("/health"),

  sessions: {
    list: (params: { car?: string; track?: string; limit?: number } = {}) => {
      const qs = new URLSearchParams();
      if (params.car) qs.set("car", params.car);
      if (params.track) qs.set("track", params.track);
      if (params.limit) qs.set("limit", String(params.limit));
      const q = qs.toString();
      return request<SessionOut[]>(`/sessions${q ? `?${q}` : ""}`);
    },
    get: (id: number) => request<SessionOut>(`/sessions/${id}`),
    laps: (id: number) => request<LapOut[]>(`/sessions/${id}/laps`),
    delete: (id: number) =>
      request<{ deleted: number }>(`/sessions/${id}`, { method: "DELETE" }),
  },

  laps: {
    get: (id: number) => request<LapWithSession>(`/laps/${id}`),
    samples: (id: number, downsample = 1) =>
      request<TelemetrySample[]>(`/laps/${id}/samples?downsample=${downsample}`),
    corners: (id: number) => request<Corner[]>(`/laps/${id}/corners`),
    summary: (id: number) => request<LapSummary>(`/laps/${id}/summary`),
    list: (params: {
      track?: string;
      car?: string;
      exclude?: number;
      only_valid?: boolean;
      limit?: number;
      order?: "time" | "recent";
    } = {}) => {
      const qs = new URLSearchParams();
      if (params.track) qs.set("track", params.track);
      if (params.car) qs.set("car", params.car);
      if (params.exclude !== undefined) qs.set("exclude", String(params.exclude));
      if (params.only_valid !== undefined)
        qs.set("only_valid", String(params.only_valid));
      if (params.limit) qs.set("limit", String(params.limit));
      if (params.order) qs.set("order", params.order);
      const q = qs.toString();
      return request<LapWithSession[]>(`/laps${q ? `?${q}` : ""}`);
    },
    best: (params: { track: string; car?: string; exclude?: number }) => {
      const qs = new URLSearchParams({ track: params.track });
      if (params.car) qs.set("car", params.car);
      if (params.exclude !== undefined) qs.set("exclude", String(params.exclude));
      return request<LapWithSession | null>(`/laps/best?${qs.toString()}`);
    },
    compare: (ids: number[], downsample = 3) =>
      request<LapCompareEntry[]>(
        `/laps/compare?ids=${ids.join(",")}&downsample=${downsample}`,
      ),
    delete: (id: number) =>
      request<{ deleted: number }>(`/laps/${id}`, { method: "DELETE" }),
  },

  collector: {
    status: () => request<CollectorStatus>("/collector/status"),
    start: () =>
      request<CollectorStartResponse>("/collector/start", { method: "POST" }),
    stop: () =>
      request<CollectorStartResponse>("/collector/stop", { method: "POST" }),
    restart: () =>
      request<CollectorStartResponse>("/collector/restart", { method: "POST" }),
    logs: (lines = 200) =>
      request<{ log: string }>(`/collector/logs?lines=${lines}`),
  },

  ai: {
    status: () => request<AIStatus>("/ai/status"),
    analyze: (lapId: number, opts: { model?: string; force_refresh?: boolean } = {}) =>
      request<AnalysisOut>(`/ai/laps/${lapId}/analyze`, {
        method: "POST",
        body: JSON.stringify(opts),
      }),
    chat: (lapId: number, messages: ChatMessage[], model?: string) =>
      request<ChatResponse>(`/ai/laps/${lapId}/chat`, {
        method: "POST",
        body: JSON.stringify({ messages, model }),
      }),
    analyses: (lapId: number) =>
      request<AnalysisOut[]>(`/ai/laps/${lapId}/analyses`),
  },

  settings: {
    list: () => request<Record<string, string>>("/settings"),
    update: (key: string, value: string) =>
      request<{ key: string; value: string }>(`/settings/${key}`, {
        method: "PUT",
        body: JSON.stringify({ value }),
      }),
  },
};
