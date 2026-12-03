"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import {
  ArrowRight,
  BarChart3,
  ChevronDown,
  ChevronUp,
  Cpu,
  Filter,
  Layers,
  TrendingUp,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ColdStartNotice } from "@/components/ColdStartNotice";
import { KpiStrip } from "@/components/KpiStrip";
import { RevenueWaveCanvas } from "@/components/RevenueWaveCanvas";
import { useDemo } from "@/components/DemoProvider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { formatCents, formatPercent } from "@/lib/utils";

const FUNNEL_COLORS = ["#0f172a", "#0072B2", "#56B4E9", "#009E73"];
const TOOLTIP_STYLE = {
  borderRadius: "12px",
  border: "1px solid #e2e8f0",
  boxShadow: "0 10px 25px -10px rgba(15,23,42,0.15)",
  fontSize: "12px",
};

export default function OverviewPage() {
  const router = useRouter();
  const { demoState, loadingInitial, slowLoading, activeJob, runCycle, runningCycle, refreshWorkspace } =
    useDemo();
  const [showChannelDetails, setShowChannelDetails] = useState(false);

  if (loadingInitial && !demoState) {
    if (slowLoading) {
      return <ColdStartNotice />;
    }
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

  const funnelData = demoState.funnel?.length
    ? demoState.funnel
    : [
        { stage: "Raw Visits", short_stage: "Raw", count: demoState.kpis.total_raw_visitors },
        { stage: "Bot-Filtered", short_stage: "Clean", count: demoState.kpis.organic_visitors },
        {
          stage: "Product Views",
          short_stage: "Views",
          count: Math.round(demoState.kpis.organic_visitors * 0.48),
        },
        { stage: "Purchases", short_stage: "Bought", count: demoState.kpis.total_conversions },
      ];

  const donutData = [
    { name: "Clean Human Visits", value: demoState.kpis.organic_visitors, color: "#009E73" },
    { name: "Filtered Bot Clicks", value: demoState.kpis.bot_clicks_filtered, color: "#E69F00" },
  ];

  const profitSeries = (demoState.profit_per_round || []).map((pt) => ({
    round: pt.round_label,
    netProfitDollars: Number((pt.net_profit_cents / 100).toFixed(2)),
    netProfitPerVisitorCents: pt.net_profit_per_visitor_cents,
    source: pt.source,
  }));

  const cleanPct = (100 - demoState.kpis.bot_traffic_pct).toFixed(1);

  return (
    <div className="space-y-6">
      {/* Stripe-Inspired Midnight Navy 3D Silk Wave Hero Stage */}
      <div className="relative overflow-hidden rounded-2xl border border-slate-800 bg-[#0A1628] text-white shadow-xl">
        <div className="dot-grid-navy pointer-events-none absolute inset-0 opacity-50" aria-hidden="true" />
        <div className="pointer-events-none absolute inset-0 opacity-90">
          <RevenueWaveCanvas variant="hero" />
        </div>
        <div className="relative z-10 p-5 sm:p-7 flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl space-y-2.5">
            <div className="inline-flex items-center gap-2 rounded-full border border-emerald-400/30 bg-emerald-500/15 px-3 py-1 text-[11px] font-medium text-emerald-200 backdrop-blur-sm">
              <span className="relative flex h-2 w-2">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-400" />
              </span>
              Autonomous Multi-Agent Revenue OS · 5D LinUCB + Local Ridge
            </div>
            <h1 className="text-lg sm:text-2xl font-bold tracking-tight text-white leading-snug">
              Turn Audience Signals into{" "}
              <span className="bg-gradient-to-r from-emerald-300 via-cyan-300 to-indigo-300 bg-clip-text text-transparent">
                Safe, Verifiable Creator Revenue Decisions
              </span>
            </h1>
            <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
              Bot-filtered telemetry, per-SKU Contextual Bandit pricing, deterministic Safety Policy checks, human approval, and 1-click rollback.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs font-medium">
            <Link
              href="/runs"
              className="rounded-full border border-emerald-400/40 bg-emerald-500/20 px-3.5 py-1.5 text-emerald-100 backdrop-blur-sm transition-all hover:bg-emerald-500/30 hover:border-emerald-300"
            >
              1. Run AI Cycle
            </Link>
            <Link
              href="/storefront"
              className="rounded-full border border-white/15 bg-white/10 px-3.5 py-1.5 text-slate-100 backdrop-blur-sm transition-all hover:bg-white/20 hover:border-white/30"
            >
              2. Approve &amp; Rollback
            </Link>
            <Link
              href="/benchmark"
              className="rounded-full border border-white/15 bg-white/10 px-3.5 py-1.5 text-slate-100 backdrop-blur-sm transition-all hover:bg-white/20 hover:border-white/30"
            >
              3. Verify Benchmarks
            </Link>
          </div>
        </div>
      </div>

      <KpiStrip state={demoState} />

      {/* Hero Visual 1: Conversion Funnel + Bot vs Organic Donut */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <div>
              <CardTitle className="flex items-center gap-2">
                <Filter className="h-4 w-4 text-[#0072B2]" />
                Storefront Conversion Funnel
              </CardTitle>
              <CardDescription>
                {demoState.kpis.total_raw_visitors.toLocaleString()} raw visits filter down to{" "}
                {demoState.kpis.total_conversions} clean buyer purchases (
                {formatPercent(demoState.kpis.organic_conversion_rate_pct)} clean CVR)
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={funnelData} margin={{ top: 8, right: 12, left: -10, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis
                    dataKey="short_stage"
                    fontSize={11}
                    stroke="#475569"
                    interval={0}
                    height={32}
                  />
                  <YAxis fontSize={11} stroke="#475569" />
                  <Tooltip
                    contentStyle={TOOLTIP_STYLE}
                    formatter={(val: number, _name, item) => [
                      val.toLocaleString(),
                      String(item?.payload?.stage || "Visitors"),
                    ]}
                  />
                  <Bar
                    dataKey="count"
                    name="Visitors"
                    radius={[6, 6, 0, 0]}
                    isAnimationActive={false}
                  >
                    {funnelData.map((entry, idx) => (
                      <Cell key={entry.stage} fill={FUNNEL_COLORS[idx % FUNNEL_COLORS.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Bot vs Organic Traffic</CardTitle>
              <CardDescription>
                {cleanPct}% of LearnLab traffic is genuine human buyers
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent className="flex flex-col items-center">
            <div className="relative h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={donutData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={54}
                    outerRadius={80}
                    paddingAngle={3}
                    isAnimationActive={false}
                  >
                    {donutData.map((slice) => (
                      <Cell key={slice.name} fill={slice.color} />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Legend wrapperStyle={{ fontSize: "11px" }} />
                </PieChart>
              </ResponsiveContainer>
              <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center pb-6">
                <span className="text-lg font-bold text-slate-900 tabular-nums">{cleanPct}%</span>
                <span className="text-[10px] text-slate-500">Clean</span>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Net Profit per Round Line Chart (apples-to-apples net contribution cents/visitor) */}
      <Card>
        <CardHeader>
          <div>
            <CardTitle className="flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-[#009E73]" />
              Net Profit per Round
            </CardTitle>
            <CardDescription>
              Normalized net profit per clean visitor (¢/visit) across baseline rounds (B1–B6) and AI optimization cycles
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent>
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={profitSeries} margin={{ top: 8, right: 14, left: 0, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis
                  dataKey="round"
                  fontSize={11}
                  stroke="#475569"
                  interval={0}
                  height={30}
                />
                <YAxis
                  fontSize={11}
                  stroke="#475569"
                  tickFormatter={(val: number) => `${val}¢`}
                  domain={["auto", "auto"]}
                />
                <Tooltip
                  contentStyle={TOOLTIP_STYLE}
                  formatter={(val: number, _name, item) => [
                    `${val}¢ / clean visit`,
                    item?.payload?.source === "experiment" ? "AI Cycle (A/B)" : "Baseline Round",
                  ]}
                />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                <Line
                  type="monotone"
                  dataKey="netProfitPerVisitorCents"
                  name="Net Profit / Clean Visit (¢)"
                  stroke="#0072B2"
                  strokeWidth={2.5}
                  dot={{ r: 4, fill: "#009E73", stroke: "#ffffff", strokeWidth: 1.5 }}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>

      {/* LearnLab Snapshot + Latest AI Cycle */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Layers className="h-4 w-4 text-slate-800" />
                  LearnLab Catalog (v{demoState.current_version})
                </CardTitle>
                <CardDescription>
                  3 digital products priced safely in sandbox
                </CardDescription>
              </div>
              <Link
                href="/storefront"
                className="inline-flex items-center gap-1 text-xs font-semibold text-[#0072B2] hover:underline"
              >
                Storefront <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {demoState.products.map((prod) => (
              <div
                key={prod.sku}
                className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs"
              >
                <div>
                  <div className="font-semibold text-slate-900">
                    #{prod.superlink_rank} {prod.name}
                  </div>
                  <div className="text-[11px] text-slate-500 tabular-nums">
                    Clean CVR {formatPercent(prod.organic_cvr_pct)} · {prod.bot_clicks} bots excluded
                  </div>
                </div>
                <div className="text-right tabular-nums">
                  <div className="font-bold text-slate-900">
                    {formatCents(prod.current_price_cents)}
                  </div>
                  <div className="text-[11px] text-[#009E73]">
                    {formatCents(prod.gross_cents)} gross
                  </div>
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
                  <Cpu className="h-4 w-4 text-[#009E73]" />
                  Latest AI Decision Cycle
                </CardTitle>
                <CardDescription>
                  Human-approved optimization pipeline
                </CardDescription>
              </div>
              <Link
                href="/runs"
                className="inline-flex items-center gap-1 text-xs font-semibold text-[#0072B2] hover:underline"
              >
                Open AI Runs <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            {!activeJob ? (
              <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-5 text-center space-y-3">
                <p className="text-slate-600">
                  Start an optimization run to diagnose bottlenecks and test a bounded price move.
                </p>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => {
                    router.push("/runs");
                    void runCycle();
                  }}
                  disabled={runningCycle}
                >
                  {runningCycle ? "Running..." : "Start First AI Run"}
                </Button>
              </div>
            ) : (
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900">
                    {activeJob.proposal
                      ? `${activeJob.proposal.target_product_name}: ${formatCents(activeJob.proposal.current_price_cents)} → ${formatCents(activeJob.proposal.proposed_price_cents)}`
                      : `Job ${activeJob.job_id}`}
                  </span>
                  <Badge variant={activeJob.status === "awaiting_approval" ? "amber" : "emerald"}>
                    {activeJob.status.replaceAll("_", " ")}
                  </Badge>
                </div>
                {activeJob.proposal && (
                  <p className="text-slate-600 leading-relaxed">{activeJob.proposal.rationale}</p>
                )}
              </div>
            )}

            <div>
              <button
                type="button"
                aria-expanded={showChannelDetails}
                onClick={() => setShowChannelDetails((v) => !v)}
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-slate-600 hover:text-slate-900 cursor-pointer"
              >
                <BarChart3 className="h-3.5 w-3.5" />
                {showChannelDetails ? (
                  <>
                    Hide Traffic Channels <ChevronUp className="h-3.5 w-3.5" />
                  </>
                ) : (
                  <>
                    Inspect Traffic Channels <ChevronDown className="h-3.5 w-3.5" />
                  </>
                )}
              </button>
              {showChannelDetails && (
                <div className="mt-2 grid gap-2 sm:grid-cols-2 text-[11px] tabular-nums">
                  {demoState.segments.map((seg) => (
                    <div
                      key={seg.segment}
                      className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 flex items-center justify-between"
                    >
                      <span className="capitalize font-medium text-slate-700">
                        {seg.segment.replaceAll("_", " ")}
                      </span>
                      <span className="text-slate-900 font-semibold">
                        {seg.conversions}/{seg.organic_visitors} ({seg.conversion_rate_pct}%)
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
