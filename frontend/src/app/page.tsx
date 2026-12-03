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
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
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
import { SpotlightCard } from "@/components/SpotlightCard";
import { useDemo } from "@/components/DemoProvider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  DARK_TOOLTIP_ITEM_STYLE,
  DARK_TOOLTIP_LABEL_STYLE,
  DARK_TOOLTIP_STYLE,
} from "@/lib/chartTheme";
import { formatCents, formatPercent } from "@/lib/utils";

const FUNNEL_GRADIENTS = [
  "url(#funnelGrad0)",
  "url(#funnelGrad1)",
  "url(#funnelGrad2)",
  "url(#funnelGrad3)",
];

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
        <SpotlightCard
          className="lg:col-span-2"
          spotlightColor="rgba(0, 114, 178, 0.22)"
          accentBar="blue"
        >
          <CardHeader>
            <div>
              <CardTitle className="flex items-center gap-2">
                <span className="rounded-lg bg-sky-50 p-1.5 text-[#0072B2]">
                  <Filter className="h-4 w-4" />
                </span>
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
                <BarChart data={funnelData} margin={{ top: 10, right: 14, left: -10, bottom: 8 }}>
                  <defs>
                    <linearGradient id="funnelGrad0" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#1e293b" />
                      <stop offset="100%" stopColor="#0f172a" />
                    </linearGradient>
                    <linearGradient id="funnelGrad1" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#0ea5e9" />
                      <stop offset="100%" stopColor="#0072B2" />
                    </linearGradient>
                    <linearGradient id="funnelGrad2" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#7dd3fc" />
                      <stop offset="100%" stopColor="#38bdf8" />
                    </linearGradient>
                    <linearGradient id="funnelGrad3" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#34d399" />
                      <stop offset="100%" stopColor="#009E73" />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis
                    dataKey="short_stage"
                    fontSize={11}
                    stroke="#475569"
                    axisLine={false}
                    tickLine={false}
                    interval={0}
                    height={32}
                  />
                  <YAxis fontSize={11} stroke="#475569" axisLine={false} tickLine={false} />
                  <Tooltip
                    cursor={{ fill: "rgba(0, 114, 178, 0.06)", radius: 8 }}
                    contentStyle={DARK_TOOLTIP_STYLE}
                    labelStyle={DARK_TOOLTIP_LABEL_STYLE}
                    itemStyle={DARK_TOOLTIP_ITEM_STYLE}
                    formatter={(val: number, _name, item) => [
                      val.toLocaleString(),
                      String(item?.payload?.stage || "Visitors"),
                    ]}
                  />
                  <Bar
                    dataKey="count"
                    name="Visitors"
                    radius={[10, 10, 0, 0]}
                    isAnimationActive
                    animationDuration={850}
                  >
                    {funnelData.map((entry, idx) => (
                      <Cell
                        key={entry.stage}
                        fill={FUNNEL_GRADIENTS[idx % FUNNEL_GRADIENTS.length]}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </SpotlightCard>

        <SpotlightCard spotlightColor="rgba(0, 158, 115, 0.24)" accentBar="emerald">
          <CardHeader>
            <div>
              <CardTitle>Bot vs Organic Traffic</CardTitle>
              <CardDescription>
                {cleanPct}% of LearnLab traffic is genuine human buyers
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent className="flex flex-col items-center">
            <div className="relative h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <defs>
                    <linearGradient id="donutCleanGrad" x1="0" y1="0" x2="1" y2="1">
                      <stop offset="0%" stopColor="#34d399" />
                      <stop offset="100%" stopColor="#009E73" />
                    </linearGradient>
                    <linearGradient id="donutBotGrad" x1="0" y1="0" x2="1" y2="1">
                      <stop offset="0%" stopColor="#fbbf24" />
                      <stop offset="100%" stopColor="#E69F00" />
                    </linearGradient>
                  </defs>
                  <Pie
                    data={donutData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={56}
                    outerRadius={84}
                    paddingAngle={4}
                    cornerRadius={6}
                    isAnimationActive
                    animationDuration={900}
                  >
                    {donutData.map((slice, idx) => (
                      <Cell
                        key={slice.name}
                        fill={idx === 0 ? "url(#donutCleanGrad)" : "url(#donutBotGrad)"}
                      />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={DARK_TOOLTIP_STYLE}
                    labelStyle={DARK_TOOLTIP_LABEL_STYLE}
                    itemStyle={DARK_TOOLTIP_ITEM_STYLE}
                  />
                  <Legend wrapperStyle={{ fontSize: "11px" }} />
                </PieChart>
              </ResponsiveContainer>
              <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center pb-6">
                <span className="text-xl font-extrabold text-slate-900 tabular-nums">
                  {cleanPct}%
                </span>
                <span className="text-[10px] font-semibold uppercase tracking-wider text-emerald-600">
                  Clean
                </span>
              </div>
            </div>
          </CardContent>
        </SpotlightCard>
      </div>

      {/* Net Profit per Round Area Chart (Stripe-style gradient curve + luminous fill) */}
      <SpotlightCard spotlightColor="rgba(0, 158, 115, 0.22)" accentBar="emerald">
        <CardHeader>
          <div>
            <CardTitle className="flex items-center gap-2">
              <span className="rounded-lg bg-emerald-50 p-1.5 text-[#009E73]">
                <TrendingUp className="h-4 w-4" />
              </span>
              Net Profit per Round
            </CardTitle>
            <CardDescription>
              Normalized net profit per clean visitor (¢/visit) across baseline rounds (B1–B6) and AI optimization cycles
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={profitSeries} margin={{ top: 12, right: 16, left: 0, bottom: 8 }}>
                <defs>
                  <linearGradient id="profitStrokeGrad" x1="0" y1="0" x2="1" y2="0">
                    <stop offset="0%" stopColor="#0072B2" />
                    <stop offset="55%" stopColor="#0ea5e9" />
                    <stop offset="100%" stopColor="#009E73" />
                  </linearGradient>
                  <linearGradient id="profitAreaFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#009E73" stopOpacity={0.32} />
                    <stop offset="55%" stopColor="#0072B2" stopOpacity={0.12} />
                    <stop offset="100%" stopColor="#0072B2" stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis
                  dataKey="round"
                  fontSize={11}
                  stroke="#475569"
                  axisLine={false}
                  tickLine={false}
                  interval={0}
                  height={30}
                />
                <YAxis
                  fontSize={11}
                  stroke="#475569"
                  axisLine={false}
                  tickLine={false}
                  tickFormatter={(val: number) => `${val}¢`}
                  domain={["auto", "auto"]}
                />
                <Tooltip
                  contentStyle={DARK_TOOLTIP_STYLE}
                  labelStyle={DARK_TOOLTIP_LABEL_STYLE}
                  itemStyle={DARK_TOOLTIP_ITEM_STYLE}
                  formatter={(val: number, _name, item) => [
                    `${val}¢ / clean visit`,
                    item?.payload?.source === "experiment" ? "AI Cycle (A/B)" : "Baseline Round",
                  ]}
                />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                <Area
                  type="monotone"
                  dataKey="netProfitPerVisitorCents"
                  name="Net Profit / Clean Visit (¢)"
                  stroke="url(#profitStrokeGrad)"
                  strokeWidth={3}
                  fill="url(#profitAreaFill)"
                  dot={{ r: 4.5, fill: "#009E73", stroke: "#ffffff", strokeWidth: 2 }}
                  activeDot={{ r: 7, fill: "#009E73", stroke: "#ffffff", strokeWidth: 2.5 }}
                  isAnimationActive
                  animationDuration={950}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </SpotlightCard>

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
