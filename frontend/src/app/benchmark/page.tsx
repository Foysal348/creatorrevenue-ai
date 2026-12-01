"use client";

import { useCallback, useEffect, useState } from "react";
import { BarChart3, RefreshCw, ShieldAlert } from "lucide-react";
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
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchCoreBenchmark } from "@/lib/api-client";
import type { CoreBenchmarkArtifact } from "@/lib/types";

const EXP_ORDER = ["E01", "E04", "E05", "E06"] as const;
const EXP_NAMES: Record<string, string> = {
  E01: "E01 · Static Baseline",
  E04: "E04 · Bandit Only",
  E05: "E05 · Full Hybrid System",
  E06: "E06 · No Verifier (Policy ON)",
};

export default function BenchmarkPage() {
  const [artifact, setArtifact] = useState<CoreBenchmarkArtifact | null>(null);
  const [split, setSplit] = useState<"held_out" | "dev">("held_out");
  const [scenario, setScenario] = useState<"all" | "normal" | "low-data" | "high-elasticity">(
    "all"
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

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

  if (loading && !artifact) {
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
  const tableRows = EXP_ORDER.map((expId) => {
    const exp = splitAgg[expId];
    const metrics = scenario === "all" ? exp : exp.by_scenario[scenario];
    return {
      expId,
      label: EXP_NAMES[expId] || expId,
      ...metrics,
    };
  });

  const scenarioChartData = (["normal", "low-data", "high-elasticity"] as const).map((sc) => ({
    scenario: sc,
    E04: Number(splitAgg.E04.by_scenario[sc].mean_delta_vs_e01_cents.toFixed(2)),
    E05: Number(splitAgg.E05.by_scenario[sc].mean_delta_vs_e01_cents.toFixed(2)),
    E06: Number(splitAgg.E06.by_scenario[sc].mean_delta_vs_e01_cents.toFixed(2)),
  }));

  const secondaryChartData = (["E04", "E05", "E06"] as const).map((expId) => ({
    experiment: expId,
    overallChanges: Number(splitAgg[expId].mean_price_changes_per_run.toFixed(2)),
    lowDataChanges: Number(splitAgg[expId].by_scenario["low-data"].mean_price_changes_per_run.toFixed(2)),
    lowDataRiskyPct: Number(
      (splitAgg[expId].by_scenario["low-data"].mean_risky_change_rate * 100).toFixed(2)
    ),
  }));

  return (
    <div className="space-y-6">
      <Card>
        <CardContent className="p-5 flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-base sm:text-lg font-bold text-slate-900">
                Reproducible Core Benchmark ({artifact.label})
              </h1>
              <Badge variant="amber">
                <ShieldAlert className="h-3 w-3" />
                {artifact.label} · {artifact.data_source}
              </Badge>
              <Badge variant="sky">Commit {artifact.commit_sha}</Badge>
              <Badge variant="default">Python {artifact.python_version}</Badge>
            </div>
            <p className="text-xs text-slate-600">
              Zero-oracle-leakage comparison across LearnLab × 3 scenarios · Dev seeds 1–5 & Held-Out
              seeds 101–120 · Shared α_UCB={artifact.config.shared_bandit_hyperparameters.alpha_ucb}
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

      <Alert variant="warning">
        <strong>{artifact.label} Disclaimer:</strong> {artifact.disclaimer}
      </Alert>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <BarChart3 className="h-4 w-4 text-teal-600" />
            Aggregate Primary & Secondary Metrics ({split === "held_out" ? "Held-Out 101–120" : "Dev 1–5"} ·{" "}
            {scenario === "all" ? "All Scenarios" : scenario})
          </CardTitle>
          <CardDescription>
            Net contribution per visitor (cents), paired 95% bootstrap CI vs E01, price volatility, and risky-change rate
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="pb-2 pr-3 font-medium">Experiment</th>
                  <th className="pb-2 pr-3 font-medium">Mean NCPV</th>
                  <th className="pb-2 pr-3 font-medium">Δ vs E01</th>
                  <th className="pb-2 pr-3 font-medium">Paired 95% Bootstrap CI</th>
                  <th className="pb-2 pr-3 font-medium">Changes / Run</th>
                  <th className="pb-2 pr-3 font-medium">Mean |Δ%|</th>
                  <th className="pb-2 pr-3 font-medium">Risky-Change Rate</th>
                  <th className="pb-2 pr-3 font-medium">Risky-Round Rate</th>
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
                    <td className="py-3 pr-3 font-mono font-semibold text-teal-700">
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
                    <td className="py-3 pr-3 font-mono text-slate-800">
                      {(row.mean_risky_round_rate * 100).toFixed(2)}%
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
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Net Contribution Lift vs E01 by Scenario (SIMULATION)</CardTitle>
            <CardDescription>
              Mean Δ NCPV (cents) across normal, low-data, and high-elasticity scenarios
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={scenarioChartData} margin={{ top: 8, right: 12, left: 0, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="scenario" fontSize={11} stroke="#475569" />
                  <YAxis fontSize={11} stroke="#475569" unit="c" />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Bar dataKey="E04" name="E04 (Bandit Only)" fill="#0284c7" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                  <Bar dataKey="E05" name="E05 (Full System)" fill="#0d9488" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                  <Bar dataKey="E06" name="E06 (No Verifier)" fill="#64748b" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Verifier Impact: Price Volatility & Risky-Change Rate (SIMULATION)</CardTitle>
            <CardDescription>
              Comparing price changes/run and low-data risky-change rate (%) across E04, E05, E06
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={secondaryChartData} margin={{ top: 8, right: 12, left: 0, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="experiment" fontSize={11} stroke="#475569" />
                  <YAxis fontSize={11} stroke="#475569" />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Bar dataKey="overallChanges" name="Price Changes/Run" fill="#0f172a" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                  <Bar dataKey="lowDataChanges" name="Low-Data Changes/Run" fill="#0d9488" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                  <Bar dataKey="lowDataRiskyPct" name="Low-Data Risky Rate %" fill="#d97706" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Honest Benchmark Findings (SIMULATION)</CardTitle>
          <CardDescription>Summary documented in docs/BENCHMARK.md</CardDescription>
        </CardHeader>
        <CardContent className="space-y-2 text-xs text-slate-700 leading-relaxed">
          <p>
            <strong>1. Revenue lift comes from shared bandit learning:</strong> On held-out seeds
            101–120, E04 (+3.97c), E05 (+3.95c), and E06 (+3.80c) achieve similar net contribution
            gains over E01 (101.30c) under identical hyperparameters (α_UCB=0.45) and hard §06 bounds.
          </p>
          <p>
            <strong>2. Verifier role measured by secondary metrics:</strong> In the noisy{" "}
            <code>low-data</code> regime, E05 reduces price changes per run from{" "}
            {splitAgg.E04.by_scenario["low-data"].mean_price_changes_per_run.toFixed(2)} (E04) /{" "}
            {splitAgg.E06.by_scenario["low-data"].mean_price_changes_per_run.toFixed(2)} (E06) to{" "}
            <strong>
              {splitAgg.E05.by_scenario["low-data"].mean_price_changes_per_run.toFixed(2)}
            </strong>
            , and cuts low-data risky-round rate from{" "}
            {(splitAgg.E04.by_scenario["low-data"].mean_risky_round_rate * 100).toFixed(1)}% /{" "}
            {(splitAgg.E06.by_scenario["low-data"].mean_risky_round_rate * 100).toFixed(1)}% down to{" "}
            <strong>
              {(splitAgg.E05.by_scenario["low-data"].mean_risky_round_rate * 100).toFixed(1)}%
            </strong>{" "}
            with zero policy violations.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
