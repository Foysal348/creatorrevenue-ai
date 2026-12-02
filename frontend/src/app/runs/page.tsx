"use client";

import Link from "next/link";
import { useState } from "react";
import {
  ArrowRight,
  Bot,
  CheckCircle2,
  Clock,
  Cpu,
  Play,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { ApprovalDialog } from "@/components/ApprovalDialog";
import { useDemo } from "@/components/DemoProvider";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import type { FailureCaseResult } from "@/lib/types";
import { formatCents, formatPercent } from "@/lib/utils";

const STAGE_LABELS: Record<string, string> = {
  audience_agent: "Audience / Diagnosis Agent (Observe & Bot Filter)",
  pricing_agent: "Strategy / Pricing Agent (Elasticity + Contextual Bandit)",
  verifier_agent: "Verifier Agent (§06 Bounds, Margin & Evidence Gate)",
  execution_agent: "Execution Agent (Sandbox Apply + Simulated A/B)",
};

export default function RunsPage() {
  const {
    demoState,
    activeJob,
    setActiveJob,
    loadingInitial,
    runningCycle,
    pollingJob,
    submittingDecision,
    runCycle,
    decideProposal,
    triggerFailureCase,
  } = useDemo();

  const [focusSku, setFocusSku] = useState<string>("");
  const [dialogOpen, setDialogOpen] = useState(false);
  const [failureBusy, setFailureBusy] = useState(false);
  const [failureResult, setFailureResult] = useState<FailureCaseResult | null>(null);

  const displayedJob = activeJob || demoState?.recent_jobs[0] || null;
  const activeProposal =
    displayedJob?.proposal ||
    demoState?.proposals.find((p) => p.status === "awaiting_approval") ||
    demoState?.proposals[0] ||
    null;

  const targetProduct =
    demoState?.products.find((p) => p.sku === activeProposal?.target_sku) || null;

  const latestExperiment =
    demoState?.experiments.find((e) => e.proposal_id === activeProposal?.proposal_id) ||
    demoState?.experiments[0] ||
    null;

  const progressValue = !displayedJob
    ? 0
    : displayedJob.status === "completed"
    ? 100
    : displayedJob.status === "awaiting_approval"
    ? 75
    : displayedJob.status === "running"
    ? 45
    : 20;

  const providerLabel = displayedJob?.llm_metadata?.model || "local-policy-engine";
  const isFallback = Boolean(displayedJob?.llm_metadata?.fallback_used);

  const handleConfirmDecision = async (decision: "approve" | "reject") => {
    if (!activeProposal) return;
    const ok = await decideProposal(
      activeProposal.proposal_id,
      decision,
      activeProposal.expected_version
    );
    if (ok) {
      setDialogOpen(false);
    }
  };

  if (loadingInitial && !demoState) {
    return <Card className="h-80 animate-pulse bg-slate-100" />;
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardContent className="p-5 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-base sm:text-lg font-bold text-slate-900">
              AI Optimization Runs & Approval Gate
            </h1>
            <p className="text-xs text-slate-600">
              Asynchronous LangGraph pipeline (`202` + status polling) with explicit provider & fallback labeling
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <label htmlFor="focus-sku-select" className="sr-only">
              Focus product
            </label>
            <select
              id="focus-sku-select"
              value={focusSku}
              onChange={(ev) => setFocusSku(ev.target.value)}
              className="h-9 rounded-lg border border-slate-300 bg-white px-3 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-teal-600"
            >
              <option value="">Auto-select bottleneck SKU</option>
              {(demoState?.products || []).map((prod) => (
                <option key={prod.sku} value={prod.sku}>
                  {prod.name} ({prod.sku})
                </option>
              ))}
            </select>
            <Button
              variant="primary"
              size="md"
              disabled={runningCycle}
              onClick={() => void runCycle(focusSku || undefined)}
            >
              <Play className="h-4 w-4" />
              {runningCycle ? "Running Stages..." : "Run AI Optimization"}
            </Button>
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Cpu className="h-4 w-4 text-teal-600" />
                  Live Stage Timeline
                </CardTitle>
                <CardDescription>
                  Ordered agent trace with latency, rationale, and model provenance
                </CardDescription>
              </div>
              {displayedJob && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge
                    variant={
                      displayedJob.status === "completed" ||
                      displayedJob.status === "awaiting_approval"
                        ? "emerald"
                        : displayedJob.status === "failed" ||
                          displayedJob.status === "rejected_by_guardrail"
                        ? "rose"
                        : "sky"
                    }
                  >
                    {pollingJob ? (
                      <Clock className="h-3 w-3 animate-spin" />
                    ) : (
                      <CheckCircle2 className="h-3 w-3" />
                    )}
                    {displayedJob.status}
                  </Badge>
                  <Badge variant={isFallback ? "amber" : "sky"}>
                    <Bot className="h-3 w-3" />
                    {providerLabel}
                    {isFallback ? " · deterministic fallback" : ""}
                    {typeof displayedJob.llm_metadata?.calls_used === "number"
                      ? ` · ${displayedJob.llm_metadata.calls_used}/${displayedJob.llm_metadata.max_calls ?? 3} calls`
                      : ""}
                  </Badge>
                </div>
              )}
            </div>
          </CardHeader>

          <CardContent className="space-y-4">
            <Progress value={progressValue} />

            {!displayedJob ? (
              <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-6 text-center text-xs text-slate-600">
                No AI run yet. Click <strong>Run AI Optimization</strong> above to observe live
                stages from Audience → Pricing → Verifier.
              </div>
            ) : (
              <div className="space-y-2.5">
                {displayedJob.error_message && (
                  <div className="flex items-center gap-2 rounded-lg border border-rose-300 bg-rose-50 p-3 text-xs text-rose-900">
                    <ShieldAlert className="h-4 w-4 shrink-0" />
                    <span>{displayedJob.error_message}</span>
                  </div>
                )}

                {displayedJob.traces.map((trace) => (
                  <div
                    key={`${trace.sequence}-${trace.agent_name}`}
                    className="rounded-xl border border-slate-200 bg-slate-50 p-3.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-slate-900">
                        {trace.sequence}. {STAGE_LABELS[trace.agent_name] || trace.agent_name}
                      </span>
                      <div className="flex items-center gap-2">
                        <Badge variant={trace.status === "failed_guardrail" ? "amber" : "emerald"}>
                          {trace.status}
                        </Badge>
                        <span className="text-[11px] text-slate-500">{trace.duration_ms}ms</span>
                      </div>
                    </div>
                    <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{trace.summary}</p>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4 text-teal-600" />
                  Proposal & Human Approval Gate
                </CardTitle>
                <CardDescription>
                  Inspect before/after price, margin, and §06 policy checks before applying
                </CardDescription>
              </div>
              {activeProposal && (
                <Badge
                  variant={
                    activeProposal.status === "awaiting_approval"
                      ? "amber"
                      : activeProposal.status === "approved"
                      ? "emerald"
                      : "rose"
                  }
                >
                  {activeProposal.status.replaceAll("_", " ")}
                </Badge>
              )}
            </div>
          </CardHeader>

          <CardContent className="space-y-4">
            {!activeProposal ? (
              <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-6 text-center text-xs text-slate-600">
                Pending proposals appear here once the Verifier Agent clears a bounded recommendation.
              </div>
            ) : (
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="text-[11px] text-slate-500">
                      {activeProposal.target_sku} · {activeProposal.action_type} · Expected v
                      {activeProposal.expected_version}
                    </p>
                    <h3 className="text-sm font-bold text-slate-900">
                      {activeProposal.target_product_name}
                    </h3>
                  </div>
                  <div className="text-right">
                    <div className="text-sm font-bold text-teal-700">
                      {formatCents(activeProposal.current_price_cents)} →{" "}
                      {formatCents(activeProposal.proposed_price_cents)}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      {formatPercent(activeProposal.price_delta_pct, true)} · Confidence{" "}
                      {(activeProposal.confidence * 100).toFixed(0)}%
                    </div>
                  </div>
                </div>

                <p className="text-xs text-slate-600 leading-relaxed">{activeProposal.rationale}</p>

                {activeProposal.status === "awaiting_approval" && (
                  <Button
                    variant="primary"
                    size="md"
                    className="w-full"
                    onClick={() => setDialogOpen(true)}
                  >
                    Review & Approve Change
                  </Button>
                )}
              </div>
            )}

            {latestExperiment && (
              <div className="rounded-xl border border-teal-200 bg-teal-50 p-4 space-y-2 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-teal-900">
                    Simulated A/B Outcome (SIMULATION)
                  </span>
                  <Badge variant="emerald">Winner: {latestExperiment.winner}</Badge>
                </div>
                <p className="text-teal-900">
                  Control {latestExperiment.control_conversions}/{latestExperiment.visitors_per_arm} vs
                  Treatment {latestExperiment.treatment_conversions}/{latestExperiment.visitors_per_arm}{" "}
                  · Creator Net Payout (90%):{" "}
                  <strong>{formatCents(latestExperiment.creator_net_payout_cents)}</strong> (
                  {formatPercent(latestExperiment.rpv_lift_pct, true)} RPV lift, p=
                  {latestExperiment.p_value})
                </p>
                <Link
                  href="/storefront"
                  className="inline-flex items-center gap-1 font-semibold text-teal-800 hover:underline"
                >
                  Inspect Storefront Version & Rollback <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Persisted Run History</CardTitle>
          <CardDescription>Select any prior optimization run in this session to inspect its trace</CardDescription>
        </CardHeader>
        <CardContent>
          {!demoState?.recent_jobs.length ? (
            <p className="text-xs text-slate-500">No persisted runs recorded yet.</p>
          ) : (
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {demoState.recent_jobs.map((job) => (
                <button
                  key={job.job_id}
                  type="button"
                  onClick={() => setActiveJob(job)}
                  className={`rounded-xl border p-3 text-left text-xs transition-colors cursor-pointer ${
                    displayedJob?.job_id === job.job_id
                      ? "border-slate-900 bg-slate-900 text-white"
                      : "border-slate-200 bg-white text-slate-800 hover:bg-slate-50"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 font-semibold">
                    <span className="truncate">{job.job_id}</span>
                    <span>{job.status}</span>
                  </div>
                  <div
                    className={`mt-1 text-[11px] ${
                      displayedJob?.job_id === job.job_id ? "text-slate-300" : "text-slate-500"
                    }`}
                  >
                    {job.traces.length} traces · {job.llm_metadata?.model || "local-policy-engine"}
                  </div>
                </button>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="flex items-center gap-2">
                <ShieldAlert className="h-4 w-4 text-amber-600" />
                Sandbox Guardrail &amp; Failure-Case Demo
              </CardTitle>
              <CardDescription>
                Trigger allowlisted safety tests to verify deterministic policy refusal and audit logging without mutating the storefront
              </CardDescription>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button
                variant="secondary"
                size="sm"
                disabled={failureBusy}
                onClick={async () => {
                  setFailureBusy(true);
                  const res = await triggerFailureCase("forbidden_price");
                  if (res) setFailureResult(res);
                  setFailureBusy(false);
                }}
              >
                Test Forbidden +50% Price
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={failureBusy}
                onClick={async () => {
                  setFailureBusy(true);
                  const res = await triggerFailureCase("stale_version");
                  if (res) setFailureResult(res);
                  setFailureBusy(false);
                }}
              >
                Test Stale Version (409)
              </Button>
            </div>
          </div>
        </CardHeader>
        {failureResult && (
          <CardContent className="space-y-2">
            <Alert variant="warning">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <strong>
                  {failureResult.outcome.replaceAll("_", " ").toUpperCase()} (HTTP{" "}
                  {failureResult.http_equivalent})
                </strong>
                <Badge variant="rose">Audit {failureResult.audit_event_id}</Badge>
              </div>
              <p className="mt-1">{failureResult.feedback}</p>
            </Alert>
          </CardContent>
        )}
      </Card>

      <ApprovalDialog
        open={dialogOpen}
        proposal={activeProposal}
        product={targetProduct}
        submitting={submittingDecision}
        onClose={() => setDialogOpen(false)}
        onConfirm={handleConfirmDecision}
      />
    </div>
  );
}
