"use client";

import { History, Layers, RotateCcw, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { DemoStateResponse } from "@/lib/types";
import { formatCents, formatPercent } from "@/lib/utils";

interface StorefrontOverviewPanelProps {
  state: DemoStateResponse;
  rollingBackActionId: string | null;
  onRollback: (actionId: string) => void;
}

export function StorefrontOverviewPanel({
  state,
  rollingBackActionId,
  onRollback,
}: StorefrontOverviewPanelProps) {
  const rollbackableAction = state.actions.find(
    (a) =>
      a.action_type === "apply" &&
      a.status === "applied" &&
      a.after_version === state.current_version
  );

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Layers className="h-4 w-4 text-sky-400" />
                  LearnLab Superlink & Storefront SKUs (v{state.current_version})
                </CardTitle>
                <CardDescription>
                  Live product pricing in integer cents, bot-filtered organic conversion rates, and Superlink rank
                </CardDescription>
              </div>
              {rollbackableAction && (
                <Button
                  variant="danger"
                  size="sm"
                  disabled={rollingBackActionId === rollbackableAction.action_id}
                  onClick={() => onRollback(rollbackableAction.action_id)}
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  {rollingBackActionId === rollbackableAction.action_id
                    ? "Rolling back..."
                    : `Rollback v${rollbackableAction.after_version} → v${rollbackableAction.before_version}`}
                </Button>
              )}
            </div>
          </CardHeader>
          <CardContent>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    <th className="pb-2 font-medium">Rank / Product</th>
                    <th className="pb-2 font-medium">Price</th>
                    <th className="pb-2 font-medium">Clean CVR</th>
                    <th className="pb-2 font-medium">Bots Filtered</th>
                    <th className="pb-2 font-medium text-right">Gross</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {state.products.map((prod) => (
                    <tr key={prod.sku} className="hover:bg-slate-800/30">
                      <td className="py-2.5 pr-2">
                        <div className="font-medium text-slate-100">
                          #{prod.superlink_rank} {prod.name}
                        </div>
                        <div className="text-[11px] text-slate-400">
                          {prod.sku} · {prod.category}
                        </div>
                      </td>
                      <td className="py-2.5 pr-2">
                        <span className="font-semibold text-white">{formatCents(prod.current_price_cents)}</span>
                        {prod.current_price_cents !== prod.baseline_price_cents && (
                          <span className="block text-[10px] text-emerald-400">
                            Base {formatCents(prod.baseline_price_cents)}
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 pr-2 text-slate-200">{formatPercent(prod.organic_cvr_pct)}</td>
                      <td className="py-2.5 pr-2">
                        <Badge variant={prod.bot_clicks > 120 ? "amber" : "default"}>
                          {prod.bot_clicks} bots
                        </Badge>
                      </td>
                      <td className="py-2.5 text-right font-semibold text-emerald-300">
                        {formatCents(prod.gross_cents)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-violet-400" />
              Contextual Bandit Posterior Beliefs
            </CardTitle>
            <CardDescription>
              Thompson Sampling Beta(α, β) + LinUCB arm statistics updated from approved A/B outcomes
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {state.bandit_arms.map((arm) => (
              <div
                key={arm.arm_id}
                className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/60 px-3.5 py-2.5 text-xs"
              >
                <div>
                  <div className="font-medium text-slate-100">{arm.label}</div>
                  <div className="text-[11px] text-slate-400">
                    {arm.action_type} · α={arm.alpha.toFixed(2)}, β={arm.beta.toFixed(2)}
                  </div>
                </div>
                <div className="text-right">
                  <div className="font-semibold text-emerald-300">
                    Mean {(arm.posterior_mean * 100).toFixed(1)}%
                  </div>
                  <div className="text-[11px] text-slate-400">
                    {arm.pulls} pulls · reward {arm.total_reward.toFixed(2)}
                  </div>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <History className="h-4 w-4 text-emerald-400" />
            Storefront Version History & Audit Log
          </CardTitle>
          <CardDescription>
            Immutable snapshots across applied changes and rollbacks (current storefront v{state.current_version})
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 lg:grid-cols-2 text-xs">
          <div className="space-y-2">
            <span className="font-medium text-slate-300 block">Snapshots (storefront_versions)</span>
            {state.storefront_versions.slice(0, 6).map((ver) => (
              <div
                key={ver.id}
                className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 flex items-center justify-between gap-2"
              >
                <div>
                  <span className="font-semibold text-white">v{ver.version}</span>
                  <span className="ml-2 text-slate-400">{ver.reason}</span>
                </div>
                <div className="text-[11px] text-slate-300">
                  {ver.snapshot_json.map((s) => `${s.sku}: ${formatCents(s.current_price_cents)}`).join(" · ")}
                </div>
              </div>
            ))}
          </div>
          <div className="space-y-2">
            <span className="font-medium text-slate-300 block">Audit Events</span>
            {state.audit_events.slice(0, 6).map((ev) => (
              <div
                key={ev.id}
                className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 flex items-center justify-between gap-2"
              >
                <Badge variant={ev.event_type.includes("CONFLICT") ? "rose" : "emerald"}>
                  {ev.event_type}
                </Badge>
                <span className="text-[11px] text-slate-400 truncate max-w-xs">
                  {JSON.stringify(ev.payload_json)}
                </span>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
