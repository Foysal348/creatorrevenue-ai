"use client";

import { useState } from "react";
import {
  ChevronDown,
  ChevronUp,
  Cpu,
  Download,
  Lock,
  Network,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { LiveOrchestrationGraph } from "@/components/LiveOrchestrationGraph";
import { SpotlightCard } from "@/components/SpotlightCard";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function ArchitecturePage() {
  const [showSpecs, setShowSpecs] = useState(false);

  const pillars = [
    {
      title: "1. Zero Exposed Secrets",
      desc: "All browser requests stay on Vercel /api/v1/*, which injects X-Gateway-Secret server-side and forwards safely to FastAPI.",
      icon: Lock,
      accent: "text-[#0072B2] bg-sky-50",
    },
    {
      title: "2. Four Coordinated Agents",
      desc: "LangGraph routes cleanly from Audience diagnosis → Bandit Pricing → Verifier guardrails (with revision loop) → Human approval.",
      icon: Cpu,
      accent: "text-[#009E73] bg-emerald-50",
    },
    {
      title: "3. Deterministic Safety Lock",
      desc: "An integer-cent policy gate enforces ±15% max step, ≤20% baseline discount, and ≥20% margin before simulation and again at apply.",
      icon: ShieldCheck,
      accent: "text-[#E69F00] bg-amber-50",
    },
    {
      title: "4. Honest Evaluation & Recovery",
      desc: "Zero-oracle-leakage benchmarks verify risk reduction while optimistic version locks (409) and one-click rollbacks protect the storefront.",
      icon: Sparkles,
      accent: "text-[#0072B2] bg-indigo-50",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Stripe-Inspired Live Animated Orchestration Circuit */}
      <LiveOrchestrationGraph />

      {/* Hero Architecture SVG Card */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="flex items-center gap-2 text-base sm:text-lg">
                <Network className="h-4 w-4 text-[#0072B2]" />
                System Architecture Diagram
              </CardTitle>
              <CardDescription>
                End-to-end closed-loop workflow from Next.js edge gateway to LangGraph agents, policy gates, and Neon PostgreSQL
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="amber">SIMULATION SANDBOX</Badge>
              <a
                href="/architecture.svg"
                download="creatorrevenue-ai-architecture.svg"
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" />
                Download SVG
              </a>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-50 p-2 sm:p-4">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/architecture.svg"
              alt="CreatorRevenue AI System Architecture Diagram"
              className="w-full h-auto block rounded-lg"
            />
          </div>
        </CardContent>
      </Card>

      {/* Plain-English Architecture Walkthrough */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {pillars.map((item, idx) => {
          const Icon = item.icon;
          const spotlights = [
            { color: "rgba(0, 114, 178, 0.28)", bar: "blue" as const },
            { color: "rgba(0, 158, 115, 0.30)", bar: "emerald" as const },
            { color: "rgba(230, 159, 0, 0.30)", bar: "amber" as const },
            { color: "rgba(99, 102, 241, 0.28)", bar: "indigo" as const },
          ][idx % 4];
          return (
            <SpotlightCard
              key={item.title}
              spotlightColor={spotlights.color}
              accentBar={spotlights.bar}
              tilt
            >
              <CardContent className="p-5 space-y-2.5">
                <span className={`inline-flex rounded-lg p-2 ${item.accent}`}>
                  <Icon className="h-4 w-4" />
                </span>
                <h3 className="text-sm font-bold text-slate-900">{item.title}</h3>
                <p className="text-xs text-slate-600 leading-relaxed">{item.desc}</p>
              </CardContent>
            </SpotlightCard>
          );
        })}
      </div>

      {/* Collapsible Technical Specs */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-sm">Security, Reliability &amp; Hosting Contracts</CardTitle>
              <CardDescription>
                Inspect exact environment failover, concurrency locks, and timeout guarantees
              </CardDescription>
            </div>
            <Button
              variant="secondary"
              size="sm"
              aria-expanded={showSpecs}
              onClick={() => setShowSpecs((v) => !v)}
            >
              {showSpecs ? (
                <>
                  <ChevronUp className="h-3.5 w-3.5" />
                  Hide Specs
                </>
              ) : (
                <>
                  <ChevronDown className="h-3.5 w-3.5" />
                  Inspect Specs
                </>
              )}
            </Button>
          </div>
        </CardHeader>
        {showSpecs && (
          <CardContent className="grid gap-3 sm:grid-cols-2 text-xs text-slate-700">
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-1">
              <strong className="text-slate-900 block">Timeout &amp; Cold-Start Resilience</strong>
              <p>
                POST /api/v1/cycles/run returns 202 Accepted immediately; frontend polls status to
                stay under proxy timeouts (Render backend + Vercel BFF). Startup recover_stuck_jobs()
                marks leftover queued/running jobs retryable.
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-1">
              <strong className="text-slate-900 block">LLM Quota &amp; Offline Determinism</strong>
              <p>
                BudgetedLLMAdapter enforces MAX_LLM_CALLS_PER_RUN=3 across gemini-3.8-flash →
                gemini-3.5-flash-lite → deterministic fallback with explicit HTTP timeouts.
              </p>
            </div>
          </CardContent>
        )}
      </Card>
    </div>
  );
}
