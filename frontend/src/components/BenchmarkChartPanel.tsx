"use client";

import { RefreshCw, BarChart3 } from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { BenchmarkResponse } from "@/lib/types";
import { formatCurrency, formatPercent } from "@/lib/utils";

interface BenchmarkChartPanelProps {
  benchmark: BenchmarkResponse | null;
  loading: boolean;
  onRerunBenchmark: () => void;
}

export function BenchmarkChartPanel({
  benchmark,
  loading,
  onRerunBenchmark,
}: BenchmarkChartPanelProps) {
  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2">
              <BarChart3 className="h-4 w-4 text-emerald-400" />
              Reproducible Policy Benchmark (Simulated)
            </CardTitle>
            <CardDescription>
              Cumulative 90% Creator Net Payout across 30 seeded storefront rounds (Static vs Heuristic vs Contextual Bandit)
            </CardDescription>
          </div>
          <div className="flex items-center gap-2">
            {benchmark && (
              <Badge variant="emerald">
                vs Static: {formatPercent(benchmark.summary.lift_vs_static_pct, true)}
              </Badge>
            )}
            <Button variant="secondary" size="sm" onClick={onRerunBenchmark} disabled={loading}>
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Re-run Seeded Benchmark
            </Button>
          </div>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        {benchmark && (
          <div className="grid gap-3 sm:grid-cols-3 text-xs">
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <span className="text-slate-400 block">Static Baseline (Simulated)</span>
              <span className="text-base font-semibold text-slate-200">
                {formatCurrency(benchmark.summary.static_baseline_total_net)}
              </span>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <span className="text-slate-400 block">Fixed -10% Heuristic (Simulated)</span>
              <span className="text-base font-semibold text-sky-300">
                {formatCurrency(benchmark.summary.rule_heuristic_total_net)}
              </span>
            </div>
            <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3">
              <span className="text-emerald-200 block">CreatorRevenue AI Bandit (Simulated)</span>
              <span className="text-base font-bold text-emerald-300">
                {formatCurrency(benchmark.summary.creatorrevenue_ai_total_net)}
              </span>
            </div>
          </div>
        )}

        <div className="h-72 w-full">
          {benchmark ? (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={benchmark.series} margin={{ top: 8, right: 16, left: 4, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis
                  dataKey="round"
                  stroke="#94a3b8"
                  fontSize={11}
                  tickFormatter={(v) => `R${v}`}
                />
                <YAxis
                  stroke="#94a3b8"
                  fontSize={11}
                  tickFormatter={(v) => `$${Math.round(Number(v) / 1000)}k`}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "#334155",
                    borderRadius: "8px",
                    fontSize: "12px",
                  }}
                />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
                <Line
                  type="monotone"
                  dataKey="creatorrevenue_ai_net"
                  name="CreatorRevenue AI (Bandit)"
                  stroke="#10b981"
                  strokeWidth={2.5}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="rule_heuristic_net"
                  name="Rule Heuristic (-10%)"
                  stroke="#38bdf8"
                  strokeWidth={1.8}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="static_baseline_net"
                  name="Static Baseline"
                  stroke="#94a3b8"
                  strokeWidth={1.6}
                  strokeDasharray="4 4"
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div className="flex h-full items-center justify-center text-xs text-slate-500">
              Loading reproducible benchmark simulation...
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
