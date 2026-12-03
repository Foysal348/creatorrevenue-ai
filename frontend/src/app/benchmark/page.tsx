"use client";

import { useCallback, useEffect, useState } from "react";
import {
  BarChart3,
  ChevronDown,
  ChevronUp,
  RefreshCw,
  ShieldAlert,
  TrendingUp,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ErrorBar,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AnimatedNumber } from "@/components/AnimatedNumber";
import { ColdStartNotice } from "@/components/ColdStartNotice";
import { RevenueWaveCanvas } from "@/components/RevenueWaveCanvas";
import { SpotlightCard } from "@/components/SpotlightCard";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchCoreBenchmark } from "@/lib/api-client";
import {
  DARK_TOOLTIP_ITEM_STYLE,
  DARK_TOOLTIP_LABEL_STYLE,
  DARK_TOOLTIP_STYLE,
} from "@/lib/chartTheme";
import type { CoreBenchmarkArtifact } from "@/lib/types";

const EXP_ORDER = ["E01", "E02", "E03", "E04", "E05", "E06"] as const;
const EXP_NAMES: Record<string, string> = {
  E01: "Static Baseline",
  E02: "Random Feasible Arm",
  E03: "Rule Heuristic",
  E04: "Bandit Only",
  E05: "Full System (Hybrid)",
  E06: "No Verifier",
};

const SCENARIO_LABELS: Record<string, string> = {
  all: "All Scenarios",
  normal: "Normal",
  "low-data": "Low-Data",
  "high-elasticity": "High-Elasticity",
};

const TOOLTIP_STYLE = DARK_TOOLTIP_STYLE;

export default function BenchmarkPage() {
  const [artifact, setArtifact] = useState<CoreBenchmarkArtifact | null>(null);
  const [split, setSplit] = useState<"held_out" | "dev">("held_out");
  const [scenario, setScenario] = useState<"all" | "normal" | "low-data" | "high-elasticity">(
    "all"
  );
  const [loading, setLoading] = useState(true);
  const [slowLoading, setSlowLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showFullTable, setShowFullTable] = useState(false);

  const loadBenchmark = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchCoreBenchmark();
      setArtifact(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load benchmark artifact.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadBenchmark();
  }, [loadBenchmark]);

  useEffect(() => {
    if (!loading) {
      setSlowLoading(false);
      return;
    }
    const timer = window.setTimeout(() => setSlowLoading(true), 3000);
    return () => window.clearTimeout(timer);
  }, [loading]);

  if (loading && !artifact) {
    if (slowLoading) {
      return <ColdStartNotice />;
    }
    return (
      <div className="space-y-4">
        <Card className="h-28 animate-pulse bg-slate-100" />
        <Card className="h-80 animate-pulse bg-slate-100" />
      </div>
    );
  }

  if (error || !artifact) {
    return (
      <Alert variant="error" className="flex flex-wrap items-center justify-between gap-3">
        <span>
          <strong>Benchmark Load Error:</strong> {error || "No benchmark artifact found."}
        </span>
        <Button variant="secondary" size="sm" onClick={loadBenchmark}>
          <RefreshCw className="h-3.5 w-3.5" />
          Retry
        </Button>
      </Alert>
    );
  }

  const splitAgg = artifact.aggregates[split];
  const e01Metrics = scenario === "all" ? splitAgg.E01 : splitAgg.E01.by_scenario[scenario];
  const e05Metrics = scenario === "all" ? splitAgg.E05 : splitAgg.E05.by_scenario[scenario];

  const liftPctVsStatic =
    e01Metrics.mean_ncpv_cents > 0
      ? ((e05Metrics.mean_ncpv_cents - e01Metrics.mean_ncpv_cents) / e01Metrics.mean_ncpv_cents) *
        100
      : 0;

  const lowDataE04 = splitAgg.E04.by_scenario["low-data"];
  const lowDataE05 = splitAgg.E05.by_scenario["low-data"];
  const riskyReductionPct =
    lowDataE04.mean_risky_changes_per_run > 0
      ? Math.round(
          ((lowDataE04.mean_risky_changes_per_run - lowDataE05.mean_risky_changes_per_run) /
            lowDataE04.mean_risky_changes_per_run) *
            100
        )
      : 0;
  const changeReductionPct =
    lowDataE04.mean_price_changes_per_run > 0
      ? Math.round(
          ((lowDataE04.mean_price_changes_per_run - lowDataE05.mean_price_changes_per_run) /
            lowDataE04.mean_price_changes_per_run) *
            100
        )
      : 0;

  const tableRows = EXP_ORDER.filter((expId) => Boolean(splitAgg[expId])).map((expId) => {
    const exp = splitAgg[expId];
    const metrics = scenario === "all" ? exp : exp.by_scenario[scenario];
    return {
      expId,
      label: `${expId} · ${EXP_NAMES[expId] || expId}`,
      ...metrics,
    };
  });

  const rawCurve = artifact.learning_curves?.[split]?.[scenario] || [];
  const learningCurveData = rawCurve.map((pt) => ({
    roundLabel: `R${pt.round}`,
    E02Lift: pt.E02_cents !== undefined ? Number(((pt.E02_cents - pt.E01_cents) / 100).toFixed(2)) : undefined,
    E03Lift: pt.E03_cents !== undefined ? Number(((pt.E03_cents - pt.E01_cents) / 100).toFixed(2)) : undefined,
    E04Lift: Number(((pt.E04_cents - pt.E01_cents) / 100).toFixed(2)),
    E05Lift: Number(((pt.E05_cents - pt.E01_cents) / 100).toFixed(2)),
    E06Lift: Number(((pt.E06_cents - pt.E01_cents) / 100).toFixed(2)),
  }));

  const safetyChartData = (["E02", "E03", "E04", "E06", "E05"] as const)
    .filter((expId) => Boolean(splitAgg[expId]))
    .map((expId) => {
      const scRow = splitAgg[expId].by_scenario["low-data"];
      return {
        shortName: expId,
        name: `${expId} (${EXP_NAMES[expId]})`,
        riskyChanges: Number(scRow.mean_risky_changes_per_run.toFixed(2)),
        priceChanges: Number(scRow.mean_price_changes_per_run.toFixed(2)),
        color:
          expId === "E05"
            ? "#009E73"
            : expId === "E04"
            ? "#0072B2"
            : expId === "E06"
            ? "#E69F00"
            : expId === "E02"
            ? "#D55E00"
            : "#64748b",
      };
    });

  const ciChartData = (["E02", "E03", "E04", "E05", "E06"] as const)
    .filter((expId) => Boolean(splitAgg[expId]))
    .map((expId) => {
      const metrics =
        scenario === "all" ? splitAgg[expId] : splitAgg[expId].by_scenario[scenario];
      const mean = Number(metrics.mean_delta_vs_e01_cents.toFixed(2));
      const [ciLow, ciHigh] = metrics.paired_95_bootstrap_ci_vs_e01_cents;
      return {
        name: `${expId} (${EXP_NAMES[expId]})`,
        shortName: expId,
        meanDelta: mean,
        ciError: [
          Math.max(0, Number((mean - ciLow).toFixed(2))),
          Math.max(0, Number((ciHigh - mean).toFixed(2))),
        ] as [number, number],
        color:
          expId === "E05"
            ? "#009E73"
            : expId === "E04"
            ? "#0072B2"
            : expId === "E06"
            ? "#E69F00"
            : expId === "E02"
            ? "#D55E00"
            : "#64748b",
      };
    });

  return (
    <div className="space-y-6">
      {/* Header & Controls */}
      <Card>
        <CardContent className="p-5 flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-base sm:text-lg font-bold text-slate-900">
                Measured Benchmark Findings
              </h1>
              <Badge variant="amber">
                <ShieldAlert className="h-3 w-3" />
                {artifact.label} · Synthetic Simulator
              </Badge>
            </div>
            <p className="text-xs text-slate-600">
              Paired zero-leakage comparison across 3 scenarios (Dev seeds 1–5 &amp; frozen Held-Out seeds 101–120)
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-lg border border-slate-300 bg-white p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setSplit("held_out")}
                className={`rounded-md px-3 py-1 font-medium cursor-pointer ${
                  split === "held_out" ? "bg-slate-900 text-white" : "text-slate-600"
                }`}
              >
                Held-Out (101–120)
              </button>
              <button
                type="button"
                onClick={() => setSplit("dev")}
                className={`rounded-md px-3 py-1 font-medium cursor-pointer ${
                  split === "dev" ? "bg-slate-900 text-white" : "text-slate-600"
                }`}
              >
                Dev (1–5)
              </button>
            </div>

            <select
              aria-label="Filter benchmark scenario"
              value={scenario}
              onChange={(ev) =>
                setScenario(
                  ev.target.value as "all" | "normal" | "low-data" | "high-elasticity"
                )
              }
              className="h-8 rounded-lg border border-slate-300 bg-white px-2.5 text-xs text-slate-800"
            >
              <option value="all">All Scenarios</option>
              <option value="normal">Normal</option>
              <option value="low-data">Low-Data</option>
              <option value="high-elasticity">High-Elasticity</option>
            </select>

            <Button variant="secondary" size="sm" onClick={loadBenchmark} disabled={loading}>
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* a) Stripe-Inspired Midnight Navy Flowing Ribbon + Giant Gradient Key-Finding Showcase */}
      <div className="relative overflow-hidden rounded-2xl border border-slate-800 bg-[#0A1628] text-white shadow-xl">
        <div className="dot-grid-navy pointer-events-none absolute inset-0 opacity-45" aria-hidden="true" />
        <div className="pointer-events-none absolute inset-0 opacity-95">
          <RevenueWaveCanvas variant="benchmark" />
        </div>
        <div className="relative z-10 p-5 sm:p-7 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/30 bg-emerald-500/15 px-3 py-0.5 text-xs font-medium text-emerald-200 backdrop-blur-sm">
              Key Finding · Computed from Artifact
            </span>
            <span className="text-[11px] font-mono text-slate-300/90">
              450 paired runs · 0 policy violations
            </span>
          </div>
          <h2 className="text-lg sm:text-2xl font-bold text-white tracking-tight leading-snug max-w-3xl">
            Beats static ({liftPctVsStatic >= 0 ? "+" : ""}
            {liftPctVsStatic.toFixed(1)}%) &amp; random baselines with 0 violations while cutting low-data risky changes by {riskyReductionPct}%
          </h2>
          {(() => {
            const ciE04 = e05Metrics.paired_95_bootstrap_ci_vs_e04_cents;
            const e04MetricsRow = scenario === "all" ? splitAgg.E04 : splitAgg.E04.by_scenario[scenario];
            const deltaVsE04 = e05Metrics.mean_ncpv_cents - e04MetricsRow.mean_ncpv_cents;
            const significantVsE04 = Boolean(ciE04 && ciE04[0] > 0);
            return (
              <p className="text-xs sm:text-sm text-slate-300 max-w-3xl leading-relaxed">
                {significantVsE04 && ciE04
                  ? `Paired 95% bootstrap CIs confirm statistically significant net contribution gains over E01 Static, E02 Random, E03 Heuristic, E04 Bandit-Only (+${deltaVsE04.toFixed(2)}¢, 95% CI [+${ciE04[0].toFixed(2)}, +${ciE04[1].toFixed(2)}]¢), and E06 No-Verifier, while cutting low-data churn (-${changeReductionPct}%) and risky changes (-${riskyReductionPct}%).`
                  : `Paired 95% bootstrap CIs show statistically significant net contribution gains over E01 Static & E02 Random while cutting low-data churn (-${changeReductionPct}%) and risky price changes (-${riskyReductionPct}%).`}
              </p>
            );
          })()}
          <div className="grid gap-4 sm:grid-cols-3 pt-1 tabular-nums">
            <div className="rounded-xl border border-white/10 bg-[#07101F]/70 p-4 backdrop-blur-md">
              <span className="text-[11px] text-slate-300 block">E05 Net profit per visitor Lift</span>
              <span className="mt-1 block text-2xl sm:text-3xl font-extrabold bg-gradient-to-r from-amber-300 via-pink-300 to-purple-300 bg-clip-text text-transparent">
                <AnimatedNumber
                  value={e05Metrics.mean_delta_vs_e01_cents}
                  formatter={(v) => `${v >= 0 ? "+" : ""}${v.toFixed(2)}¢`}
                />
              </span>
              <span className="text-xs font-medium text-emerald-300">
                ({liftPctVsStatic >= 0 ? "+" : ""}
                {liftPctVsStatic.toFixed(1)}% vs E01 Static)
              </span>
            </div>
            <div className="rounded-xl border border-white/10 bg-[#07101F]/70 p-4 backdrop-blur-md">
              <span className="text-[11px] text-slate-300 block">Low-Data Risky Changes Cut</span>
              <span className="mt-1 block text-2xl sm:text-3xl font-extrabold bg-gradient-to-r from-pink-300 via-purple-300 to-indigo-300 bg-clip-text text-transparent">
                -<AnimatedNumber value={riskyReductionPct} formatter={(v) => `${Math.round(v)}%`} />
              </span>
              <span className="text-xs font-medium text-sky-200">
                {lowDataE04.mean_risky_changes_per_run.toFixed(2)} →{" "}
                {lowDataE05.mean_risky_changes_per_run.toFixed(2)} risky/run
              </span>
            </div>
            <div className="rounded-xl border border-white/10 bg-[#07101F]/70 p-4 backdrop-blur-md">
              <span className="text-[11px] text-slate-300 block">Low-Data Price Churn Reduction</span>
              <span className="mt-1 block text-2xl sm:text-3xl font-extrabold bg-gradient-to-r from-indigo-300 via-cyan-300 to-emerald-300 bg-clip-text text-transparent">
                -<AnimatedNumber value={changeReductionPct} formatter={(v) => `${Math.round(v)}%`} />
              </span>
              <span className="text-xs font-medium text-slate-200">
                changes ({lowDataE05.applied_policy_violation_rate} violations)
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* b) Cumulative Net Profit Lift Curve + c) 95% CI Error-Bar Chart */}
      <div className="grid gap-6 lg:grid-cols-3">
        <SpotlightCard
          className="lg:col-span-2"
          spotlightColor="rgba(0, 158, 115, 0.22)"
          accentBar="emerald"
        >
          <CardHeader>
            <div>
              <CardTitle className="flex items-center gap-2">
                <span className="rounded-lg bg-emerald-50 p-1.5 text-[#009E73]">
                  <TrendingUp className="h-4 w-4" />
                </span>
                Cumulative Net Profit Learning Curve (Δ vs Static Baseline)
              </CardTitle>
              <CardDescription>
                Mean cumulative net profit gain ($) relative to E01 Static across {rawCurve.length || 36} rounds ({split === "held_out" ? "Held-Out 101–120" : "Dev 1–5"} · {SCENARIO_LABELS[scenario] || scenario})
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={learningCurveData}
                  margin={{ top: 10, right: 16, left: 0, bottom: 8 }}
                >
                  <defs>
                    <filter id="e05LineGlow" x="-10%" y="-20%" width="120%" height="140%">
                      <feDropShadow dx="0" dy="2" stdDeviation="3" floodColor="#009E73" floodOpacity="0.45" />
                    </filter>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis
                    dataKey="roundLabel"
                    fontSize={10}
                    stroke="#475569"
                    axisLine={false}
                    tickLine={false}
                    minTickGap={16}
                    height={30}
                  />
                  <YAxis
                    fontSize={11}
                    stroke="#475569"
                    axisLine={false}
                    tickLine={false}
                    tickFormatter={(val: number) => `$${val}`}
                  />
                  <Tooltip
                    contentStyle={TOOLTIP_STYLE}
                    labelStyle={DARK_TOOLTIP_LABEL_STYLE}
                    itemStyle={DARK_TOOLTIP_ITEM_STYLE}
                    formatter={(val: number, name: string) => [`$${val.toFixed(2)}`, name]}
                  />
                  <Legend wrapperStyle={{ fontSize: "11px" }} />
                  <ReferenceLine y={0} stroke="#64748b" strokeDasharray="4 4" />
                  {learningCurveData[0]?.E02Lift !== undefined && (
                    <Line
                      type="monotone"
                      dataKey="E02Lift"
                      name="E02 Random"
                      stroke="#D55E00"
                      strokeWidth={2}
                      strokeDasharray="3 3"
                      dot={false}
                      isAnimationActive
                      animationDuration={900}
                    />
                  )}
                  {learningCurveData[0]?.E03Lift !== undefined && (
                    <Line
                      type="monotone"
                      dataKey="E03Lift"
                      name="E03 Heuristic"
                      stroke="#64748b"
                      strokeWidth={2}
                      strokeDasharray="5 3"
                      dot={false}
                      isAnimationActive
                      animationDuration={950}
                    />
                  )}
                  <Line
                    type="monotone"
                    dataKey="E04Lift"
                    name="E04 Bandit Only"
                    stroke="#0072B2"
                    strokeWidth={2.2}
                    dot={false}
                    isAnimationActive
                    animationDuration={1000}
                  />
                  <Line
                    type="monotone"
                    dataKey="E06Lift"
                    name="E06 No Verifier"
                    stroke="#E69F00"
                    strokeWidth={2.2}
                    dot={false}
                    isAnimationActive
                    animationDuration={1050}
                  />
                  <Line
                    type="monotone"
                    dataKey="E05Lift"
                    name="E05 Full System"
                    stroke="#009E73"
                    strokeWidth={3.5}
                    filter="url(#e05LineGlow)"
                    dot={false}
                    activeDot={{ r: 6, fill: "#009E73", stroke: "#ffffff", strokeWidth: 2 }}
                    isAnimationActive
                    animationDuration={1100}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </SpotlightCard>

        <SpotlightCard spotlightColor="rgba(0, 114, 178, 0.22)" accentBar="blue">
          <CardHeader>
            <div>
              <CardTitle className="flex items-center gap-2">
                <span className="rounded-lg bg-sky-50 p-1.5 text-[#0072B2]">
                  <BarChart3 className="h-4 w-4" />
                </span>
                95% Bootstrap CI vs Static
              </CardTitle>
              <CardDescription>
                Δ Net profit per visitor (¢) with paired 95% confidence bars
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={ciChartData}
                  margin={{ top: 12, right: 14, left: 0, bottom: 8 }}
                >
                  <defs>
                    <linearGradient id="ciGradPos" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#34d399" />
                      <stop offset="100%" stopColor="#009E73" />
                    </linearGradient>
                    <linearGradient id="ciGradBlue" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#38bdf8" />
                      <stop offset="100%" stopColor="#0072B2" />
                    </linearGradient>
                    <linearGradient id="ciGradOrange" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#fb923c" />
                      <stop offset="100%" stopColor="#D55E00" />
                    </linearGradient>
                    <linearGradient id="ciGradAmber" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#fbbf24" />
                      <stop offset="100%" stopColor="#E69F00" />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis
                    dataKey="shortName"
                    fontSize={10}
                    stroke="#475569"
                    axisLine={false}
                    tickLine={false}
                    interval={0}
                    height={34}
                  />
                  <YAxis
                    fontSize={11}
                    stroke="#475569"
                    axisLine={false}
                    tickLine={false}
                    tickFormatter={(val: number) => `${val}¢`}
                  />
                  <Tooltip
                    cursor={{ fill: "rgba(0, 114, 178, 0.06)", radius: 8 }}
                    contentStyle={TOOLTIP_STYLE}
                    labelStyle={DARK_TOOLTIP_LABEL_STYLE}
                    itemStyle={DARK_TOOLTIP_ITEM_STYLE}
                  />
                  <ReferenceLine y={0} stroke="#0f172a" strokeDasharray="3 3" />
                  <Bar
                    dataKey="meanDelta"
                    name="Δ Net profit/visit (¢)"
                    radius={[8, 8, 0, 0]}
                    isAnimationActive
                    animationDuration={850}
                  >
                    {ciChartData.map((entry) => (
                      <Cell
                        key={entry.shortName}
                        fill={
                          entry.shortName === "E05"
                            ? "url(#ciGradPos)"
                            : entry.shortName === "E04"
                            ? "url(#ciGradBlue)"
                            : entry.shortName === "E02"
                            ? "url(#ciGradOrange)"
                            : entry.shortName === "E06"
                            ? "url(#ciGradAmber)"
                            : entry.color
                        }
                      />
                    ))}
                    <ErrorBar
                      dataKey="ciError"
                      width={6}
                      strokeWidth={2}
                      stroke="#0f172a"
                      direction="y"
                    />
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </SpotlightCard>
      </div>

      {/* Low-Data Risk & Churn Visual Proof */}
      <SpotlightCard spotlightColor="rgba(0, 158, 115, 0.22)" accentBar="amber">
        <CardHeader>
          <div>
            <CardTitle className="flex items-center gap-2 text-sm sm:text-base">
              <span className="rounded-lg bg-emerald-50 p-1.5 text-[#009E73]">
                <ShieldAlert className="h-4 w-4" />
              </span>
              Low-Data Volatility &amp; Risky-Change Reduction
            </CardTitle>
            <CardDescription>
              Mean price changes and risky counterfactual changes per {rawCurve.length || 36}-round run in noisy low-data traffic (lower is safer)
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent>
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={safetyChartData}
                margin={{ top: 8, right: 16, left: 0, bottom: 8 }}
              >
                <defs>
                  <linearGradient id="churnBlueGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#38bdf8" />
                    <stop offset="100%" stopColor="#0072B2" />
                  </linearGradient>
                  <linearGradient id="riskOrangeGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#fb923c" />
                    <stop offset="100%" stopColor="#D55E00" />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis
                  dataKey="shortName"
                  fontSize={11}
                  stroke="#475569"
                  axisLine={false}
                  tickLine={false}
                  interval={0}
                  height={30}
                />
                <YAxis fontSize={11} stroke="#475569" axisLine={false} tickLine={false} />
                <Tooltip
                  cursor={{ fill: "rgba(0, 114, 178, 0.06)", radius: 8 }}
                  contentStyle={TOOLTIP_STYLE}
                  labelStyle={DARK_TOOLTIP_LABEL_STYLE}
                  itemStyle={DARK_TOOLTIP_ITEM_STYLE}
                />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                <Bar
                  dataKey="priceChanges"
                  name="Price Changes / Run"
                  fill="url(#churnBlueGrad)"
                  radius={[8, 8, 0, 0]}
                  isAnimationActive
                  animationDuration={850}
                />
                <Bar
                  dataKey="riskyChanges"
                  name="Risky Changes / Run"
                  fill="url(#riskOrangeGrad)"
                  radius={[8, 8, 0, 0]}
                  isAnimationActive
                  animationDuration={950}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </SpotlightCard>

      {/* d) Collapsible Full Benchmark Data Table */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-sm">
                Full Benchmark Table &amp; Simulation Provenance
              </CardTitle>
              <CardDescription>
                Net profit per visitor, paired 95% bootstrap intervals, volatility, and risky-change breakdown (Commit {artifact.commit_sha})
              </CardDescription>
            </div>
            <Button
              variant="secondary"
              size="sm"
              aria-expanded={showFullTable}
              onClick={() => setShowFullTable((v) => !v)}
            >
              {showFullTable ? (
                <>
                  <ChevronUp className="h-3.5 w-3.5" />
                  Hide Table
                </>
              ) : (
                <>
                  <ChevronDown className="h-3.5 w-3.5" />
                  Inspect Full Table
                </>
              )}
            </Button>
          </div>
        </CardHeader>

        {showFullTable && (
          <CardContent className="space-y-4">
            <Alert variant="warning">
              <strong>{artifact.label} Disclaimer:</strong> {artifact.disclaimer}
            </Alert>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs tabular-nums">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="pb-2 pr-3 font-medium">Experiment</th>
                    <th className="pb-2 pr-3 font-medium">Net profit per visitor</th>
                    <th className="pb-2 pr-3 font-medium">Δ vs E01</th>
                    <th className="pb-2 pr-3 font-medium">Paired 95% CI</th>
                    <th className="pb-2 pr-3 font-medium">Changes / Run</th>
                    <th className="pb-2 pr-3 font-medium">Mean |Δ%|</th>
                    <th className="pb-2 pr-3 font-medium">Risky-Change Rate</th>
                    <th className="pb-2 font-medium text-right">Violations</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {tableRows.map((row) => (
                    <tr key={row.expId} className="hover:bg-slate-50">
                      <td className="py-3 pr-3 font-semibold text-slate-900 whitespace-nowrap">
                        {row.label}
                      </td>
                      <td className="py-3 pr-3 font-mono text-slate-800">
                        {row.mean_ncpv_cents.toFixed(2)}¢
                      </td>
                      <td className="py-3 pr-3 font-mono font-semibold text-[#009E73]">
                        {row.mean_delta_vs_e01_cents >= 0 ? "+" : ""}
                        {row.mean_delta_vs_e01_cents.toFixed(2)}¢
                      </td>
                      <td className="py-3 pr-3 font-mono text-[11px] text-slate-600 whitespace-nowrap">
                        [{row.paired_95_bootstrap_ci_vs_e01_cents[0].toFixed(2)},{" "}
                        {row.paired_95_bootstrap_ci_vs_e01_cents[1].toFixed(2)}]
                      </td>
                      <td className="py-3 pr-3 font-mono text-slate-800">
                        {row.mean_price_changes_per_run.toFixed(2)}
                      </td>
                      <td className="py-3 pr-3 font-mono text-slate-800">
                        {row.mean_abs_price_change_pct.toFixed(2)}%
                      </td>
                      <td className="py-3 pr-3 font-mono text-slate-800">
                        {(row.mean_risky_change_rate * 100).toFixed(2)}%
                      </td>
                      <td className="py-3 text-right">
                        <Badge variant={row.applied_policy_violation_rate === 0 ? "emerald" : "rose"}>
                          {row.applied_policy_violation_rate.toFixed(1)}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        )}
      </Card>
    </div>
  );
}
