"use client";

import { Check, ShieldCheck, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { ExperimentRun, Proposal } from "@/lib/types";
import { formatCents, formatPercent } from "@/lib/utils";

interface ProposalApprovalCardProps {
  proposal: Proposal | null;
  latestExperiment: ExperimentRun | null;
  submitting: boolean;
  onDecide: (proposalId: string, decision: "approve" | "reject") => void;
}

export function ProposalApprovalCard({
  proposal,
  latestExperiment,
  submitting,
  onDecide,
}: ProposalApprovalCardProps) {
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-emerald-400" />
              Creator Approval Gate & Guardrail Audit
            </CardTitle>
            <CardDescription>
              Human-in-the-loop sign-off before simulated A/B storefront execution
            </CardDescription>
          </div>
          {proposal && (
            <Badge
              variant={
                proposal.status === "awaiting_approval"
                  ? "amber"
                  : proposal.status === "approved"
                  ? "emerald"
                  : "rose"
              }
            >
              {proposal.status.replaceAll("_", " ")}
            </Badge>
          )}
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        {!proposal ? (
          <div className="rounded-lg border border-dashed border-slate-800 p-6 text-center text-xs text-slate-400">
            No pending proposal yet. Run an optimization cycle to generate a guardrail-verified action.
          </div>
        ) : (
          <>
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="text-xs text-slate-400">
                    {proposal.target_sku} · {proposal.action_type.replaceAll("_", " ")}
                  </p>
                  <h4 className="text-sm font-semibold text-white">{proposal.target_product_name}</h4>
                </div>
                <div className="text-right">
                  <div className="text-sm font-bold text-emerald-400">
                    {formatCents(proposal.current_price_cents)} → {formatCents(proposal.proposed_price_cents)}
                  </div>
                  <div className="text-[11px] text-slate-400">
                    Delta {formatPercent(proposal.price_delta_pct, true)} · Confidence{" "}
                    {(proposal.confidence * 100).toFixed(0)}%
                  </div>
                </div>
              </div>

              <p className="text-xs leading-relaxed text-slate-300">{proposal.rationale}</p>

              <div className="grid grid-cols-2 gap-2 pt-1 text-xs">
                <div className="rounded-md bg-slate-900/90 p-2.5 border border-slate-800">
                  <span className="text-slate-400 block text-[11px]">Projected RPV Lift (Simulated)</span>
                  <span className="font-semibold text-emerald-300">
                    {formatPercent(proposal.projected_rpv_lift_pct, true)}
                  </span>
                </div>
                <div className="rounded-md bg-slate-900/90 p-2.5 border border-slate-800">
                  <span className="text-slate-400 block text-[11px]">Est. Creator Net Delta (90%)</span>
                  <span className="font-semibold text-sky-300">
                    {formatCents(proposal.projected_net_payout_delta_cents)}
                  </span>
                </div>
              </div>

              <div className="space-y-1.5 pt-1">
                <span className="text-[11px] font-medium text-slate-400">Verifier Guardrail Checks:</span>
                <div className="grid gap-1.5 sm:grid-cols-2">
                  {Object.entries(proposal.guardrail_checks || {}).map(([checkKey, ok]) => (
                    <div
                      key={checkKey}
                      className="flex items-center gap-1.5 rounded bg-slate-900 px-2.5 py-1.5 text-[11px]"
                    >
                      {ok ? (
                        <Check className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
                      ) : (
                        <X className="h-3.5 w-3.5 text-rose-400 shrink-0" />
                      )}
                      <span className="text-slate-300">{checkKey.replaceAll("_", " ")}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {proposal.status === "awaiting_approval" && (
              <div className="flex flex-wrap gap-2.5">
                <Button
                  variant="primary"
                  size="md"
                  className="flex-1"
                  disabled={submitting}
                  onClick={() => onDecide(proposal.proposal_id, "approve")}
                >
                  <Check className="h-4 w-4" />
                  {submitting ? "Executing Simulated A/B..." : "Approve & Run Simulated A/B Test"}
                </Button>
                <Button
                  variant="danger"
                  size="md"
                  disabled={submitting}
                  onClick={() => onDecide(proposal.proposal_id, "reject")}
                >
                  <X className="h-4 w-4" />
                  Reject
                </Button>
              </div>
            )}
          </>
        )}

        {latestExperiment && (
          <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/5 p-3.5 space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-emerald-300">
                Latest Simulated A/B Experiment Result
              </span>
              <Badge variant="emerald">Winner: {latestExperiment.winner}</Badge>
            </div>
            <p className="text-xs text-slate-300">
              Control {latestExperiment.control_conversions}/{latestExperiment.visitors_per_arm} vs Treatment{" "}
              {latestExperiment.treatment_conversions}/{latestExperiment.visitors_per_arm} · Realized Creator
              Net Payout (90%):{" "}
              <strong className="text-white">{formatCents(latestExperiment.creator_net_payout_cents)}</strong> (
              {formatPercent(latestExperiment.rpv_lift_pct, true)} RPV lift, p={latestExperiment.p_value})
            </p>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
