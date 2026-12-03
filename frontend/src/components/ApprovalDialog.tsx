"use client";

import { useEffect, useRef } from "react";
import { Check, ShieldAlert, ShieldCheck, X } from "lucide-react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { Proposal, StorefrontProduct } from "@/lib/types";
import { formatCents, formatPercent } from "@/lib/utils";

const CHECK_LABELS: Record<string, string> = {
  positive_and_within_configured_bounds: "Positive & within product bounds",
  price_change_within_15pct_of_current: "Single step within ±15%",
  discount_within_20pct_of_baseline: "Discount within 20% of baseline",
  contribution_margin_at_least_20pct: "Net margin at least 20%",
  no_deceptive_or_inflated_analytics_claims: "No deceptive or inflated claims",
  minimum_confidence_threshold: "Minimum confidence threshold",
  sufficient_sample_support: "Sufficient clean sample support",
};

interface ApprovalDialogProps {
  open: boolean;
  proposal: Proposal | null;
  product: StorefrontProduct | null;
  submitting: boolean;
  onClose: () => void;
  onConfirm: (decision: "approve" | "reject") => Promise<void>;
}

export function ApprovalDialog({
  open,
  proposal,
  product,
  submitting,
  onClose,
  onConfirm,
}: ApprovalDialogProps) {
  const panelRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) return;
    panelRef.current?.focus();
    const onKeyDown = (ev: KeyboardEvent) => {
      if (ev.key === "Escape" && !submitting) {
        onClose();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, submitting, onClose]);

  if (!open || !proposal) {
    return null;
  }

  const costCents = product?.cost_cents ?? 400;
  const feeCents = Math.round(proposal.proposed_price_cents * 0.1);
  const contributionCents = proposal.proposed_price_cents - costCents - feeCents;
  const marginPct =
    proposal.proposed_price_cents > 0
      ? (contributionCents / proposal.proposed_price_cents) * 100
      : 0;

  const allChecksPassed = Object.values(proposal.guardrail_checks || {}).every(Boolean);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="approval-dialog-title"
      onClick={() => {
        if (!submitting) onClose();
      }}
    >
      <div
        ref={panelRef}
        tabIndex={-1}
        className="w-full max-w-xl rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 shadow-xl space-y-4 max-h-[90vh] overflow-y-auto focus:outline-none"
        onClick={(ev) => ev.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="amber">
                <ShieldAlert className="h-3 w-3" />
                Sandbox Apply Preview
              </Badge>
              <Badge variant={allChecksPassed ? "emerald" : "rose"}>
                <ShieldCheck className="h-3 w-3" />
                {allChecksPassed ? "Safety Policy Passed" : "Policy Review Required"}
              </Badge>
              <Badge variant="sky">Expected v{proposal.expected_version}</Badge>
            </div>
            <h2 id="approval-dialog-title" className="text-base sm:text-lg font-bold text-slate-900">
              Approve Sandbox Storefront Action
            </h2>
            <p className="text-xs text-slate-600">
              {proposal.target_product_name} ({proposal.target_sku}) ·{" "}
              {proposal.action_type.replaceAll("_", " ")}
            </p>
          </div>
          <button
            type="button"
            aria-label="Close approval dialog"
            onClick={onClose}
            disabled={submitting}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
            <span className="text-slate-500 block">Before → After Price</span>
            <span className="mt-1 block text-sm font-bold text-slate-900">
              {formatCents(proposal.current_price_cents)} → {formatCents(proposal.proposed_price_cents)}
            </span>
            <span className="text-[11px] font-medium text-teal-700">
              {formatPercent(proposal.price_delta_pct, true)}
            </span>
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
            <span className="text-slate-500 block">Contribution Margin</span>
            <span className="mt-1 block text-sm font-bold text-slate-900">
              {marginPct.toFixed(1)}%
            </span>
            <span className="text-[11px] text-slate-500">
              After 10% fee & {formatCents(costCents)} cost
            </span>
          </div>

          <div className="col-span-2 sm:col-span-1 rounded-xl border border-slate-200 bg-slate-50 p-3">
            <span className="text-slate-500 block">Projected RPV Lift</span>
            <span className="mt-1 block text-sm font-bold text-teal-700">
              {formatPercent(proposal.projected_rpv_lift_pct, true)}
            </span>
            <span className="text-[11px] text-slate-500">
              Confidence {(proposal.confidence * 100).toFixed(0)}%
            </span>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-2">
          <span className="text-xs font-semibold text-slate-800 block">Agent Rationale</span>
          <p className="text-xs leading-relaxed text-slate-600">{proposal.rationale}</p>
        </div>

        <div className="space-y-2">
          <span className="text-xs font-semibold text-slate-800 block">
            Deterministic Safety Policy Checks
          </span>
          <div className="grid gap-1.5 sm:grid-cols-2">
            {Object.entries(proposal.guardrail_checks || {}).map(([key, ok]) => (
              <div
                key={key}
                className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-[11px]"
              >
                {ok ? (
                  <Check className="h-3.5 w-3.5 text-teal-600 shrink-0" />
                ) : (
                  <X className="h-3.5 w-3.5 text-rose-600 shrink-0" />
                )}
                <span className="text-slate-700">
                  {CHECK_LABELS[key] || key.replaceAll("_", " ")}
                </span>
              </div>
            ))}
          </div>
        </div>

        <Alert variant="warning">
          <strong>Simulation Scope & Reversibility:</strong> Approving applies this bounded action
          only to the isolated LearnLab sandbox storefront (creating version v
          {proposal.expected_version + 1}), executes a simulated A/B evaluation, and can be
          reverted in one click from the Storefront page.
        </Alert>

        <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-2.5 pt-1">
          <Button
            variant="danger"
            size="md"
            disabled={submitting}
            onClick={() => void onConfirm("reject")}
          >
            <X className="h-4 w-4" />
            Reject Proposal
          </Button>
          <Button
            variant="primary"
            size="md"
            disabled={submitting || !allChecksPassed}
            onClick={() => void onConfirm("approve")}
          >
            <Check className="h-4 w-4" />
            {submitting ? "Applying to Sandbox..." : "Confirm & Apply to Sandbox"}
          </Button>
        </div>
      </div>
    </div>
  );
}
