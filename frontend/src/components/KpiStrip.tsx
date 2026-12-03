"use client";

import { DollarSign, ShieldCheck, TrendingUp, Users } from "lucide-react";
import { AnimatedNumber } from "@/components/AnimatedNumber";
import { SpotlightCard } from "@/components/SpotlightCard";
import { CardContent } from "@/components/ui/card";
import type { DemoStateResponse } from "@/lib/types";
import { formatCents, formatPercent } from "@/lib/utils";

export function KpiStrip({ state }: { state: DemoStateResponse }) {
  const { kpis, creator_profile } = state;
  const payoutPct = Math.round(creator_profile.zyrelyx_platform_fee_rate * 100);
  const creatorPct = 100 - payoutPct;
  const cleanPct = Math.max(0, Math.min(100, 100 - kpis.bot_traffic_pct));

  const cards = [
    {
      label: `Creator Net Payout (${creatorPct}%)`,
      numericValue: kpis.creator_net_payout_cents,
      formatter: (v: number) => formatCents(Math.round(v)),
      sub: `From ${formatCents(kpis.gross_cents)} gross (${payoutPct}% platform fee)`,
      icon: DollarSign,
      accent: "text-[#009E73] bg-emerald-50",
      spotlight: "rgba(0, 158, 115, 0.30)",
      accentBar: "emerald" as const,
      barPct: creatorPct,
      barColor: "bg-gradient-to-r from-[#009E73] to-emerald-400",
    },
    {
      label: "Protected Payout Hold",
      numericValue: kpis.protected_hold_cents,
      formatter: (v: number) => formatCents(Math.round(v)),
      sub: `${creator_profile.zyrelyx_payout_hold_days}-day Zyrelyx settlement window`,
      icon: ShieldCheck,
      accent: "text-[#0072B2] bg-sky-50",
      spotlight: "rgba(0, 114, 178, 0.28)",
      accentBar: "blue" as const,
      barPct: Math.min(100, Math.round((kpis.protected_hold_cents / Math.max(1, kpis.creator_net_payout_cents)) * 100)),
      barColor: "bg-gradient-to-r from-[#0072B2] to-sky-400",
    },
    {
      label: "Creator Payout per Visitor",
      numericValue: kpis.net_rpv_cents,
      formatter: (v: number) => `${formatCents(Math.round(v))}/visit`,
      sub: `${formatPercent(kpis.organic_conversion_rate_pct)} conversion (${kpis.total_conversions} sales)`,
      icon: TrendingUp,
      accent: "text-indigo-600 bg-indigo-50",
      spotlight: "rgba(99, 102, 241, 0.28)",
      accentBar: "indigo" as const,
      barPct: Math.min(100, Math.round(kpis.organic_conversion_rate_pct * 10)),
      barColor: "bg-gradient-to-r from-indigo-500 to-sky-400",
    },
    {
      label: "Bot Traffic Filtered",
      numericValue: kpis.bot_clicks_filtered,
      formatter: (v: number) => `${Math.round(v).toLocaleString()} bots removed`,
      sub: `${kpis.bot_traffic_pct.toFixed(1)}% synthetic bots · ${cleanPct.toFixed(1)}% real buyers`,
      icon: Users,
      accent: "text-[#E69F00] bg-amber-50",
      spotlight: "rgba(230, 159, 0, 0.30)",
      accentBar: "amber" as const,
      barPct: kpis.bot_traffic_pct,
      barColor: "bg-gradient-to-r from-[#E69F00] to-amber-400",
    },
  ];

  return (
    <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4 animate-fade-up">
      {cards.map((item) => {
        const Icon = item.icon;
        return (
          <SpotlightCard
            key={item.label}
            spotlightColor={item.spotlight}
            accentBar={item.accentBar}
            tilt
          >
            <CardContent className="p-5 space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-slate-600">{item.label}</span>
                <span className={`rounded-lg p-1.5 ${item.accent}`}>
                  <Icon className="h-4 w-4" />
                </span>
              </div>
              <div className="text-xl font-bold tracking-tight text-slate-900 tabular-nums">
                <AnimatedNumber value={item.numericValue} formatter={item.formatter} />
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
                <div
                  className={`h-full rounded-full ${item.barColor} transition-all duration-500`}
                  style={{ width: `${Math.max(4, Math.min(100, item.barPct))}%` }}
                />
              </div>
              <p className="text-[11px] text-slate-500 tabular-nums">{item.sub}</p>
            </CardContent>
          </SpotlightCard>
        );
      })}
    </section>
  );
}
