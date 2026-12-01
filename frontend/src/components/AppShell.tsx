"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  Cpu,
  Layers,
  LayoutDashboard,
  Play,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useDemo } from "@/components/DemoProvider";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/runs", label: "AI Runs", icon: Cpu },
  { href: "/storefront", label: "Storefront", icon: Layers },
  { href: "/benchmark", label: "Benchmark", icon: BarChart3 },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const {
    sessionId,
    health,
    demoState,
    runningCycle,
    resetting,
    error,
    refreshWorkspace,
    runCycle,
    resetDemo,
  } = useDemo();

  const dbOk = health?.database?.connected ?? false;
  const dbDialect = health?.database?.dialect ?? "connecting";

  const handleHeroRun = async () => {
    if (pathname !== "/runs") {
      router.push("/runs");
    }
    await runCycle();
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto max-w-7xl px-4 py-3 sm:px-6 lg:px-8 space-y-3">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <Link href="/" className="flex items-center gap-2">
                  <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-teal-400">
                    <Sparkles className="h-4 w-4" />
                  </span>
                  <span className="text-base sm:text-lg font-bold tracking-tight text-slate-900">
                    CreatorRevenue AI
                  </span>
                </Link>
                <Badge variant="amber">
                  <ShieldAlert className="h-3 w-3" />
                  SIMULATION · {demoState?.creator_profile.handle || "LearnLab"}
                </Badge>
                <Badge variant={dbOk ? "emerald" : "rose"}>
                  <Activity className="h-3 w-3" />
                  {dbOk ? `API Ready (${dbDialect})` : "Connecting..."}
                </Badge>
                {demoState && (
                  <Badge variant="sky">Storefront v{demoState.current_version}</Badge>
                )}
              </div>
              <p className="text-[11px] text-slate-500">
                Zyrelyx Creator Revenue OS · Session{" "}
                <code className="rounded bg-slate-100 px-1.5 py-0.5 text-slate-700">
                  {sessionId || "initializing"}
                </code>{" "}
                · Cycles: <strong className="text-slate-700">{demoState?.creator_profile.cycle_count ?? 0}</strong>
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                onClick={resetDemo}
                disabled={resetting || runningCycle}
              >
                <RotateCcw className="h-3.5 w-3.5" />
                {resetting ? "Resetting..." : "Reset Demo"}
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={handleHeroRun}
                disabled={runningCycle || resetting}
              >
                <Play className="h-3.5 w-3.5" />
                {runningCycle ? "Running..." : "Run AI Optimization"}
              </Button>
            </div>
          </div>

          <nav
            aria-label="Primary navigation"
            className="flex items-center gap-1 overflow-x-auto pb-0.5"
          >
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors whitespace-nowrap",
                    active
                      ? "bg-slate-900 text-white"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  )}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8 space-y-6">
        {demoState?.simulation_notice && (
          <Alert variant="warning">
            <strong>SIMULATION Notice:</strong> {demoState.simulation_notice}
          </Alert>
        )}

        {error && (
          <Alert variant="error" className="flex flex-wrap items-center justify-between gap-3">
            <span>
              <strong>Gateway Error:</strong> {error}
            </span>
            <Button variant="secondary" size="sm" onClick={refreshWorkspace}>
              <RefreshCw className="h-3.5 w-3.5" />
              Retry
            </Button>
          </Alert>
        )}

        {children}
      </main>
    </div>
  );
}
