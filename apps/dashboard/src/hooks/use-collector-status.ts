import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

export function useCollectorStatus(refetchMs = 1500) {
  return useQuery({
    queryKey: ["collector", "status"],
    queryFn: () => api.collector.status(),
    refetchInterval: refetchMs,
    staleTime: 0,
  });
}

export function useAIStatus() {
  return useQuery({
    queryKey: ["ai", "status"],
    queryFn: () => api.ai.status(),
    refetchInterval: 15_000,
    staleTime: 10_000,
  });
}

export function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: () => api.health(),
    refetchInterval: 5_000,
  });
}
