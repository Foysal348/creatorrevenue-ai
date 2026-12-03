"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  Bot,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  ChevronUp,
  Clock,
  Cpu,
  Play,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  X,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ApprovalDialog } from "@/components/ApprovalDialog";
import { ColdStartNotice } from "@/components/ColdStartNotice";
import { useDemo } from "@/components/DemoProvider";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import type { AgentTrace, FailureCaseResult, PricingCandidate } from "@/lib/types";
import { formatCents, formatPercent } from "@/lib/utils";

type StageKey = "observe" | "diagnose" | "propose" | "verify" | "approve" | "apply" | "measure";
type StageStatus = "pending" | "running" | "done" | "failed" | "fallback";

interface PipelineNode {
  key: StageKey;
  label: string;
  shortDesc: string;
  status: StageStatus;
  headline: string;
  trace?: AgentTrace;
}

const STATUS_STYLES: Record<StageStatus, string> = {
  done: "border-[#009E73] bg-emerald-50/70 text-slate-900",
  running: "border-[#0072B2] bg-sky-50 text-slate-900 ring-2 ring-[#0072B2]/20",
  fallback: "border-[#E69F00] bg-amber-50 text-slate-900",
  failed: "border-[#D55E00] bg-rose-50 text-slate-900",
  pending: "border-slate-200 bg-slate-50 text-slate-500",
};

const STATUS_BADGE: Record<StageStatus, "emerald" | "sky" | "amber" | "rose" | "default"> = {
  done: "emerald",
  running: "sky",
  fallback: "amber",
  failed: "rose",
  pending: "default",
};

const CHECK_LABELS: Record<string, string> = {
  positive_and_within_configured_bounds: "Positive & within product bounds",
  price_change_within_15pct_of_current: "Single step within ±15%",
  discount_within_20pct_of_baseline: "Discount within 20% of baseline",
  contribution_margin_at_least_20pct: "Net margin at least 20%",
  no_deceptive_or_inflated_analytics_claims: "No deceptive or inflated claims",
  minimum_confidence_threshold: "Minimum confidence threshold",
  sufficient_sample_support: "Sufficient clean sample support",
};

export default function RunsPage() {
  const {
    demoState,
    activeJob,
    setActiveJob,
    loadingInitial,
    slowLoading,
    runningCycle,
    submittingDecision,
    rollingBackActionId,
    runCycle,
    decideProposal,
    rollbackStorefront,
    triggerFailureCase,
    refreshWorkspace,
  } = useDemo();

  const [focusSku, setFocusSku] = useState<string>("");
  const [dialogOpen, setDialogOpen] = useState(false);
  const [failureBusy, setFailureBusy] = useState(false);
  const [failureResult, setFailureResult] = useState<FailureCaseResult | null>(null);
  const [rollbackFeedback, setRollbackFeedback] = useState<string | null>(null);
  const [selectedStage, setSelectedStage] = useState<StageKey>("propose");
  const [showTechnicalDetails, setShowTechnicalDetails] = useState(false);
  const [showApprovalRationale, setShowApprovalRationale] = useState(false);
  const [showHistorySection, setShowHistorySection] = useState(false);
  const [showFailureDemo, setShowFailureDemo] = useState(true);

  const displayedJob = activeJob || demoState?.recent_jobs[0] || null;
  const activeProposal =
    displayedJob?.proposal ||
    demoState?.proposals.find((p) => p.status === "awaiting_approval") ||
    demoState?.proposals[0] ||
    null;

  const targetProduct =
    demoState?.products.find((p) => p.sku === activeProposal?.target_sku) || null;

  // Prevent Cycle #2 state bleed from earlier cycles while awaiting approval
  const latestExperiment = activeProposal
    ? demoState?.experiments.find((e) => e.proposal_id === activeProposal.proposal_id) || null
    : demoState?.experiments[0] || null;

  useEffect(() => {
    setRollbackFeedback(null);
  }, [displayedJob?.job_id]);

  useEffect(() => {
    if (activeProposal?.status === "awaiting_approval") {
      setSelectedStage("approve");
    }
  }, [activeProposal?.proposal_id, activeProposal?.status]);

  const matchingAction =
    demoState?.actions.find(
      (a) =>
        a.proposal_id === activeProposal?.proposal_id &&
        a.action_type === "apply"
    ) || null;

  const audienceTrace = displayedJob?.traces.find((t) => t.agent_name === "audience_agent");
  const pricingTrace = displayedJob?.traces.find((t) => t.agent_name === "pricing_agent");
  const verifierTrace = displayedJob?.traces.find((t) => t.agent_name === "verifier_agent");
  const executionTrace = displayedJob?.traces.find((t) => t.agent_name === "execution_agent");

  const llmProvider = displayedJob?.llm_metadata?.provider;
  const isLiveGemini = llmProvider === "gemini";
  const isOfflineFallback = Boolean(displayedJob) && !isLiveGemini;
  const providerLabel = displayedJob?.llm_metadata?.model || "local-policy-engine";

  const diagPayload = (audienceTrace?.payload?.diagnosis as Record<string, unknown> | undefined) || {};
  const pricingPayload = (pricingTrace?.payload as Record<string, unknown> | undefined) || {};
  const verifierPayload =
    (verifierTrace?.payload?.verification as Record<string, unknown> | undefined) || {};

  const approveStatus: StageStatus = !activeProposal
    ? runningCycle
      ? "pending"
      : "pending"
    : activeProposal.status === "awaiting_approval"
    ? "running"
    : activeProposal.status === "approved"
    ? "done"
    : "failed";

  const nodes: PipelineNode[] = [
    {
      key: "observe",
      label: "1. Observe",
      shortDesc: audienceTrace
        ? `${String(diagPayload.bot_clicks_excluded ?? 0)} bots filtered`
        : "Read funnel",
      status: audienceTrace ? "done" : runningCycle ? "running" : "pending",
      headline: audienceTrace
        ? `Filtered ${String(diagPayload.bot_clicks_excluded ?? 0)} synthetic bot clicks from ${String(diagPayload.target_product_name || "catalog")} before scoring demand.`
        : "Run an optimization cycle to observe clean storefront traffic.",
      trace: audienceTrace,
    },
    {
      key: "diagnose",
      label: "2. Diagnose",
      shortDesc: audienceTrace
        ? `${String(diagPayload.organic_conversion_rate_pct ?? 0)}% clean CVR`
        : "Find leak",
      status: audienceTrace ? (isOfflineFallback ? "fallback" : "done") : "pending",
      headline: audienceTrace
        ? `${String(diagPayload.target_product_name || "Target product")} converts at ${String(diagPayload.organic_conversion_rate_pct ?? 0)}% with highest opportunity among ${String(diagPayload.target_segment || "learners").replaceAll("_", " ")}.`
        : "Audience agent diagnoses which product has the clearest conversion bottleneck.",
      trace: audienceTrace,
    },
    {
      key: "propose",
      label: "3. Propose",
      shortDesc: activeProposal
        ? `${formatPercent(activeProposal.price_delta_pct, true)} step`
        : "Score arms",
      status: pricingTrace ? (isOfflineFallback ? "fallback" : "done") : "pending",
      headline: activeProposal
        ? activeProposal.action_type === "NO_CHANGE"
          ? `We recommend holding ${activeProposal.target_product_name} at ${formatCents(activeProposal.current_price_cents)} while gathering more data.`
          : `We proposed ${activeProposal.price_delta_pct < 0 ? "lowering" : "raising"} ${activeProposal.target_product_name} by ${Math.abs(activeProposal.price_delta_pct)}% (${formatCents(activeProposal.current_price_cents)} → ${formatCents(activeProposal.proposed_price_cents)}) to test demand.`
        : "Pricing agent evaluates 5 safe price moves using history and contextual bandit scoring.",
      trace: pricingTrace,
    },
    {
      key: "verify",
      label: "4. Verify",
      shortDesc: verifierTrace
        ? verifierTrace.status === "passed"
          ? "Checks passed"
          : "Blocked"
        : "Safety gate",
      status: verifierTrace
        ? verifierTrace.status === "passed"
          ? "done"
          : "failed"
        : "pending",
      headline: verifierTrace
        ? verifierTrace.status === "passed"
          ? `Safety checks passed: price move within ±15% and profit margin stays at ${(Number(verifierPayload.contribution_margin_bps || 0) / 100).toFixed(1)}% (above 20% floor).`
          : "Safety gate blocked this proposal and requested a safer candidate."
        : "Deterministic safety gate checks margin floor, price step limits, and deceptive claims.",
      trace: verifierTrace,
    },
    {
      key: "approve",
      label: "5. Approve",
      shortDesc:
        approveStatus === "done"
          ? "Creator approved"
          : approveStatus === "running"
          ? "Needs your click"
          : approveStatus === "failed"
          ? "Rejected"
          : "Human gate",
      status: approveStatus,
      headline: activeProposal
        ? activeProposal.status === "awaiting_approval"
          ? `Ready for your decision: change ${activeProposal.target_product_name} from ${formatCents(activeProposal.current_price_cents)} to ${formatCents(activeProposal.proposed_price_cents)}.`
          : activeProposal.status === "approved"
          ? `Creator approved changing ${activeProposal.target_product_name} to ${formatCents(activeProposal.proposed_price_cents)}.`
          : `Proposal was not applied (${activeProposal.status.replaceAll("_", " ")}).`
        : "Nothing changes on the storefront until the creator explicitly approves.",
    },
    {
      key: "apply",
      label: "6. Apply",
      shortDesc: matchingAction ? `Saved v${matchingAction.after_version}` : "Versioned update",
      status: matchingAction ? "done" : "pending",
      headline: matchingAction
        ? `Updated sandbox storefront from v${matchingAction.before_version} to v${matchingAction.after_version} with full rollback history.`
        : "Approved changes create an immutable new storefront version snapshot.",
      trace: executionTrace,
    },
    {
      key: "measure",
      label: "7. Measure",
      shortDesc: latestExperiment
        ? `${formatPercent(latestExperiment.rpv_lift_pct, true)} RPV`
        : "A/B readout",
      status: latestExperiment ? "done" : "pending",
      headline: latestExperiment
        ? `Simulated test completed across ${latestExperiment.visitors_per_arm} visitors per group (${latestExperiment.control_conversions} vs ${latestExperiment.treatment_conversions} purchases).`
        : "Controlled simulated A/B test measures revenue impact and updates bandit learning.",
      trace: executionTrace,
    },
  ];

  const activeNode = nodes.find((n) => n.key === selectedStage) || nodes[2];

  const completedNodesCount = nodes.filter(
    (n) => n.status === "done" || n.status === "fallback"
  ).length;
  const progressValue = displayedJob ? Math.round((completedNodesCount / nodes.length) * 100) : 0;

  const handleConfirmDecision = async (decision: "approve" | "reject") => {
    if (!activeProposal) return;
    const ok = await decideProposal(
      activeProposal.proposal_id,
      decision,
      activeProposal.expected_version
    );
    if (ok) {
      setDialogOpen(false);
      setSelectedStage("measure");
    }
  };

  if (loadingInitial && !demoState) {
    return slowLoading ? <ColdStartNotice /> : <Card className="h-80 animate-pulse bg-slate-100" />;
  }

  if (!demoState) {
    return (
      <Card>
        <CardContent className="p-8 text-center space-y-3">
          <p className="text-sm text-slate-700">Unable to load AI Runs workspace.</p>
          <Button variant="primary" size="sm" onClick={refreshWorkspace}>
            Retry Connection
          </Button>
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardContent className="p-5 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-base sm:text-lg font-bold text-slate-900">
              AI Optimization Pipeline &amp; Approval Gate
            </h1>
            <p className="text-xs text-slate-600">
              Click any stage below to inspect the plain-English decision or expand underlying evidence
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
              <option value="">Auto-pick bottleneck product</option>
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
              onClick={() => {
                setRollbackFeedback(null);
                setSelectedStage("propose");
                void runCycle(focusSku || undefined);
              }}
            >
              <Play className="h-4 w-4" />
              {runningCycle ? "Running Pipeline..." : "Run AI Optimization"}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Hero Visual: 7-Stage Horizontal Pipeline Diagram */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Cpu className="h-4 w-4 text-[#0072B2]" />
                Closed-Loop Decision Pipeline
              </CardTitle>
              <CardDescription>
                Live progress across all 7 stages ({completedNodesCount}/7 stages completed)
              </CardDescription>
            </div>
            {displayedJob && (
              <div className="flex flex-wrap items-center gap-1.5">
                <Badge variant={isOfflineFallback ? "amber" : "emerald"}>
                  <Bot className="h-3 w-3" />
                  {isLiveGemini ? `Live Gemini · ${providerLabel}` : `${providerLabel} · deterministic policy`}
                </Badge>
              </div>
            )}
          </div>
        </CardHeader>

        <CardContent className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500">
            <Progress value={progressValue} className="flex-1 min-w-[160px]" />
            <div className="flex flex-wrap items-center gap-3">
              <span className="inline-flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-[#009E73]" /> Done
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-[#0072B2]" /> Running
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-[#E69F00]" /> Fallback
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-[#D55E00]" /> Failed
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-slate-300" /> Pending
              </span>
            </div>
          </div>

          <div className="overflow-x-auto pb-2">
            <div className="flex items-stretch gap-2 min-w-[780px] pt-1">
              {nodes.map((node, idx) => {
                const isSelected = node.key === selectedStage;
                return (
                  <div key={node.key} className="flex items-center gap-1.5 flex-1">
                    <button
                      type="button"
                      onClick={() => setSelectedStage(node.key)}
                      className={`w-full text-left rounded-xl border-2 p-3 transition-all duration-150 cursor-pointer hover:-translate-y-0.5 ${
                        STATUS_STYLES[node.status]
                      } ${isSelected ? "ring-2 ring-slate-900 shadow-sm" : "hover:shadow-xs"}`}
                    >
                      <div className="flex items-center justify-between gap-1">
                        <span className="text-[11px] font-bold">{node.label}</span>
                        {node.status === "done" ? (
                          <CheckCircle2 className="h-3.5 w-3.5 text-[#009E73] shrink-0" />
                        ) : node.status === "running" ? (
                          <span className="relative flex h-3 w-3 shrink-0 items-center justify-center">
                            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#0072B2] opacity-60" />
                            <Clock className="relative h-3 w-3 text-[#0072B2]" />
                          </span>
                        ) : node.status === "fallback" ? (
                          <AlertTriangle className="h-3.5 w-3.5 text-[#E69F00] shrink-0" />
                        ) : node.status === "failed" ? (
                          <X className="h-3.5 w-3.5 text-[#D55E00] shrink-0" />
                        ) : (
                          <span className="h-2.5 w-2.5 rounded-full bg-slate-300 shrink-0" />
                        )}
                      </div>
                      <p className="mt-1 text-[11px] font-medium truncate tabular-nums">
                        {node.shortDesc}
                      </p>
                      <Badge variant={STATUS_BADGE[node.status]} className="mt-2">
                        {node.status}
                      </Badge>
                    </button>
                    {idx < nodes.length - 1 && (
                      <div className="flex items-center shrink-0" aria-hidden="true">
                        <div className="relative h-0.5 w-4 overflow-hidden rounded-full bg-slate-200">
                          {(node.status === "done" || node.status === "running") && (
                            <span
                              className={`energy-beam-pulse absolute inset-y-0 left-0 w-2.5 rounded-full ${
                                node.status === "running" ? "bg-[#0072B2]" : "bg-[#009E73]"
                              }`}
                            />
                          )}
                        </div>
                        <ChevronRight
                          className={`-ml-1 h-3.5 w-3.5 ${
                            node.status === "done"
                              ? "text-[#009E73]"
                              : node.status === "running"
                              ? "text-[#0072B2]"
                              : "text-slate-400"
                          }`}
                        />
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          {displayedJob?.error_message && (
            <Alert variant="error">
              <ShieldAlert className="h-4 w-4 inline mr-1.5" />
              {displayedJob.error_message}
            </Alert>
          )}

          {/* Selected Stage Focused Summary + Collapsible Technical Evidence */}
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="space-y-0.5">
                <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  Selected Stage · {activeNode.label}
                </span>
                <p className="text-sm font-semibold text-slate-900">{activeNode.headline}</p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {activeNode.key === "approve" && activeProposal?.status === "awaiting_approval" && (
                  <Button variant="primary" size="sm" onClick={() => setDialogOpen(true)}>
                    Open Approval Modal
                  </Button>
                )}
                {activeNode.trace && (
                  <Button
                    variant="secondary"
                    size="sm"
                    aria-expanded={showTechnicalDetails}
                    onClick={() => setShowTechnicalDetails((v) => !v)}
                  >
                    {showTechnicalDetails ? (
                      <>
                        <ChevronUp className="h-3.5 w-3.5" />
                        Hide Evidence
                      </>
                    ) : (
                      <>
                        <ChevronDown className="h-3.5 w-3.5" />
                        Inspect Evidence
                      </>
                    )}
                  </Button>
                )}
              </div>
            </div>

            {showTechnicalDetails && activeNode.trace && (
              <div className="rounded-lg border border-slate-200 bg-white p-3 text-xs space-y-3">
                <p className="text-slate-600">{activeNode.trace.summary}</p>
                {activeNode.key === "propose" &&
                  Array.isArray(pricingPayload.candidates) &&
                  pricingPayload.candidates.length > 0 && (
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-[11px]">
                        <thead>
                          <tr className="border-b border-slate-200 text-slate-500">
                            <th className="py-1.5 pr-2 font-medium">Strategy</th>
                            <th className="py-1.5 pr-2 font-medium">Price</th>
                            <th className="py-1.5 pr-2 font-medium">Change</th>
                            <th className="py-1.5 pr-2 font-medium">Projected Lift</th>
                            <th className="py-1.5 pr-2 font-medium">UCB</th>
                            <th className="py-1.5 font-medium">TS</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {(pricingPayload.candidates as PricingCandidate[]).map((cand) => (
                            <tr
                              key={cand.arm_id}
                              className={cand.selected ? "bg-emerald-50 font-semibold" : ""}
                            >
                              <td className="py-1.5 pr-2 whitespace-nowrap">
                                {cand.label}
                                {cand.selected ? " ✓" : ""}
                              </td>
                              <td className="py-1.5 pr-2 font-mono">
                                {formatCents(cand.proposed_price_cents)}
                              </td>
                              <td className="py-1.5 pr-2 font-mono">
                                {formatPercent(cand.price_delta_pct, true)}
                              </td>
                              <td className="py-1.5 pr-2 font-mono">
                                {formatPercent(cand.expected_rpv_lift_pct, true)}
                              </td>
                              <td className="py-1.5 pr-2 font-mono">{cand.ucb_score.toFixed(3)}</td>
                              <td className="py-1.5 font-mono">{cand.thompson_sample.toFixed(3)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}

                {activeNode.key === "verify" && Boolean(verifierPayload.checks) && (
                  <div className="grid gap-1.5 sm:grid-cols-2 text-[11px]">
                    {Object.entries(verifierPayload.checks as Record<string, boolean>).map(
                      ([key, ok]) => (
                        <div key={key} className="flex items-center gap-1.5">
                          {ok ? (
                            <Check className="h-3.5 w-3.5 text-[#009E73] shrink-0" />
                          ) : (
                            <X className="h-3.5 w-3.5 text-[#D55E00] shrink-0" />
                          )}
                          <span>{CHECK_LABELS[key] || key.replaceAll("_", " ")}</span>
                        </div>
                      )
                    )}
                  </div>
                )}

                {activeNode.key !== "propose" && activeNode.key !== "verify" && (
                  <pre className="overflow-x-auto text-[10px] text-slate-600">
                    {JSON.stringify(activeNode.trace.payload, null, 2)}
                  </pre>
                )}
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Decision Action + A/B Outcome Summary */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4 text-[#009E73]" />
                  Creator Approval Gate
                </CardTitle>
                <CardDescription>
                  {activeProposal
                    ? `${activeProposal.target_product_name}: ${formatCents(activeProposal.current_price_cents)} → ${formatCents(activeProposal.proposed_price_cents)} (${formatPercent(activeProposal.price_delta_pct, true)})`
                    : "Run a cycle to generate a safe pricing recommendation"}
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

          <CardContent className="space-y-3">
            {!activeProposal ? (
              <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-5 text-center text-xs text-slate-600">
                No pending recommendation yet.
              </div>
            ) : (
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3">
                <div className="flex items-baseline justify-between gap-2">
                  <span className="text-sm font-bold text-slate-900">
                    {activeProposal.target_product_name}
                  </span>
                  <span className="text-sm font-bold text-[#009E73]">
                    {formatCents(activeProposal.current_price_cents)} →{" "}
                    {formatCents(activeProposal.proposed_price_cents)}
                  </span>
                </div>
                <p className="text-xs font-medium text-slate-800 leading-relaxed">
                  {activeProposal.action_type === "NO_CHANGE"
                    ? `Hold current price for ${activeProposal.target_product_name} at ${formatCents(activeProposal.current_price_cents)} while gathering more visitor data.`
                    : `We propose ${activeProposal.price_delta_pct < 0 ? "lowering" : "raising"} ${activeProposal.target_product_name} by ${Math.abs(activeProposal.price_delta_pct).toFixed(1)}% (${formatCents(activeProposal.current_price_cents)} → ${formatCents(activeProposal.proposed_price_cents)}) to test demand safely.`}
                </p>
                <div>
                  <button
                    type="button"
                    aria-expanded={showApprovalRationale}
                    onClick={() => setShowApprovalRationale((v) => !v)}
                    className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-600 hover:text-slate-900 cursor-pointer"
                  >
                    {showApprovalRationale ? (
                      <>
                        <ChevronUp className="h-3.5 w-3.5" />
                        Hide Technical Rationale
                      </>
                    ) : (
                      <>
                        <ChevronDown className="h-3.5 w-3.5" />
                        Inspect Technical Rationale
                      </>
                    )}
                  </button>
                  {showApprovalRationale && (
                    <p className="mt-1.5 rounded-lg border border-slate-200 bg-white p-2.5 text-[11px] text-slate-600 leading-relaxed">
                      {activeProposal.rationale}
                    </p>
                  )}
                </div>
                {activeProposal.status === "awaiting_approval" && (
                  <Button
                    variant="primary"
                    size="md"
                    className="w-full"
                    onClick={() => setDialogOpen(true)}
                  >
                    Review &amp; Approve Change
                  </Button>
                )}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Simulated A/B Outcome</CardTitle>
              <CardDescription>
                Comparing Control vs New Price across {latestExperiment?.visitors_per_arm ?? 500} visits per arm
              </CardDescription>
            </div>
          </CardHeader>

          <CardContent className="space-y-3 text-xs">
            {!latestExperiment ? (
              <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-5 text-center text-slate-600">
                Approve a recommendation to run the controlled simulated A/B test.
              </div>
            ) : (
              (() => {
                const isSig = latestExperiment.p_value < 0.05;
                const treatmentWon = latestExperiment.winner === "treatment";
                const controlWon = latestExperiment.winner === "control";
                const outcomeLabel = treatmentWon
                  ? "Winner: New Price"
                  : controlWon
                  ? "Winner: Original Price"
                  : "Inconclusive — not enough evidence";
                const outcomeVariant = treatmentWon
                  ? "emerald"
                  : controlWon
                  ? "rose"
                  : "amber";

                const expProposal =
                  demoState?.proposals.find((p) => p.proposal_id === latestExperiment.proposal_id) ||
                  activeProposal;
                const expProduct =
                  demoState?.products.find((p) => p.sku === expProposal?.target_sku) ||
                  targetProduct;
                const unitCostCents = expProduct?.cost_cents ?? 300;
                const controlNetContribCents =
                  latestExperiment.control_gross_cents -
                  Math.round(latestExperiment.control_gross_cents * 0.1) -
                  Math.round(latestExperiment.control_gross_cents * 0.02) -
                  latestExperiment.control_conversions * unitCostCents;

                const abChartData = [
                  {
                    group: "Original",
                    netDollars: Number((controlNetContribCents / 100).toFixed(2)),
                    color: "#0072B2",
                  },
                  {
                    group: "New Price",
                    netDollars: Number((latestExperiment.net_contribution_cents / 100).toFixed(2)),
                    color: "#009E73",
                  },
                ];

                return (
                  <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-slate-900 tabular-nums">
                        Creator Net Contribution:{" "}
                        {formatCents(latestExperiment.net_contribution_cents)}
                      </span>
                      <Badge variant={outcomeVariant}>{outcomeLabel}</Badge>
                    </div>

                    <div className="h-32 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart
                          data={abChartData}
                          margin={{ top: 6, right: 12, left: -8, bottom: 4 }}
                        >
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis dataKey="group" fontSize={10} stroke="#475569" interval={0} height={30} />
                          <YAxis
                            fontSize={11}
                            stroke="#475569"
                            tickFormatter={(val: number) => `$${val}`}
                          />
                          <Tooltip
                            contentStyle={{
                              borderRadius: "12px",
                              border: "1px solid #e2e8f0",
                              boxShadow: "0 10px 25px -10px rgba(15,23,42,0.15)",
                              fontSize: "12px",
                            }}
                          />
                          <Bar
                            dataKey="netDollars"
                            name="Net Contribution ($)"
                            radius={[6, 6, 0, 0]}
                            isAnimationActive={false}
                          >
                            {abChartData.map((entry) => (
                              <Cell key={entry.group} fill={entry.color} />
                            ))}
                          </Bar>
                        </BarChart>
                      </ResponsiveContainer>
                    </div>

                    <div className="grid grid-cols-2 gap-2.5 tabular-nums">
                      <div className="rounded-lg border border-slate-200 bg-white p-2.5">
                        <span className="text-[11px] text-slate-500 block">Original Price</span>
                        <span className="text-sm font-bold text-slate-900">
                          {latestExperiment.control_conversions}/{latestExperiment.visitors_per_arm} sales
                        </span>
                        <span className="text-[11px] text-slate-600 block">
                          {formatCents(controlNetContribCents)} net ·{" "}
                          {formatCents(latestExperiment.control_gross_cents)} gross
                        </span>
                      </div>
                      <div className="rounded-lg border border-slate-200 bg-white p-2.5">
                        <span className="text-[11px] text-slate-500 block">New Price</span>
                        <span className="text-sm font-bold text-slate-900">
                          {latestExperiment.treatment_conversions}/{latestExperiment.visitors_per_arm} sales
                        </span>
                        <span className="text-[11px] text-slate-600 block">
                          {formatCents(latestExperiment.net_contribution_cents)} net ·{" "}
                          {formatCents(latestExperiment.treatment_gross_cents)} gross
                        </span>
                      </div>
                    </div>
                    <div className="flex items-center justify-between text-[11px] text-slate-600 tabular-nums">
                      <span>
                        Net contribution/visit change: {formatPercent(latestExperiment.rpv_lift_pct, true)} (p=
                        {latestExperiment.p_value})
                      </span>
                      <Link
                        href="/storefront"
                        className="inline-flex items-center gap-1 font-semibold text-[#0072B2] hover:underline"
                      >
                        Storefront <ArrowRight className="h-3 w-3" />
                      </Link>
                    </div>

                    {(() => {
                      const belowControl =
                        latestExperiment.winner === "control" ||
                        latestExperiment.rpv_lift_pct <= 0;

                      const expAction =
                        demoState?.actions.find(
                          (a) =>
                            a.proposal_id === latestExperiment.proposal_id &&
                            a.action_type === "apply"
                        ) || matchingAction;

                      const canRollback =
                        expAction &&
                        expAction.status === "applied" &&
                        expAction.after_version === demoState?.current_version;

                      const alreadyRolledBack =
                        expAction?.status === "rolled_back" || Boolean(rollbackFeedback);

                      return (
                        <div
                          className={`rounded-xl border p-3.5 space-y-2 ${
                            alreadyRolledBack
                              ? "border-emerald-300 bg-emerald-50/80"
                              : belowControl
                              ? "border-amber-300 bg-amber-50/80"
                              : "border-emerald-300 bg-emerald-50/80"
                          }`}
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div>
                              <span className="text-[10px] font-semibold uppercase tracking-wide text-slate-600 block">
                                Closed-Loop Agent Recommendation
                              </span>
                              <p className="text-xs font-bold text-slate-900">
                                {alreadyRolledBack
                                  ? "Rolled back cleanly — storefront restored to prior version"
                                  : belowControl
                                  ? "Measured result below control → recommend rollback"
                                  : "Keep change; bandit posterior updated"}
                              </p>
                            </div>
                            {!alreadyRolledBack && belowControl && canRollback && expAction && (
                              <Button
                                variant="danger"
                                size="sm"
                                disabled={rollingBackActionId === expAction.action_id}
                                onClick={async () => {
                                  setRollbackFeedback(null);
                                  const res = await rollbackStorefront(expAction.action_id);
                                  if (res) {
                                    setRollbackFeedback(
                                      `Rolled back to v${res.restoredFrom} (saved as Storefront v${res.afterVersion}).`
                                    );
                                  }
                                }}
                              >
                                <RotateCcw className="h-3.5 w-3.5" />
                                {rollingBackActionId === expAction.action_id
                                  ? "Rolling Back..."
                                  : `Approve Rollback to v${expAction.before_version}`}
                              </Button>
                            )}
                          </div>
                          {!alreadyRolledBack && !belowControl && (
                            <p className="text-[11px] text-emerald-900">
                              {isSig
                                ? "Statistically clear lift confirmed; pricing posterior reinforced."
                                : "Positive trend observed; posterior updated while collecting additional visits."}
                            </p>
                          )}
                          {rollbackFeedback && (
                            <p className="text-[11px] font-medium text-[#0072B2]">
                              {rollbackFeedback}
                            </p>
                          )}
                        </div>
                      );
                    })()}
                  </div>
                );
              })()
            )}
          </CardContent>
        </Card>
      </div>

      {/* Collapsible Run History & Safety Failure Demo */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div>
                <CardTitle className="text-sm">Run History ({demoState?.recent_jobs.length ?? 0})</CardTitle>
                <CardDescription>Switch between past cycles in this session</CardDescription>
              </div>
              <Button
                variant="secondary"
                size="sm"
                aria-expanded={showHistorySection}
                onClick={() => setShowHistorySection((v) => !v)}
              >
                {showHistorySection ? "Hide" : "Show"}
              </Button>
            </div>
          </CardHeader>
          {showHistorySection && (
            <CardContent className="space-y-2">
              {!demoState?.recent_jobs.length ? (
                <p className="text-xs text-slate-500">No persisted runs recorded yet.</p>
              ) : (
                demoState.recent_jobs.map((job) => (
                  <button
                    key={job.job_id}
                    type="button"
                    onClick={() => setActiveJob(job)}
                    className={`w-full rounded-lg border p-2.5 text-left text-xs transition-colors cursor-pointer flex items-center justify-between ${
                      displayedJob?.job_id === job.job_id
                        ? "border-slate-900 bg-slate-900 text-white"
                        : "border-slate-200 bg-white text-slate-800 hover:bg-slate-50"
                    }`}
                  >
                    <span className="font-mono truncate">{job.job_id}</span>
                    <span>{job.status}</span>
                  </button>
                ))
              )}
            </CardContent>
          )}
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div>
                <CardTitle className="text-sm flex items-center gap-1.5">
                  <ShieldAlert className="h-4 w-4 text-[#E69F00]" />
                  Safety Refusal Tests
                </CardTitle>
                <CardDescription>Verify policy blocks without changing prices</CardDescription>
              </div>
              <Button
                variant="secondary"
                size="sm"
                aria-expanded={showFailureDemo}
                onClick={() => setShowFailureDemo((v) => !v)}
              >
                {showFailureDemo ? "Hide" : "Open Tests"}
              </Button>
            </div>
          </CardHeader>
          {showFailureDemo && (
            <CardContent className="space-y-3">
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
              {failureResult && (
                <Alert variant="warning">
                  <strong>
                    {failureResult.outcome.replaceAll("_", " ").toUpperCase()} (HTTP{" "}
                    {failureResult.http_equivalent})
                  </strong>
                  <p className="mt-1">{failureResult.feedback}</p>
                </Alert>
              )}
            </CardContent>
          )}
        </Card>
      </div>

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
