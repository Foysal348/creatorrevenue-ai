"use client";

import Link from "next/link";
import { ArrowRight, BarChart3, Cpu, Layers, ShieldCheck } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { KpiStrip } from "@/components/KpiStrip";
import { useDemo } from "@/components/DemoProvider";
import { formatCents, formatPercent } from "@/lib/utils";

export default function OverviewPage() {
  const { demoState, loadingInitial, activeJob, runCycle, runningCycle, refreshWorkspace } =
    useDemo();

  if (loadingInitial && !demoState) {
    return (
      <div className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[1, 2, 3, 4].map((idx) => (
            <Card key={idx} className="h-28 animate-pulse bg-slate-100" />
          ))}
        </div>
        <Card className="h-72 animate-pulse bg-slate-100" />
      </div>
    );
  }

  if (!demoState) {
    return (
      <Card>
        <CardContent className="p-8 text-center space-y-3">
          <p className="text-sm font-medium text-slate-800">
            Workspace data could not be loaded.
          </p>
          <Button variant="primary" size="sm" onClick={refreshWorkspace}>
            Retry Connection
          </Button>
        </CardContent>
      </Card>
    );
  }

  const funnelChartData = demoState.segments.map((seg) => ({
    segment: seg.segment.replaceAll("_", " "),
    organicVisitors: seg.organic_visitors,
    conversions: seg.conversions,
    cvrPct: seg.conversion_rate_pct,
  }));

  const productFunnelData = demoState.products.map((prod) => ({
    name: prod.name,
    organic: prod.organic_visitors,
    botsExcluded: prod.bot_clicks,
    conversions: prod.conversions,
  }));

  return (
    <div className="space-y-6">
      <KpiStrip state={demoState} />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <BarChart3 className="h-4 w-4 text-teal-600" />
                  Audience Segment Funnel (SIMULATION)
                </CardTitle>
                <CardDescription>
                  Clean organic visits vs purchases by LearnLab traffic channel
                </CardDescription>
              </div>
              <Badge variant="amber">SIMULATION</Badge>
            </div>
          </CardHeader>
          <CardContent>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={funnelChartData} margin={{ top: 8, right: 12, left: 0, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="segment" fontSize={10} stroke="#475569" />
                  <YAxis fontSize={11} stroke="#475569" />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Bar dataKey="organicVisitors" name="Clean Visits" fill="#0f172a" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                  <Bar dataKey="conversions" name="Purchases" fill="#0d9488" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4 text-teal-600" />
                  SKU Traffic Integrity Breakdown (SIMULATION)
                </CardTitle>
                <CardDescription>
                  Organic buyer visits separated from synthetic bot clicks before optimization
                </CardDescription>
              </div>
              <Badge variant="amber">SIMULATION</Badge>
            </div>
          </CardHeader>
          <CardContent>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={productFunnelData} margin={{ top: 8, right: 12, left: 0, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="name" fontSize={11} stroke="#475569" />
                  <YAxis fontSize={11} stroke="#475569" />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Bar dataKey="organic" name="Organic Visits" fill="#0d9488" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                  <Bar dataKey="botsExcluded" name="Bots Excluded" fill="#d97706" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Layers className="h-4 w-4 text-slate-800" />
                  LearnLab Catalog Snapshot (v{demoState.current_version})
                </CardTitle>
                <CardDescription>
                  3 digital products priced in integer cents with live sandbox state
                </CardDescription>
              </div>
              <Link
                href="/storefront"
                className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:text-teal-800"
              >
                Manage Storefront <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {demoState.products.map((prod) => (
              <div
                key={prod.sku}
                className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs"
              >
                <div>
                  <div className="font-semibold text-slate-900">
                    #{prod.superlink_rank} {prod.name}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    {prod.sku} · Clean CVR {formatPercent(prod.organic_cvr_pct)} · {prod.bot_clicks} bots excluded
                  </div>
                </div>
                <div className="text-right">
                  <div className="font-bold text-slate-900">{formatCents(prod.current_price_cents)}</div>
                  <div className="text-[11px] text-teal-700">Gross {formatCents(prod.gross_cents)}</div>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Cpu className="h-4 w-4 text-teal-600" />
                  Latest Multi-Agent Cycle & Next Step
                </CardTitle>
                <CardDescription>
                  Observe → Diagnose → Propose → Verify → Approve → Apply → Measure
                </CardDescription>
              </div>
              <Link
                href="/runs"
                className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:text-teal-800"
              >
                Open AI Runs <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            {!activeJob ? (
              <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-5 text-center space-y-3">
                <p className="text-slate-600">
                  No optimization run has been started in this session yet.
                </p>
                <Button variant="primary" size="sm" onClick={() => void runCycle()} disabled={runningCycle}>
                  {runningCycle ? "Running..." : "Start First AI Optimization Run"}
                </Button>
              </div>
            ) : (
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900">Job {activeJob.job_id}</span>
                  <Badge variant={activeJob.status === "awaiting_approval" ? "amber" : "emerald"}>
                    {activeJob.status.replaceAll("_", " ")}
                  </Badge>
                </div>
                <p className="text-slate-600">
                  Stages completed: <strong>{activeJob.traces.length}</strong> · Provider:{" "}
                  <strong>{activeJob.llm_metadata?.model || "local-policy-engine"}</strong>
                </p>
                {activeJob.proposal && (
                  <p className="text-slate-700">
                    Proposed: <strong>{activeJob.proposal.target_product_name}</strong>{" "}
                    {formatCents(activeJob.proposal.current_price_cents)} →{" "}
                    {formatCents(activeJob.proposal.proposed_price_cents)} (
                    {formatPercent(activeJob.proposal.price_delta_pct, true)})
                  </p>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
