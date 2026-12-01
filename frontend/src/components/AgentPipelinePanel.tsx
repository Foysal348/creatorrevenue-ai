"use client";

import { Bot, CheckCircle2, Clock, Cpu, ShieldAlert } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import type { OptimizationJob } from "@/lib/types";

const AGENT_LABELS: Record<string, string> = {
  audience_agent: "1. Audience Agent (Bot Filter & Segment Diagnosis)",
  pricing_agent: "2. Pricing Agent (Scikit-learn Elasticity + Contextual Bandit)",
  verifier_agent: "3. Verifier Agent (Zyrelyx Margin & Integrity Guardrails)",
  execution_agent: "4. Execution Agent (Simulated A/B Test & Bandit Update)",
};

export function AgentPipelinePanel({
  activeJob,
  polling,
}: {
  activeJob: OptimizationJob | null;
  polling: boolean;
}) {
  const progressValue = !activeJob
    ? 0
    : activeJob.status === "completed"
    ? 100
    : activeJob.status === "awaiting_approval"
    ? 75
    : activeJob.status === "running"
    ? 45
    : 20;

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Cpu className="h-4 w-4 text-emerald-400" />
              LangGraph Multi-Agent Orchestration Trace
            </CardTitle>
            <CardDescription>
              Persistent async job execution with status polling (avoids 120s gateway timeouts)
            </CardDescription>
          </div>
          {activeJob && (
            <div className="flex flex-wrap items-center gap-2">
              <Badge
                variant={
                  activeJob.status === "completed" || activeJob.status === "awaiting_approval"
                    ? "emerald"
                    : activeJob.status === "failed" || activeJob.status === "rejected_by_guardrail"
                    ? "rose"
                    : "sky"
                }
              >
                {polling ? <Clock className="h-3 w-3 animate-spin" /> : <CheckCircle2 className="h-3 w-3" />}
                {activeJob.status}
              </Badge>
              {activeJob.llm_metadata?.model && (
                <Badge variant={activeJob.llm_metadata.fallback_used ? "amber" : "default"}>
                  <Bot className="h-3 w-3" />
                  {activeJob.llm_metadata.model}
                  {activeJob.llm_metadata.fallback_used ? " (fallback)" : ""}
                </Badge>
              )}
            </div>
          )}
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <Progress value={progressValue} />

        {!activeJob ? (
          <div className="rounded-lg border border-dashed border-slate-800 p-6 text-center text-xs text-slate-400">
            Click <strong className="text-slate-200">Run Optimization Cycle</strong> to dispatch the
            Audience → Pricing (Contextual Bandit) → Verifier LangGraph pipeline.
          </div>
        ) : (
          <div className="space-y-2.5">
            {activeJob.error_message && (
              <div className="flex items-center gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
                <ShieldAlert className="h-4 w-4 shrink-0" />
                <span>{activeJob.error_message}</span>
              </div>
            )}
            {activeJob.traces.map((trace) => (
              <div
                key={`${trace.sequence}-${trace.agent_name}`}
                className="rounded-lg border border-slate-800 bg-slate-950/60 p-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-100">
                    {AGENT_LABELS[trace.agent_name] || trace.agent_name}
                  </span>
                  <div className="flex items-center gap-2">
                    <Badge variant={trace.status === "failed_guardrail" ? "amber" : "emerald"}>
                      {trace.status}
                    </Badge>
                    <span className="text-[11px] text-slate-500">{trace.duration_ms}ms</span>
                  </div>
                </div>
                <p className="mt-1.5 text-xs text-slate-300">{trace.summary}</p>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
