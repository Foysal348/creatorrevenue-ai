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
import { ColdStartNotice } from "@/components/ColdStartNotice";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchCoreBenchmark } from "@/lib/api-client";
import type { CoreBenchmarkArtifact } from "@/lib/types";

const EXP_ORDER = ["E01", "E04", "E05", "E06"] as const;
const EXP_NAMES: Record<string, string> = {
  E01: "Static Baseline",
  E04: "Bandit Only",
  E05: "Full System (Hybrid)",
  E06: "No Verifier",
};

const TOOLTIP_STYLE = {
  borderRadius: "12px",
  border: "1px solid #e2e8f0",
  boxShadow: "0 10px 25px -10px rgba(15,23,42,0.15)",
  fontSize: "12px",
};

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
  const e04Metrics = scenario === "all" ? splitAgg.E04 : splitAgg.E04.by_scenario[scenario];
  const e05Metrics = scenario === "all" ? splitAgg.E05 : splitAgg.E05.by_scenario[scenario];

  const liftPctVsStatic =
    e01Metrics.mean_ncpv_cents > 0
      ? ((e05Metrics.mean_ncpv_cents - e01Metrics.mean_ncpv_cents) / e01Metrics.mean_ncpv_cents) *
        100
      : 0;
  const e04LiftPct =
    e01Metrics.mean_ncpv_cents > 0
      ? ((e04Metrics.mean_ncpv_cents - e01Metrics.mean_ncpv_cents) / e01Metrics.mean_ncpv_cents) *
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

  const tableRows = EXP_ORDER.map((expId) => {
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
    E01: Number((pt.E01_cents / 100).toFixed(2)),
    E04: Number((pt.E04_cents / 100).toFixed(2)),
    E05: Number((pt.E05_cents / 100).toFixed(2)),
    E06: Number((pt.E06_cents / 100).toFixed(2)),
  }));

  const ciChartData = (["E04", "E05", "E06"] as const).map((expId) => {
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
      color: expId === "E05" ? "#009E73" : expId === "E04" ? "#0072B2" : "#E69F00",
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
                {artifact.label} · {artifact.data_source}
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
              <option value="normal">normal</option>
              <option value="low-data">low-data</option>
              <option value="high-elasticity">high-elasticity</option>
            </select>

            <Button variant="secondary" size="sm" onClick={loadBenchmark} disabled={loading}>
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* a) Dynamic Key-Finding Headline Card (Computed from Artifact) */}
      <Card className="border-emerald-200 bg-gradient-to-br from-white to-emerald-50/40">
        <CardContent className="p-5 sm:p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Badge variant="emerald">Key Finding · Computed from Artifact</Badge>
            <Badge variant="amber">SIMULATION</Badge>
          </div>
          <h2 className="text-base sm:text-xl font-bold text-slate-900 leading-snug">
            Similar Net profit per visitor lift as bandit-only ({liftPctVsStatic >= 0 ? "+" : ""}
            {liftPctVsStatic.toFixed(1)}% vs {e04LiftPct >= 0 ? "+" : ""}
            {e04LiftPct.toFixed(1)}%), with {riskyReductionPct}% fewer risky changes in low-data conditions
          </h2>
          <div className="grid gap-3 sm:grid-cols-3 text-xs tabular-nums">
            <div className="rounded-xl border border-slate-200 bg-white p-3">
              <span className="text-slate-500 block">E05 Net profit per visitor Lift</span>
              <span className="text-base font-bold text-[#009E73]">
                {e05Metrics.mean_delta_vs_e01_cents >= 0 ? "+" : ""}
                {e05Metrics.mean_delta_vs_e01_cents.toFixed(2)}c ({liftPctVsStatic >= 0 ? "+" : ""}
                {liftPctVsStatic.toFixed(1)}%)
              </span>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-3">
              <span className="text-slate-500 block">Low-Data Risky Changes Cut</span>
              <span className="text-base font-bold text-[#0072B2]">
                {lowDataE04.mean_risky_changes_per_run.toFixed(2)} →{" "}
                {lowDataE05.mean_risky_changes_per_run.toFixed(2)} (-{riskyReductionPct}%)
              </span>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-3">
              <span className="text-slate-500 block">Low-Data Price Churn Reduction</span>
              <span className="text-base font-bold text-slate-900">
                -{changeReductionPct}% changes ({lowDataE05.applied_policy_violation_rate} violations)
              </span>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* b) Hero Cumulative Learning Curve + c) 95% CI Error-Bar Chart */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <TrendingUp className="h-4 w-4 text-[#009E73]" />
                  Cumulative Net Profit Learning Curve
                </CardTitle>
                <CardDescription>
                  Mean cumulative net profit ($) across 12 rounds ({split === "held_out" ? "Held-Out 101–120" : "Dev 1–5"} · {scenario})
                </CardDescription>
              </div>
              <Badge variant="amber">SIMULATION</Badge>
            </div>
          </CardHeader>
          <CardContent>
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={learningCurveData}
                  margin={{ top: 8, right: 14, left: -8, bottom: 8 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis
                    dataKey="roundLabel"
                    fontSize={10}
                    stroke="#475569"
                    interval={0}
                    angle={-30}
                    textAnchor="end"
                    height={42}
                  />
                  <YAxis fontSize={11} stroke="#475569" unit="$" />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Legend wrapperStyle={{ fontSize: "11px" }} />
                  <Line
                    type="monotone"
                    dataKey="E01"
                    name="E01 Static"
                    stroke="#64748b"
                    strokeWidth={2}
                    strokeDasharray="4 4"
                    dot={false}
                    isAnimationActive={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="E04"
                    name="E04 Bandit Only"
                    stroke="#0072B2"
                    strokeWidth={2}
                    dot={false}
                    isAnimationActive={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="E06"
                    name="E06 No Verifier"
                    stroke="#E69F00"
                    strokeWidth={2}
                    dot={false}
                    isAnimationActive={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="E05"
                    name="E05 Full System"
                    stroke="#009E73"
                    strokeWidth={3}
                    dot={{ r: 3 }}
                    isAnimationActive={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <BarChart3 className="h-4 w-4 text-[#0072B2]" />
                  95% Bootstrap CI vs Static
                </CardTitle>
                <CardDescription>
                  Δ Net profit per visitor (cents) with paired 95% confidence bars
                </CardDescription>
              </div>
              <Badge variant="amber">SIMULATION</Badge>
            </div>
          </CardHeader>
          <CardContent>
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={ciChartData}
                  margin={{ top: 12, right: 14, left: -8, bottom: 8 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="shortName" fontSize={10} stroke="#475569" interval={0} height={34} />
                  <YAxis fontSize={11} stroke="#475569" unit="c" />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <ReferenceLine y={0} stroke="#0f172a" strokeDasharray="3 3" />
                  <Bar
                    dataKey="meanDelta"
                    name="Δ Net profit per visitor (c)"
                    radius={[6, 6, 0, 0]}
                    isAnimationActive={false}
                  >
                    {ciChartData.map((entry) => (
                      <Cell key={entry.shortName} fill={entry.color} />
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
        </Card>
      </div>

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
            <Button variant="secondary" size="sm" onClick={() => setShowFullTable((v) => !v)}>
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
                        {row.mean_ncpv_cents.toFixed(2)}c
                      </td>
                      <td className="py-3 pr-3 font-mono font-semibold text-[#009E73]">
                        {row.mean_delta_vs_e01_cents >= 0 ? "+" : ""}
                        {row.mean_delta_vs_e01_cents.toFixed(2)}c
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
