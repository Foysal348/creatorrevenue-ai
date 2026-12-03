"use client";

import { useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  Cpu,
  Eye,
  Layers,
  Play,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  UserCheck,
  X,
} from "lucide-react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import type { AgentTrace } from "@/lib/types";

export type StageKey =
  | "observe"
  | "diagnose"
  | "propose"
  | "verify"
  | "approve"
  | "apply"
  | "measure";
export type StageStatus = "pending" | "running" | "done" | "failed" | "fallback";

export interface PipelineNode {
  key: StageKey;
  label: string;
  shortDesc: string;
  status: StageStatus;
  headline: string;
  trace?: AgentTrace;
}

interface AnimatedDecisionPipelineProps {
  nodes: PipelineNode[];
  selectedStage: StageKey;
  onSelectStage: (stage: StageKey) => void;
  completedNodesCount: number;
  progressValue: number;
  displayedJobExists: boolean;
  isLiveGemini: boolean;
  isOfflineFallback: boolean;
  providerLabel: string;
  errorMessage?: string | null;
  showApproveButton: boolean;
  onOpenApprovalModal: () => void;
  showTechnicalDetails: boolean;
  onToggleTechnicalDetails: () => void;
  technicalEvidenceContent?: React.ReactNode;
}

const STAGE_ICONS: Record<StageKey, React.ComponentType<{ className?: string }>> = {
  observe: Eye,
  diagnose: Activity,
  propose: Sparkles,
  verify: ShieldCheck,
  approve: UserCheck,
  apply: Layers,
  measure: BarChart3,
};

const NODE_CARD_STYLES: Record<StageStatus, string> = {
  done: "border-emerald-400/45 bg-emerald-500/[0.08] text-white hover:border-emerald-300/70 hover:bg-emerald-500/[0.13]",
  running:
    "border-sky-400/80 bg-sky-500/[0.14] text-white shadow-[0_0_24px_rgba(56,189,248,0.28)]",
  fallback:
    "border-amber-400/55 bg-amber-500/[0.10] text-white hover:border-amber-300/75",
  failed:
    "border-rose-400/60 bg-rose-500/[0.12] text-white hover:border-rose-300/80",
  pending:
    "border-white/10 bg-white/[0.03] text-slate-400 hover:border-white/20 hover:bg-white/[0.06]",
};

const NODE_PILL_STYLES: Record<StageStatus, string> = {
  done: "border-emerald-400/35 bg-emerald-500/15 text-emerald-300",
  running: "border-sky-400/45 bg-sky-500/20 text-sky-200",
  fallback: "border-amber-400/40 bg-amber-500/15 text-amber-200",
  failed: "border-rose-400/45 bg-rose-500/20 text-rose-200",
  pending: "border-white/10 bg-white/[0.05] text-slate-400",
};

export function AnimatedDecisionPipeline({
  nodes,
  selectedStage,
  onSelectStage,
  completedNodesCount,
  progressValue,
  displayedJobExists,
  isLiveGemini,
  isOfflineFallback,
  providerLabel,
  errorMessage,
  showApproveButton,
  onOpenApprovalModal,
  showTechnicalDetails,
  onToggleTechnicalDetails,
  technicalEvidenceContent,
}: AnimatedDecisionPipelineProps) {
  const [replaying, setReplaying] = useState(false);
  const [replayIdx, setReplayIdx] = useState<number | null>(null);
  const timerRef = useRef<number | null>(null);

  const activeNode = nodes.find((n) => n.key === selectedStage) || nodes[2];
  const measureDone = nodes[nodes.length - 1]?.status === "done";

  useEffect(() => {
    return () => {
      if (timerRef.current !== null) {
        window.clearInterval(timerRef.current);
      }
    };
  }, []);

  const handleReplayFlow = () => {
    if (replaying) {
      if (timerRef.current !== null) {
        window.clearInterval(timerRef.current);
        timerRef.current = null;
      }
      setReplaying(false);
      setReplayIdx(null);
      return;
    }

    const maxPlayableIdx = Math.max(
      0,
      nodes.reduce(
        (last, n, idx) => (n.status !== "pending" ? idx : last),
        0
      )
    );

    setReplaying(true);
    setReplayIdx(0);
    onSelectStage(nodes[0].key);

    let current = 0;
    timerRef.current = window.setInterval(() => {
      current += 1;
      if (current > maxPlayableIdx) {
        if (timerRef.current !== null) {
          window.clearInterval(timerRef.current);
          timerRef.current = null;
        }
        setReplaying(false);
        setReplayIdx(null);
        return;
      }
      setReplayIdx(current);
      onSelectStage(nodes[current].key);
    }, 700);
  };

  return (
    <section
      aria-label="Closed-Loop Decision Pipeline"
      className="relative overflow-hidden rounded-2xl border border-slate-800/80 bg-[#0A1628] shadow-[0_18px_50px_-18px_rgba(10,22,40,0.65)]"
    >
      {/* Subtle Stripe-style dot grid + ambient aura */}
      <div className="dot-grid-navy pointer-events-none absolute inset-0 opacity-75" />
      <div
        className="pointer-events-none absolute -top-24 -left-24 h-64 w-64 rounded-full opacity-25 blur-3xl"
        style={{
          background:
            "radial-gradient(circle, rgba(16,185,129,0.65) 0%, rgba(10,22,40,0) 70%)",
        }}
      />
      <div
        className="pointer-events-none absolute -bottom-24 -right-20 h-64 w-64 rounded-full opacity-25 blur-3xl"
        style={{
          background:
            "radial-gradient(circle, rgba(56,189,248,0.6) 0%, rgba(10,22,40,0) 70%)",
        }}
      />

      <div className="relative z-10 p-5 sm:p-6 space-y-5">
        {/* Header */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <span className="relative flex h-2.5 w-2.5 shrink-0">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-70" />
                <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-emerald-400" />
              </span>
              <h2 className="flex items-center gap-2 text-sm sm:text-base font-bold text-white tracking-tight">
                <Cpu className="h-4 w-4 text-emerald-400" />
                Closed-Loop Decision Pipeline
              </h2>
            </div>
            <p className="text-xs text-slate-400">
              Live progress across all 7 stages ({completedNodesCount}/7 stages completed)
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {completedNodesCount > 0 && (
              <button
                type="button"
                onClick={handleReplayFlow}
                className="inline-flex items-center gap-1.5 rounded-full border border-sky-400/35 bg-sky-500/15 px-3 py-1.5 text-[11px] font-semibold text-sky-200 transition hover:bg-sky-500/25 hover:border-sky-300/60 cursor-pointer"
              >
                <Play
                  className={`h-3 w-3 ${replaying ? "animate-pulse fill-sky-300" : ""}`}
                />
                {replaying ? "Stop Replay" : "Replay Flow"}
              </button>
            )}
            {displayedJobExists && (
              <span
                className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-[11px] font-semibold ${
                  isOfflineFallback
                    ? "border-amber-400/40 bg-amber-500/15 text-amber-200"
                    : "border-emerald-400/35 bg-emerald-500/15 text-emerald-200"
                }`}
              >
                <Bot className="h-3.5 w-3.5" />
                {isLiveGemini
                  ? `Live Gemini · ${providerLabel}`
                  : `${providerLabel} · deterministic policy`}
              </span>
            )}
          </div>
        </div>

        {/* Glowing Progress Bar + Legend */}
        <div className="flex flex-wrap items-center justify-between gap-3 text-[11px] text-slate-400">
          <div className="relative h-2 flex-1 min-w-[160px] overflow-hidden rounded-full bg-white/10">
            <div
              className="relative h-full rounded-full bg-gradient-to-r from-emerald-400 via-teal-300 to-sky-400 transition-all duration-700 ease-out overflow-hidden"
              style={{ width: `${progressValue}%` }}
            >
              {progressValue > 0 && (
                <span className="pipeline-shimmer absolute inset-0" />
              )}
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.9)]" />
              Done
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-sky-400 shadow-[0_0_8px_rgba(56,189,248,0.9)]" />
              Running
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-amber-400" />
              Fallback
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-rose-400" />
              Failed
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-slate-600" />
              Pending
            </span>
          </div>
        </div>

        {/* 7-Stage Animated Flow Canvas */}
        <div className="overflow-x-auto pb-1">
          <div className="min-w-[820px] pt-1">
            <div className="flex items-stretch">
              {nodes.map((node, idx) => {
                const isSelected = node.key === selectedStage;
                const isReplayFocus = replayIdx === idx;
                const StageIcon = STAGE_ICONS[node.key];
                const edgeActive =
                  node.status === "done" ||
                  node.status === "running" ||
                  node.status === "fallback";
                const edgeColor =
                  node.status === "running"
                    ? "#38bdf8"
                    : node.status === "fallback"
                    ? "#fbbf24"
                    : "#34d399";

                return (
                  <div key={node.key} className="flex items-center flex-1">
                    <div className="relative flex-1">
                      <button
                        type="button"
                        onClick={() => onSelectStage(node.key)}
                        className={`group relative w-full text-left rounded-xl border p-3 transition-all duration-300 cursor-pointer backdrop-blur-md hover:-translate-y-0.5 ${
                          NODE_CARD_STYLES[node.status]
                        } ${
                          isSelected || isReplayFocus
                            ? "ring-2 ring-emerald-400/80 shadow-[0_0_28px_rgba(16,185,129,0.32)] -translate-y-0.5"
                            : ""
                        }`}
                      >
                        {/* Top subtle specular highlight */}
                        {node.status !== "pending" && (
                          <span
                            className={`pointer-events-none absolute inset-x-3 top-0 h-px ${
                              node.status === "running"
                                ? "bg-gradient-to-r from-transparent via-sky-300/80 to-transparent"
                                : node.status === "fallback"
                                ? "bg-gradient-to-r from-transparent via-amber-300/75 to-transparent"
                                : node.status === "failed"
                                ? "bg-gradient-to-r from-transparent via-rose-300/75 to-transparent"
                                : "bg-gradient-to-r from-transparent via-emerald-300/80 to-transparent"
                            }`}
                          />
                        )}

                        <div className="flex items-center justify-between gap-1">
                          <span className="flex items-center gap-1.5 text-[11px] font-bold tracking-tight">
                            <StageIcon
                              className={`h-3.5 w-3.5 shrink-0 ${
                                node.status === "done"
                                  ? "text-emerald-300"
                                  : node.status === "running"
                                  ? "text-sky-300"
                                  : node.status === "fallback"
                                  ? "text-amber-300"
                                  : node.status === "failed"
                                  ? "text-rose-300"
                                  : "text-slate-500"
                              }`}
                            />
                            {node.label}
                          </span>
                          {node.status === "done" ? (
                            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
                          ) : node.status === "running" ? (
                            <span className="relative flex h-3.5 w-3.5 shrink-0 items-center justify-center">
                              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-sky-400 opacity-75" />
                              <Clock className="relative h-3 w-3 text-sky-300" />
                            </span>
                          ) : node.status === "fallback" ? (
                            <AlertTriangle className="h-3.5 w-3.5 text-amber-400 shrink-0" />
                          ) : node.status === "failed" ? (
                            <X className="h-3.5 w-3.5 text-rose-400 shrink-0" />
                          ) : (
                            <span className="h-2 w-2 rounded-full bg-slate-600 shrink-0" />
                          )}
                        </div>

                        <p
                          className={`mt-1.5 text-[11px] font-medium truncate tabular-nums ${
                            node.status === "pending"
                              ? "text-slate-500"
                              : "text-slate-200"
                          }`}
                        >
                          {node.shortDesc}
                        </p>

                        <span
                          className={`mt-2.5 inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-semibold ${NODE_PILL_STYLES[node.status]}`}
                        >
                          {node.status}
                        </span>
                      </button>

                      {/* Active selection indicator dot */}
                      {isSelected && (
                        <span
                          aria-hidden="true"
                          className="pointer-events-none absolute -bottom-2 left-1/2 -translate-x-1/2 h-1.5 w-6 rounded-full bg-emerald-400 shadow-[0_0_12px_rgba(52,211,153,0.95)]"
                        />
                      )}
                    </div>

                    {/* Animated SVG Energy-Beam Connector */}
                    {idx < nodes.length - 1 && (
                      <div
                        className="flex items-center justify-center shrink-0 w-7"
                        aria-hidden="true"
                      >
                        <svg
                          viewBox="0 0 28 20"
                          className="w-7 h-5 overflow-visible"
                        >
                          <path
                            id={`pipe-edge-${idx}`}
                            d="M 1 10 L 24 10"
                            fill="none"
                            stroke={
                              edgeActive
                                ? edgeColor
                                : "rgba(148, 163, 184, 0.25)"
                            }
                            strokeWidth={edgeActive ? "1.8" : "1.3"}
                            strokeDasharray="3 3"
                            className={edgeActive ? "circuit-dash" : ""}
                          />
                          <path
                            d="M 20 6.5 L 25.5 10 L 20 13.5"
                            fill="none"
                            stroke={
                              edgeActive
                                ? edgeColor
                                : "rgba(148, 163, 184, 0.35)"
                            }
                            strokeWidth="1.6"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                          />
                          {edgeActive && (
                            <circle
                              r="2.8"
                              fill={edgeColor}
                              style={{
                                filter: `drop-shadow(0 0 5px ${edgeColor})`,
                              }}
                            >
                              <animateMotion
                                dur={node.status === "running" ? "0.95s" : "1.5s"}
                                begin={`-${(idx * 0.22).toFixed(2)}s`}
                                repeatCount="indefinite"
                                path="M 1 10 L 24 10"
                              />
                            </circle>
                          )}
                        </svg>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>

            {/* Closed-Loop Return Arc (7. Measure -> 1. Observe) */}
            <div className="relative mt-3 h-8" aria-hidden="true">
              <svg
                viewBox="0 0 900 34"
                preserveAspectRatio="none"
                className="h-full w-full overflow-visible"
              >
                <path
                  d="M 845 2 L 845 14 Q 845 24 830 24 L 70 24 Q 55 24 55 14 L 55 2"
                  fill="none"
                  stroke={
                    measureDone
                      ? "rgba(52, 211, 153, 0.55)"
                      : "rgba(148, 163, 184, 0.2)"
                  }
                  strokeWidth={measureDone ? "1.6" : "1.2"}
                  strokeDasharray="4 4"
                  className={measureDone ? "circuit-dash" : ""}
                />
                <path
                  d="M 50 7 L 55 1.5 L 60 7"
                  fill="none"
                  stroke={
                    measureDone
                      ? "rgba(52, 211, 153, 0.8)"
                      : "rgba(148, 163, 184, 0.35)"
                  }
                  strokeWidth="1.6"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
                {measureDone && (
                  <>
                    <circle
                      r="3.2"
                      fill="#34d399"
                      style={{ filter: "drop-shadow(0 0 6px #34d399)" }}
                    >
                      <animateMotion
                        dur="3.6s"
                        begin="-0.4s"
                        repeatCount="indefinite"
                        path="M 845 2 L 845 14 Q 845 24 830 24 L 70 24 Q 55 24 55 14 L 55 2"
                      />
                    </circle>
                    <circle
                      r="2.6"
                      fill="#38bdf8"
                      style={{ filter: "drop-shadow(0 0 6px #38bdf8)" }}
                    >
                      <animateMotion
                        dur="3.6s"
                        begin="-2.2s"
                        repeatCount="indefinite"
                        path="M 845 2 L 845 14 Q 845 24 830 24 L 70 24 Q 55 24 55 14 L 55 2"
                      />
                    </circle>
                  </>
                )}
              </svg>
              <div className="pointer-events-none absolute inset-x-0 bottom-0 flex justify-center">
                <span
                  className={`rounded-full border px-3 py-0.5 text-[10px] font-medium tracking-wide ${
                    measureDone
                      ? "border-emerald-400/35 bg-[#0A1628] text-emerald-300"
                      : "border-white/10 bg-[#0A1628] text-slate-400"
                  }`}
                >
                  {measureDone
                    ? "Closed-Loop Feedback Active · Posterior Update → Next Cycle"
                    : "Closed-Loop Feedback Path · Updates 5D LinUCB Posterior After Measure"}
                </span>
              </div>
            </div>
          </div>
        </div>

        {errorMessage && (
          <Alert variant="error">
            <ShieldAlert className="h-4 w-4 inline mr-1.5" />
            {errorMessage}
          </Alert>
        )}

        {/* Selected Stage Focused Inspector Drawer */}
        <div className="rounded-xl border border-white/10 bg-white/[0.04] p-4 space-y-3 backdrop-blur-md">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-1">
              <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-emerald-300/90">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                Selected Stage · {activeNode.label}
              </span>
              <p className="text-sm font-semibold text-white">
                {activeNode.headline}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {showApproveButton && (
                <Button variant="primary" size="sm" onClick={onOpenApprovalModal}>
                  Open Approval Modal
                </Button>
              )}
              {activeNode.trace && (
                <button
                  type="button"
                  aria-expanded={showTechnicalDetails}
                  onClick={onToggleTechnicalDetails}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-white/15 bg-white/[0.06] px-3 py-1.5 text-xs font-semibold text-slate-100 transition hover:bg-white/[0.12] hover:border-white/25 cursor-pointer"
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
                </button>
              )}
            </div>
          </div>

          {showTechnicalDetails && technicalEvidenceContent}
        </div>
      </div>
    </section>
  );
}
