"use client";

import { Activity, Play, RotateCcw, ShieldAlert, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { HealthResponse } from "@/lib/types";

interface HeaderStatusBarProps {
  health: HealthResponse | null;
  sessionId: string;
  creatorHandle: string;
  cycleCount: number;
  runningCycle: boolean;
  resetting: boolean;
  onRunCycle: () => void;
  onResetDemo: () => void;
}

export function HeaderStatusBar({
  health,
  sessionId,
  creatorHandle,
  cycleCount,
  runningCycle,
  resetting,
  onRunCycle,
  onResetDemo,
}: HeaderStatusBarProps) {
  const dbOk = health?.database?.connected ?? false;
  const dbDialect = health?.database?.dialect ?? "connecting";

  return (
    <header className="flex flex-col gap-4 border-b border-slate-800/80 pb-5 lg:flex-row lg:items-center lg:justify-between">
      <div className="space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
              <Sparkles className="h-4 w-4" />
            </span>
            <h1 className="text-xl font-bold tracking-tight text-white">CreatorRevenue AI</h1>
          </div>
          <Badge variant="amber">
            <ShieldAlert className="h-3 w-3" />
            SIMULATED STOREFRONT ENVIRONMENT
          </Badge>
          <Badge variant={dbOk ? "emerald" : "rose"}>
            <Activity className="h-3 w-3" />
            {dbOk ? `API Ready · ${dbDialect}` : "Waking Backend..."}
          </Badge>
          {health?.llm && (
            <Badge variant="sky">
              LLM: {health.llm.primary_model} → {health.llm.fallback_model}
            </Badge>
          )}
        </div>
        <p className="text-xs text-slate-400">
          Autonomous Closed-Loop Revenue Optimization for Zyrelyx Creators ·{" "}
          <span className="text-slate-300 font-medium">{creatorHandle}</span> ·{" "}
          Session <code className="rounded bg-slate-800 px-1.5 py-0.5 text-[11px]">{sessionId}</code> ·{" "}
          Completed Cycles: <span className="text-emerald-300 font-semibold">{cycleCount}</span>
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        <Button
          variant="secondary"
          size="md"
          onClick={onResetDemo}
          disabled={resetting || runningCycle}
        >
          <RotateCcw className="h-4 w-4" />
          {resetting ? "Resetting..." : "Reset Demo"}
        </Button>
        <Button
          variant="primary"
          size="md"
          onClick={onRunCycle}
          disabled={runningCycle || resetting}
        >
          <Play className="h-4 w-4" />
          {runningCycle ? "Running Multi-Agent Cycle..." : "Run Optimization Cycle"}
        </Button>
      </div>
    </header>
  );
}
