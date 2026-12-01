"use client";

import { DollarSign, ShieldCheck, TrendingUp, Users } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import type { DemoStateResponse } from "@/lib/types";
import { formatCurrency, formatPercent } from "@/lib/utils";

export function KpiStrip({ state }: { state: DemoStateResponse }) {
  const { kpis, creator_profile } = state;

  const cards = [
    {
      label: "Creator Net Payout (90%)",
      value: formatCurrency(kpis.creator_net_payout),
      sub: `Gross ${formatCurrency(kpis.gross_revenue)} · Zyrelyx 10% fee (${formatCurrency(kpis.zyrelyx_platform_fee)})`,
      icon: DollarSign,
      accent: "text-emerald-400",
    },
    {
      label: "Protected Payout Hold",
      value: formatCurrency(kpis.protected_hold_amount),
      sub: `${creator_profile.zyrelyx_payout_hold_days}-day Zyrelyx settlement window`,
      icon: ShieldCheck,
      accent: "text-sky-400",
    },
    {
      label: "Organic Conversion & RPV",
      value: `${formatPercent(kpis.organic_conversion_rate_pct)} · ${formatCurrency(kpis.net_rpv)}/visit`,
      sub: `${kpis.total_conversions} conversions across ${kpis.organic_visitors.toLocaleString()} clean visits`,
      icon: TrendingUp,
      accent: "text-violet-400",
    },
    {
      label: "Analytics Integrity Filter",
      value: `${kpis.bot_clicks_filtered.toLocaleString()} bots excluded`,
      sub: `${formatPercent(kpis.bot_traffic_pct)} of ${kpis.total_raw_visitors.toLocaleString()} raw Superlink clicks filtered`,
      icon: Users,
      accent: "text-amber-400",
    },
  ];

  return (
    <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {cards.map((item) => {
        const Icon = item.icon;
        return (
          <Card key={item.label}>
            <CardContent className="p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-400">{item.label}</span>
                <Icon className={`h-4 w-4 ${item.accent}`} />
              </div>
              <div className="mt-2 text-xl font-bold tracking-tight text-white">{item.value}</div>
              <p className="mt-1 text-[11px] text-slate-400">{item.sub}</p>
            </CardContent>
          </Card>
        );
      })}
    </section>
  );
}
