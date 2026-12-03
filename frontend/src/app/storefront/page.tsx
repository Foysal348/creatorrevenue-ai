"use client";

import { useState } from "react";
import {
  ArrowRight,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  History,
  RotateCcw,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ColdStartNotice } from "@/components/ColdStartNotice";
import { SpotlightCard } from "@/components/SpotlightCard";
import { useDemo } from "@/components/DemoProvider";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  DARK_TOOLTIP_ITEM_STYLE,
  DARK_TOOLTIP_LABEL_STYLE,
  DARK_TOOLTIP_STYLE,
} from "@/lib/chartTheme";
import { formatCents, formatPercent } from "@/lib/utils";

const TOOLTIP_STYLE = DARK_TOOLTIP_STYLE;

interface PriceHistoryRow {
  versionLabel: string;
  kind: "seed" | "apply" | "rollback";
  reason: string;
  changedSkus: string[];
  "LEARN-PY-01"?: number;
  "LEARN-ML-02"?: number;
  "LEARN-INT-03"?: number;
}

interface CustomMarkerProps {
  cx?: number;
  cy?: number;
  payload?: PriceHistoryRow;
  stroke?: string;
  sku?: string;
}

function PriceVersionMarker({ cx, cy, payload, stroke = "#0072B2", sku }: CustomMarkerProps) {
  if (typeof cx !== "number" || typeof cy !== "number" || !payload) {
    return null;
  }
  const skuChangedHere = !sku || payload.changedSkus.includes(sku);
  if (skuChangedHere && payload.kind === "rollback") {
    return (
      <polygon
        points={`${cx},${cy - 6} ${cx + 6},${cy} ${cx},${cy + 6} ${cx - 6},${cy}`}
        fill="#D55E00"
        stroke="#ffffff"
        strokeWidth={1.5}
      />
    );
  }
  if (skuChangedHere && payload.kind === "apply") {
    return <circle cx={cx} cy={cy} r={5} fill={stroke} stroke="#0f172a" strokeWidth={1.5} />;
  }
  return <circle cx={cx} cy={cy} r={2.5} fill={stroke} stroke="#ffffff" strokeWidth={1} />;
}

export default function StorefrontPage() {
  const { demoState, loadingInitial, slowLoading, rollingBackActionId, rollbackStorefront, refreshWorkspace } =
    useDemo();
  const [rollbackBanner, setRollbackBanner] = useState<string | null>(null);
  const [showDetails, setShowDetails] = useState(false);
  const [selectedBanditSku, setSelectedBanditSku] = useState<string>("LEARN-PY-01");

  if (loadingInitial && !demoState) {
    return slowLoading ? <ColdStartNotice /> : <Card className="h-80 animate-pulse bg-slate-100" />;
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

  const chronologicalVersions = [...demoState.storefront_versions].reverse();
  const priceHistoryData: PriceHistoryRow[] = chronologicalVersions.map((ver, idx) => {
    const kind: PriceHistoryRow["kind"] = ver.reason.startsWith("rollback")
      ? "rollback"
      : ver.reason.startsWith("apply")
      ? "apply"
      : "seed";
    const prevSnapshot = idx > 0 ? chronologicalVersions[idx - 1].snapshot_json : [];
    const prevPriceBySku = new Map(prevSnapshot.map((item) => [item.sku, item.current_price_cents]));
    const changedSkus: string[] = [];
    const row: PriceHistoryRow = {
      versionLabel: `v${ver.version}`,
      kind,
      reason: ver.reason,
      changedSkus,
    };
    for (const item of ver.snapshot_json) {
      const prevPrice = prevPriceBySku.get(item.sku);
      if (idx > 0 && prevPrice !== undefined && prevPrice !== item.current_price_cents) {
        changedSkus.push(item.sku);
      }
      if (item.sku === "LEARN-PY-01") {
        row["LEARN-PY-01"] = Number((item.current_price_cents / 100).toFixed(2));
      } else if (item.sku === "LEARN-ML-02") {
        row["LEARN-ML-02"] = Number((item.current_price_cents / 100).toFixed(2));
      } else if (item.sku === "LEARN-INT-03") {
        row["LEARN-INT-03"] = Number((item.current_price_cents / 100).toFixed(2));
      }
    }
    return row;
  });

  const changedProductsCount = demoState.products.filter(
    (p) => p.current_price_cents !== p.baseline_price_cents
  ).length;

  const scopedBanditArms = demoState.bandit_arms.filter((arm) => arm.sku === selectedBanditSku);
  const activeBanditArms = scopedBanditArms.length > 0 ? scopedBanditArms : demoState.bandit_arms;
  const banditChartData = activeBanditArms.map((arm) => ({
    label:
      arm.price_multiplier === 1
        ? "Hold 0%"
        : `${arm.price_multiplier > 1 ? "+" : ""}${((arm.price_multiplier - 1) * 100).toFixed(1)}%`,
    posteriorPct: Number((arm.posterior_mean * 100).toFixed(1)),
    pulls: arm.pulls,
  }));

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
            </div>
            <p className="text-xs text-slate-600">
              {changedProductsCount === 0
                ? "All 3 products are currently at their original baseline prices."
                : `${changedProductsCount} product${changedProductsCount > 1 ? "s have" : " has"} an active AI-optimized sandbox price.`}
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

      {/* Hero Visual: Price History Line Chart with Apply & Rollback Markers */}
      <SpotlightCard spotlightColor="rgba(0, 114, 178, 0.22)" accentBar="blue">
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="flex items-center gap-2">
                <span className="rounded-lg bg-sky-50 p-1.5 text-[#0072B2]">
                  <History className="h-4 w-4" />
                </span>
                Price History Across Storefront Versions
              </CardTitle>
              <CardDescription>
                Every approved change and rollback is versioned so prices can be audited and reverted safely
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-[11px]">
              <span className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-slate-700">
                <span className="h-2.5 w-2.5 rounded-full bg-white ring-2 ring-slate-900" />
                Applied Change
              </span>
              <span className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-slate-700">
                <span className="h-2 w-2 rotate-45 bg-[#D55E00]" />
                Rollback
              </span>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={priceHistoryData} margin={{ top: 12, right: 24, left: 0, bottom: 8 }}>
                <defs>
                  <filter id="priceGlow" x="-10%" y="-20%" width="120%" height="140%">
                    <feDropShadow dx="0" dy="2" stdDeviation="2.5" floodColor="#0072B2" floodOpacity="0.22" />
                  </filter>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis
                  dataKey="versionLabel"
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
                  tickFormatter={(val: number) => `$${val}`}
                  domain={[
                    (min: number) => Math.max(0, Math.floor(min - 4)),
                    (max: number) => Math.ceil(max + 4),
                  ]}
                />
                <Tooltip
                  contentStyle={TOOLTIP_STYLE}
                  labelStyle={DARK_TOOLTIP_LABEL_STYLE}
                  itemStyle={DARK_TOOLTIP_ITEM_STYLE}
                />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                <Line
                  type="stepAfter"
                  dataKey="LEARN-PY-01"
                  name="Python Kit"
                  stroke="#0072B2"
                  strokeWidth={3}
                  filter="url(#priceGlow)"
                  dot={<PriceVersionMarker stroke="#0072B2" sku="LEARN-PY-01" />}
                  isAnimationActive
                  animationDuration={850}
                />
                <Line
                  type="stepAfter"
                  dataKey="LEARN-ML-02"
                  name="ML Bundle"
                  stroke="#009E73"
                  strokeWidth={3}
                  filter="url(#priceGlow)"
                  dot={<PriceVersionMarker stroke="#009E73" sku="LEARN-ML-02" />}
                  isAnimationActive
                  animationDuration={950}
                />
                <Line
                  type="stepAfter"
                  dataKey="LEARN-INT-03"
                  name="Interview Guide"
                  stroke="#E69F00"
                  strokeWidth={3}
                  dot={<PriceVersionMarker stroke="#E69F00" sku="LEARN-INT-03" />}
                  isAnimationActive
                  animationDuration={1050}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </SpotlightCard>

      {/* Before / After Price Cards with Arrow, % Change & Margin Split */}
      <div className="grid gap-4 md:grid-cols-3">
        {demoState.products.map((prod, idx) => {
          const feeCents = Math.round(prod.current_price_cents * 0.1);
          const marginCents = Math.max(0, prod.current_price_cents - prod.cost_cents - feeCents);
          const marginPct =
            prod.current_price_cents > 0 ? (marginCents / prod.current_price_cents) * 100 : 0;
          const costPct =
            prod.current_price_cents > 0
              ? (prod.cost_cents / prod.current_price_cents) * 100
              : 0;
          const feePct = 10;
          const deltaPct =
            prod.baseline_price_cents > 0
              ? ((prod.current_price_cents - prod.baseline_price_cents) /
                  prod.baseline_price_cents) *
                100
              : 0;
          const priceChanged = prod.current_price_cents !== prod.baseline_price_cents;
          const cardAccent = priceChanged
            ? ("emerald" as const)
            : idx === 0
            ? ("blue" as const)
            : idx === 1
            ? ("emerald" as const)
            : ("indigo" as const);

          return (
            <SpotlightCard
              key={prod.sku}
              tilt
              accentBar={cardAccent}
              spotlightColor={
                priceChanged
                  ? "rgba(0, 158, 115, 0.32)"
                  : idx === 0
                  ? "rgba(0, 114, 178, 0.28)"
                  : idx === 1
                  ? "rgba(0, 158, 115, 0.28)"
                  : "rgba(99, 102, 241, 0.28)"
              }
              className="flex flex-col justify-between"
            >
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <Badge variant="sky">Rank #{prod.superlink_rank}</Badge>
                  <Badge variant={priceChanged ? "emerald" : "default"}>
                    {priceChanged ? formatPercent(deltaPct, true) : "At Baseline"}
                  </Badge>
                </div>
                <CardTitle className="pt-2 text-base">{prod.name}</CardTitle>
                <CardDescription>
                  Clean conversion: {formatPercent(prod.organic_cvr_pct)} · {prod.bot_clicks} bots excluded
                </CardDescription>
              </CardHeader>

              <CardContent className="space-y-3 text-xs tabular-nums">
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-1">
                  <span className="text-[11px] text-slate-500 block">Before → Current Price</span>
                  <div className="flex items-center gap-2 text-base font-bold text-slate-900">
                    <span className={priceChanged ? "text-slate-500 line-through font-medium text-sm" : ""}>
                      {formatCents(prod.baseline_price_cents)}
                    </span>
                    <ArrowRight className="h-4 w-4 text-[#0072B2] shrink-0" />
                    <span className={priceChanged ? "text-[#009E73]" : "text-slate-900"}>
                      {formatCents(prod.current_price_cents)}
                    </span>
                  </div>
                </div>

                <div className="space-y-1.5">
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="text-slate-600">Creator Net Margin</span>
                    <span className="font-bold text-[#009E73]">{marginPct.toFixed(1)}% (min 20%)</span>
                  </div>
                  <div className="flex h-2 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className="bg-[#009E73]"
                      style={{ width: `${Math.max(0, marginPct)}%` }}
                      title={`Creator Margin ${marginPct.toFixed(1)}%`}
                    />
                    <div
                      className="bg-[#0072B2]"
                      style={{ width: `${feePct}%` }}
                      title="Zyrelyx 10% fee"
                    />
                    <div
                      className="bg-slate-400"
                      style={{ width: `${Math.max(0, costPct)}%` }}
                      title={`Variable Cost ${costPct.toFixed(1)}%`}
                    />
                  </div>
                  <div className="flex justify-between text-[10px] text-slate-500">
                    <span>Net {formatCents(marginCents)}</span>
                    <span>10% Zyrelyx Fee</span>
                    <span>Cost {formatCents(prod.cost_cents)}</span>
                  </div>
                </div>
              </CardContent>
            </SpotlightCard>
          );
        })}
      </div>

      {/* Compact Live Buyer Superlink Preview */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="flex items-center gap-2">
                <ShoppingBag className="h-4 w-4 text-[#009E73]" />
                Buyer Superlink Preview (Sandbox — No Payments)
              </CardTitle>
              <CardDescription>
                What visitors see on {demoState.creator_profile.superlink_url} at v{demoState.current_version}
              </CardDescription>
            </div>
            <Badge variant="amber">SIMULATION</Badge>
          </div>
        </CardHeader>
        <CardContent>
          <div className="rounded-xl border border-slate-800 bg-slate-900 p-4 text-white grid gap-3 sm:grid-cols-3">
            {demoState.products.map((prod) => {
              const discounted = prod.current_price_cents < prod.baseline_price_cents;
              return (
                <div
                  key={prod.sku}
                  className="rounded-lg border border-slate-800 bg-slate-800/80 p-3 flex items-center justify-between gap-2"
                >
                  <div>
                    <span className="inline-flex items-center gap-1 text-[10px] text-teal-300">
                      <ExternalLink className="h-2.5 w-2.5" /> #{prod.superlink_rank}
                    </span>
                    <p className="text-xs font-semibold text-white">{prod.name}</p>
                  </div>
                  <div className="text-right tabular-nums">
                    <span className="text-sm font-bold text-white block">
                      {formatCents(prod.current_price_cents)}
                    </span>
                    {discounted && (
                      <span className="text-[10px] line-through text-slate-400">
                        {formatCents(prod.baseline_price_cents)}
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Collapsible Technical Evidence: Version Table, Readable Audit Trail, Bandit Chart */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="flex items-center gap-2 text-sm">
                <ShieldCheck className="h-4 w-4 text-[#0072B2]" />
                Version Snapshots, Audit Events &amp; Bandit Learning
              </CardTitle>
              <CardDescription>
                Expand technical provenance, full version history, and arm posterior weights
              </CardDescription>
            </div>
            <Button
              variant="secondary"
              size="sm"
              aria-expanded={showDetails}
              onClick={() => setShowDetails((v) => !v)}
            >
              {showDetails ? (
                <>
                  <ChevronUp className="h-3.5 w-3.5" />
                  Hide Details
                </>
              ) : (
                <>
                  <ChevronDown className="h-3.5 w-3.5" />
                  Inspect Evidence
                </>
              )}
            </Button>
          </div>
        </CardHeader>

        {showDetails && (
          <CardContent className="space-y-6">
            <div className="grid gap-6 lg:grid-cols-2">
              <div className="space-y-2">
                <h4 className="text-xs font-semibold text-slate-800">Version Snapshots</h4>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs tabular-nums">
                    <thead>
                      <tr className="border-b border-slate-200 text-slate-500">
                        <th className="pb-2 pr-3 font-medium">Ver</th>
                        <th className="pb-2 pr-3 font-medium">Reason</th>
                        <th className="pb-2 font-medium">Prices</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200">
                      {demoState.storefront_versions.map((ver) => (
                        <tr key={ver.id}>
                          <td className="py-2 pr-3 font-semibold text-slate-900">v{ver.version}</td>
                          <td className="py-2 pr-3 text-slate-600">{ver.reason}</td>
                          <td className="py-2 text-[11px] text-slate-700">
                            {ver.snapshot_json
                              .map((s) => `${s.sku}: ${formatCents(s.current_price_cents)}`)
                              .join(" · ")}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="space-y-2">
                <h4 className="text-xs font-semibold text-slate-800">Audit Events</h4>
                <div className="space-y-2">
                  {demoState.audit_events.slice(0, 8).map((ev) => (
                    <div
                      key={ev.id}
                      className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px]"
                    >
                      <Badge variant={ev.event_type.includes("CONFLICT") ? "rose" : "emerald"}>
                        {ev.event_type}
                      </Badge>
                      <span className="text-slate-600">
                        {ev.payload_json.target_sku ? `${String(ev.payload_json.target_sku)} · ` : ""}
                        {ev.payload_json.after_version
                          ? `v${String(ev.payload_json.before_version)} → v${String(ev.payload_json.after_version)}`
                          : ev.created_at
                          ? new Date(ev.created_at).toLocaleTimeString()
                          : ""}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-xs font-semibold text-slate-800 flex items-center gap-1.5">
                  <Sparkles className="h-3.5 w-3.5 text-[#0072B2]" />
                  Bandit Strategy Posterior Confidence (%)
                </h4>
                <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Select SKU bandit posteriors">
                  {[
                    { sku: "LEARN-PY-01", short: "Python Kit" },
                    { sku: "LEARN-ML-02", short: "ML Bundle" },
                    { sku: "LEARN-INT-03", short: "Interview Guide" },
                  ].map((item) => {
                    const active = selectedBanditSku === item.sku;
                    return (
                      <button
                        key={item.sku}
                        type="button"
                        onClick={() => setSelectedBanditSku(item.sku)}
                        aria-pressed={active}
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium transition-colors cursor-pointer ${
                          active
                            ? "bg-slate-900 text-white"
                            : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                        }`}
                      >
                        {item.short}
                      </button>
                    );
                  })}
                </div>
              </div>
              <div className="h-44 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={banditChartData}
                    margin={{ top: 6, right: 12, left: -8, bottom: 10 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis
                      dataKey="label"
                      fontSize={10}
                      stroke="#475569"
                      interval={0}
                      angle={-20}
                      textAnchor="end"
                      height={42}
                    />
                    <YAxis fontSize={10} stroke="#475569" unit="%" domain={[0, 100]} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Bar
                      dataKey="posteriorPct"
                      name="Posterior Mean (%)"
                      fill="#0072B2"
                      radius={[4, 4, 0, 0]}
                      isAnimationActive={false}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </CardContent>
        )}
      </Card>
    </div>
  );
}
