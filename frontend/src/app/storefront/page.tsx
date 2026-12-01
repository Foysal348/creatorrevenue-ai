"use client";

import { useState } from "react";
import { History, Layers, RotateCcw, ShieldCheck, Sparkles } from "lucide-react";
import { useDemo } from "@/components/DemoProvider";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { formatCents, formatPercent } from "@/lib/utils";

export default function StorefrontPage() {
  const { demoState, loadingInitial, rollingBackActionId, rollbackStorefront, refreshWorkspace } =
    useDemo();
  const [rollbackBanner, setRollbackBanner] = useState<string | null>(null);

  if (loadingInitial && !demoState) {
    return <Card className="h-80 animate-pulse bg-slate-100" />;
  }

  if (!demoState) {
    return (
      <Card>
        <CardContent className="p-8 text-center space-y-3">
          <p className="text-sm text-slate-700">Unable to load sandbox storefront state.</p>
          <Button variant="primary" size="sm" onClick={refreshWorkspace}>
            Retry
          </Button>
        </CardContent>
      </Card>
    );
  }

  const rollbackableAction = demoState.actions.find(
    (a) =>
      a.action_type === "apply" &&
      a.status === "applied" &&
      a.after_version === demoState.current_version
  );

  const handleRollback = async (actionId: string) => {
    setRollbackBanner(null);
    const res = await rollbackStorefront(actionId);
    if (res) {
      setRollbackBanner(
        `Rolled back to snapshot v${res.restoredFrom} as new version v${res.afterVersion}.`
      );
    }
  };

  return (
    <div className="space-y-6">
      <Card>
        <CardContent className="p-5 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-base sm:text-lg font-bold text-slate-900">
                LearnLab Sandbox Storefront
              </h1>
              <Badge variant="navy">Current Version: v{demoState.current_version}</Badge>
              <Badge variant="amber">SIMULATION</Badge>
            </div>
            <p className="text-xs text-slate-600">
              Superlink: <span className="font-medium text-slate-800">{demoState.creator_profile.superlink_url}</span> ·
              90% Creator Net / 10% Zyrelyx Platform Fee · Immutable Versioned Snapshots
            </p>
          </div>

          {rollbackableAction && (
            <Button
              variant="danger"
              size="md"
              disabled={rollingBackActionId === rollbackableAction.action_id}
              onClick={() => void handleRollback(rollbackableAction.action_id)}
            >
              <RotateCcw className="h-4 w-4" />
              {rollingBackActionId === rollbackableAction.action_id
                ? "Rolling Back..."
                : `Rollback v${rollbackableAction.after_version} → v${rollbackableAction.before_version}`}
            </Button>
          )}
        </CardContent>
      </Card>

      {rollbackBanner && (
        <Alert variant="info">
          <strong>Rollback Applied:</strong> {rollbackBanner}
        </Alert>
      )}

      <div className="grid gap-4 md:grid-cols-3">
        {demoState.products.map((prod) => {
          const feeCents = Math.round(prod.current_price_cents * 0.1);
          const marginPct =
            prod.current_price_cents > 0
              ? ((prod.current_price_cents - prod.cost_cents - feeCents) /
                  prod.current_price_cents) *
                100
              : 0;
          const priceChanged = prod.current_price_cents !== prod.baseline_price_cents;

          return (
            <Card key={prod.sku} className="flex flex-col justify-between">
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <Badge variant="sky">Rank #{prod.superlink_rank}</Badge>
                  <Badge variant={prod.bot_clicks > 120 ? "amber" : "default"}>
                    {prod.bot_clicks} bots excluded
                  </Badge>
                </div>
                <CardTitle className="pt-2 text-base">{prod.name}</CardTitle>
                <CardDescription>
                  {prod.sku} · {prod.category}
                </CardDescription>
              </CardHeader>

              <CardContent className="space-y-3 text-xs">
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 flex items-baseline justify-between">
                  <div>
                    <span className="text-slate-500 block text-[11px]">Current Sandbox Price</span>
                    <span className="text-lg font-bold text-slate-900">
                      {formatCents(prod.current_price_cents)}
                    </span>
                  </div>
                  <div className="text-right">
                    <span className="text-[11px] text-slate-500 block">
                      Baseline {formatCents(prod.baseline_price_cents)}
                    </span>
                    <span
                      className={`text-[11px] font-semibold ${
                        priceChanged ? "text-teal-700" : "text-slate-500"
                      }`}
                    >
                      {priceChanged ? "Modified by AI Cycle" : "At Baseline"}
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2 text-[11px]">
                  <div className="rounded-lg border border-slate-200 p-2.5">
                    <span className="text-slate-500 block">Clean CVR</span>
                    <span className="font-semibold text-slate-900">
                      {formatPercent(prod.organic_cvr_pct)}
                    </span>
                  </div>
                  <div className="rounded-lg border border-slate-200 p-2.5">
                    <span className="text-slate-500 block">Net Margin</span>
                    <span className="font-semibold text-teal-700">{marginPct.toFixed(1)}%</span>
                  </div>
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <History className="h-4 w-4 text-teal-600" />
              Storefront Version History (`storefront_versions`)
            </CardTitle>
            <CardDescription>
              Every applied change and rollback creates an immutable new version snapshot
            </CardDescription>
          </CardHeader>
          <CardContent>
            {demoState.storefront_versions.length === 0 ? (
              <p className="text-xs text-slate-500">No version snapshots recorded.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="pb-2 pr-3 font-medium">Version</th>
                      <th className="pb-2 pr-3 font-medium">Reason</th>
                      <th className="pb-2 font-medium">SKU Prices</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200">
                    {demoState.storefront_versions.map((ver) => (
                      <tr key={ver.id}>
                        <td className="py-2.5 pr-3 font-semibold text-slate-900">
                          v{ver.version}
                          {ver.version === demoState.current_version && (
                            <Badge variant="emerald" className="ml-1.5">
                              active
                            </Badge>
                          )}
                        </td>
                        <td className="py-2.5 pr-3 text-slate-600">{ver.reason}</td>
                        <td className="py-2.5 text-[11px] text-slate-700">
                          {ver.snapshot_json
                            .map((s) => `${s.sku}: ${formatCents(s.current_price_cents)}`)
                            .join(" · ")}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-teal-600" />
              Chronological Audit Log (`audit_events`)
            </CardTitle>
            <CardDescription>
              Immutable record of applies, rollbacks, rejections, and 409 stale conflicts
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {demoState.audit_events.length === 0 ? (
              <p className="text-xs text-slate-500">No audit events recorded yet.</p>
            ) : (
              demoState.audit_events.slice(0, 10).map((ev) => (
                <div
                  key={ev.id}
                  className="rounded-xl border border-slate-200 bg-slate-50 p-3 flex flex-col gap-1 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <Badge variant={ev.event_type.includes("CONFLICT") ? "rose" : "emerald"}>
                      {ev.event_type}
                    </Badge>
                    <span className="text-[11px] text-slate-500">
                      {ev.created_at ? new Date(ev.created_at).toLocaleTimeString() : ""}
                    </span>
                  </div>
                  <code className="text-[11px] text-slate-600 break-all">
                    {JSON.stringify(ev.payload_json)}
                  </code>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-indigo-600" />
            Contextual Bandit Posterior State (`0.85×` to `1.15×` Arms)
          </CardTitle>
          <CardDescription>
            Bounded §06 arms updated from observed simulated A/B experiment outcomes
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-5">
          {demoState.bandit_arms.map((arm) => (
            <div
              key={arm.arm_id}
              className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs space-y-1"
            >
              <div className="font-semibold text-slate-900 flex items-center gap-1">
                <Layers className="h-3 w-3 text-teal-600 shrink-0" />
                <span className="truncate">{arm.label}</span>
              </div>
              <div className="text-[11px] text-slate-600">
                Posterior Mean: <strong>{(arm.posterior_mean * 100).toFixed(1)}%</strong>
              </div>
              <div className="text-[11px] text-slate-500">
                Pulls: {arm.pulls} · α={arm.alpha.toFixed(2)}, β={arm.beta.toFixed(2)}
              </div>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
