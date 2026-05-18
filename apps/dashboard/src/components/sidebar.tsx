import { Link, useRouterState } from "@tanstack/react-router";
import { Activity, Gauge, ListOrdered, Settings, type LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";
import { useCollectorStatus } from "@/hooks/use-collector-status";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
}

const NAV: NavItem[] = [
  { to: "/live", label: "Live", icon: Activity },
  { to: "/sessions", label: "Sessions", icon: ListOrdered },
  { to: "/settings", label: "Réglages", icon: Settings },
];

export function Sidebar() {
  const location = useRouterState({ select: (s) => s.location.pathname });
  const { data: status } = useCollectorStatus();
  const isLive = status?.running && status?.connected && status?.ace_status === 2;

  return (
    <aside className="flex w-56 shrink-0 flex-col border-r border-border bg-surface">
      <div className="flex items-center gap-2 px-4 py-4">
        <div className="grid h-8 w-8 place-items-center rounded-md bg-accent font-black text-bg">
          <Gauge className="h-4 w-4" />
        </div>
        <div className="flex flex-col">
          <span className="text-sm font-bold tracking-widest text-accent">
            ACE COACH
          </span>
          <span className="text-[10px] uppercase tracking-wider text-muted">
            AI Telemetry
          </span>
        </div>
      </div>

      <nav className="flex flex-1 flex-col gap-1 px-2">
        {NAV.map((item) => {
          const active = location === item.to || location.startsWith(`${item.to}/`);
          const Icon = item.icon;
          return (
            <Link
              key={item.to}
              to={item.to}
              className={cn(
                "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                active
                  ? "bg-elevated text-accent"
                  : "text-muted hover:bg-surface hover:text-text",
              )}
            >
              <Icon className="h-4 w-4" />
              <span>{item.label}</span>
              {item.to === "/live" && isLive && (
                <span className="ml-auto race-pulse-dot inline-block h-2 w-2 rounded-full bg-green text-green" />
              )}
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-border px-4 py-3 text-[10px] uppercase tracking-widest text-muted">
        v0.1.0 · local
      </div>
    </aside>
  );
}
