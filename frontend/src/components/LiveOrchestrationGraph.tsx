"use client";

import { useState } from "react";
import { Cpu, Database, ShieldCheck, Sparkles, TrendingUp, Zap } from "lucide-react";

const NODE_DETAILS: Record<string, { title: string; desc: string }> = {
  core: {
    title: "CreatorRevenue AI · LangGraph Orchestrator",
    desc: "Coordinates Audience, Pricing, Verifier, and Execution agents in a deterministic closed loop with 2-step safety revision.",
  },
  audience: {
    title: "Audience Agent (Bot Filter)",
    desc: "Excludes synthetic click spikes before computing organic conversion rates and selecting the highest-leverage SKU.",
  },
  pricing: {
    title: "Pricing Agent (5D LinUCB + Local Ridge)",
    desc: "Scores 5 bounded arms per SKU using isolated 15-row posteriors, decaying TS/UCB exploration, and locally-weighted Ridge elasticity.",
  },
  verifier: {
    title: "Verifier Agent (Safety Policy)",
    desc: "Enforces ±15% single-step bounds, ≤20% max discount, ≥20% margin, low-sample abstention, and prompt-injection blocking.",
  },
  execution: {
    title: "Execution & Rollback Engine",
    desc: "Applies human-approved changes with optimistic expected_version (409), idempotency keys, Welch A/B tests, and 1-click rollback.",
  },
};

/**
 * Stripe-inspired dark midnight-navy live animated orchestration circuit diagram.
 * Glowing light packets travel smoothly along dotted SVG bezier paths at 60fps.
 */
export function LiveOrchestrationGraph() {
  const [activeNode, setActiveNode] = useState<string>("core");
  const activeDetail = NODE_DETAILS[activeNode] || NODE_DETAILS.core;

  return (
    <div className="relative overflow-hidden rounded-2xl border border-slate-800 bg-[#0A1628] text-white shadow-xl">
      {/* Subtle midnight dot-grid background */}
      <div className="dot-grid-navy pointer-events-none absolute inset-0 opacity-60" aria-hidden="true" />
      <div
        className="pointer-events-none absolute -top-24 left-1/2 h-64 w-[32rem] -translate-x-1/2 rounded-full bg-indigo-500/20 blur-3xl"
        aria-hidden="true"
      />

      <div className="relative z-10 p-5 sm:p-7 space-y-5">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
          <div className="max-w-2xl space-y-1">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-indigo-400/30 bg-indigo-500/15 px-2.5 py-0.5 text-[11px] font-medium text-indigo-200">
              <Zap className="h-3 w-3 text-emerald-400" />
              Live Closed-Loop Agent Orchestration
            </span>
            <h2 className="text-base sm:text-xl font-bold tracking-tight text-white">
              Connect audience telemetry to safe pricing decisions.{" "}
              <span className="font-normal text-slate-400">
                Hover or click any module to inspect live data flow.
              </span>
            </h2>
          </div>
          <span className="text-[11px] font-mono text-emerald-300/90">
            Vercel BFF → Render FastAPI → Neon PostgreSQL
          </span>
        </div>

        {/* Interactive Animated Circuit SVG */}
        <div className="w-full overflow-hidden rounded-xl border border-white/10 bg-[#07101F]/80 p-3 sm:p-5">
          <svg
            viewBox="0 0 900 370"
            className="w-full h-auto block select-none"
            role="img"
            aria-label="Animated multi-agent orchestration network connecting LearnLab catalog, 4 AI agents, Gemini, and Neon PostgreSQL"
          >
            <defs>
              <linearGradient id="coreGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stopColor="#6366f1" />
                <stop offset="55%" stopColor="#0ea5e9" />
                <stop offset="100%" stopColor="#10b981" />
              </linearGradient>
              <filter id="glowPacket" x="-60%" y="-60%" width="220%" height="220%">
                <feGaussianBlur stdDeviation="3.5" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
            </defs>

            {/* Top Ecosystem Bus (LearnLab + Zyrelyx 90/10) */}
            <rect
              x="165"
              y="18"
              width="570"
              height="44"
              rx="10"
              fill="#111F3A"
              stroke="rgba(148,163,184,0.22)"
            />
            {[
              { x: 180, w: 96, text: "Python Kit" },
              { x: 288, w: 96, text: "ML Bundle" },
              { x: 396, w: 112, text: "Interview Guide" },
              { x: 520, w: 92, text: "Superlink" },
              { x: 624, w: 96, text: "90/10 Vault" },
            ].map((chip) => (
              <g key={chip.text}>
                <rect
                  x={chip.x}
                  y="27"
                  width={chip.w}
                  height="26"
                  rx="6"
                  fill="#1E2F54"
                  stroke="rgba(129,140,248,0.35)"
                />
                <text
                  x={chip.x + chip.w / 2}
                  y="44"
                  textAnchor="middle"
                  fill="#E2E8F0"
                  fontSize="11"
                  fontWeight="600"
                >
                  {chip.text}
                </text>
              </g>
            ))}

            {/* Animated Circuit Paths */}
            <path
              id="pathTopLeft"
              d="M 336 62 L 336 105 Q 336 122 356 122 L 415 122 L 415 148"
              fill="none"
              stroke="rgba(99,102,241,0.45)"
              strokeWidth="1.6"
              strokeDasharray="4 4"
              className="circuit-dash"
            />
            <path
              id="pathTopRight"
              d="M 566 62 L 566 105 Q 566 122 546 122 L 485 122 L 485 148"
              fill="none"
              stroke="rgba(45,212,191,0.45)"
              strokeWidth="1.6"
              strokeDasharray="4 4"
              className="circuit-dash"
            />
            <path
              id="pathLeftTop"
              d="M 245 148 L 350 148 Q 375 148 375 170 L 395 170"
              fill="none"
              stroke="rgba(56,189,248,0.5)"
              strokeWidth="1.6"
              strokeDasharray="4 4"
              className="circuit-dash"
            />
            <path
              id="pathLeftBot"
              d="M 245 224 L 350 224 Q 375 224 375 202 L 395 202"
              fill="none"
              stroke="rgba(16,185,129,0.5)"
              strokeWidth="1.6"
              strokeDasharray="4 4"
              className="circuit-dash"
            />
            <path
              id="pathRightTop"
              d="M 505 170 L 525 170 Q 545 170 545 148 L 655 148"
              fill="none"
              stroke="rgba(251,191,36,0.5)"
              strokeWidth="1.6"
              strokeDasharray="4 4"
              className="circuit-dash"
            />
            <path
              id="pathRightBot"
              d="M 505 202 L 525 202 Q 545 202 545 224 L 655 224"
              fill="none"
              stroke="rgba(16,185,129,0.55)"
              strokeWidth="1.6"
              strokeDasharray="4 4"
              className="circuit-dash"
            />
            <path
              id="pathDownCenter"
              d="M 450 232 L 450 302"
              fill="none"
              stroke="rgba(129,140,248,0.5)"
              strokeWidth="1.6"
              strokeDasharray="4 4"
              className="circuit-dash"
            />
            <path
              id="pathDownLeft"
              d="M 432 232 L 432 270 Q 432 284 412 284 L 305 284 L 305 302"
              fill="none"
              stroke="rgba(56,189,248,0.45)"
              strokeWidth="1.6"
              strokeDasharray="4 4"
              className="circuit-dash"
            />
            <path
              id="pathDownRight"
              d="M 468 232 L 468 270 Q 468 284 488 284 L 595 284 L 595 302"
              fill="none"
              stroke="rgba(45,212,191,0.45)"
              strokeWidth="1.6"
              strokeDasharray="4 4"
              className="circuit-dash"
            />

            {/* Traveling Glowing Data Packets (negative begin ensures live motion on frame 0) */}
            {[
              { href: "#pathTopLeft", color: "#818cf8", dur: "2.8s", begin: "-0.1s" },
              { href: "#pathTopRight", color: "#34d399", dur: "3.1s", begin: "-0.7s" },
              { href: "#pathLeftTop", color: "#38bdf8", dur: "2.4s", begin: "-0.3s" },
              { href: "#pathLeftBot", color: "#34d399", dur: "2.6s", begin: "-1.1s" },
              { href: "#pathRightTop", color: "#fbbf24", dur: "2.5s", begin: "-0.5s" },
              { href: "#pathRightBot", color: "#34d399", dur: "2.7s", begin: "-1.3s" },
              { href: "#pathDownLeft", color: "#38bdf8", dur: "2.9s", begin: "-0.2s" },
              { href: "#pathDownCenter", color: "#a78bfa", dur: "2.2s", begin: "-0.9s" },
              { href: "#pathDownRight", color: "#2dd4bf", dur: "3.0s", begin: "-1.5s" },
            ].map((pkt, i) => (
              <circle key={i} r="3.6" fill={pkt.color} filter="url(#glowPacket)">
                <animateMotion dur={pkt.dur} repeatCount="indefinite" begin={pkt.begin}>
                  <mpath href={pkt.href} />
                </animateMotion>
              </circle>
            ))}

            {/* Left Agent Nodes */}
            <g
              className="cursor-pointer"
              onMouseEnter={() => setActiveNode("audience")}
              onClick={() => setActiveNode("audience")}
            >
              <rect
                x="65"
                y="124"
                width="180"
                height="48"
                rx="10"
                fill={activeNode === "audience" ? "#1E3A5F" : "#13233F"}
                stroke={activeNode === "audience" ? "#38bdf8" : "rgba(56,189,248,0.45)"}
                strokeWidth={activeNode === "audience" ? "2" : "1.2"}
              />
              <text x="155" y="145" textAnchor="middle" fill="#F8FAFC" fontSize="12" fontWeight="700">
                Audience Agent
              </text>
              <text x="155" y="161" textAnchor="middle" fill="#94A3B8" fontSize="10">
                Bot Filter · Clean CVR
              </text>
            </g>

            <g
              className="cursor-pointer"
              onMouseEnter={() => setActiveNode("pricing")}
              onClick={() => setActiveNode("pricing")}
            >
              <rect
                x="65"
                y="200"
                width="180"
                height="48"
                rx="10"
                fill={activeNode === "pricing" ? "#10393A" : "#13233F"}
                stroke={activeNode === "pricing" ? "#34d399" : "rgba(52,211,153,0.45)"}
                strokeWidth={activeNode === "pricing" ? "2" : "1.2"}
              />
              <text x="155" y="221" textAnchor="middle" fill="#F8FAFC" fontSize="12" fontWeight="700">
                Pricing Agent
              </text>
              <text x="155" y="237" textAnchor="middle" fill="#94A3B8" fontSize="10">
                5D LinUCB · Local Ridge
              </text>
            </g>

            {/* Center Glowing Hub */}
            <g
              className="cursor-pointer"
              onMouseEnter={() => setActiveNode("core")}
              onClick={() => setActiveNode("core")}
            >
              <rect
                x="395"
                y="144"
                width="110"
                height="88"
                rx="16"
                fill="url(#coreGrad)"
                stroke={activeNode === "core" ? "#ffffff" : "rgba(255,255,255,0.45)"}
                strokeWidth="1.8"
              />
              <text x="450" y="182" textAnchor="middle" fill="#FFFFFF" fontSize="13" fontWeight="800">
                LangGraph
              </text>
              <text x="450" y="199" textAnchor="middle" fill="#E0F2FE" fontSize="10" fontWeight="600">
                Revenue OS
              </text>
              <text x="450" y="216" textAnchor="middle" fill="#D1FAE5" fontSize="9">
                Closed-Loop
              </text>
            </g>

            {/* Right Agent Nodes */}
            <g
              className="cursor-pointer"
              onMouseEnter={() => setActiveNode("verifier")}
              onClick={() => setActiveNode("verifier")}
            >
              <rect
                x="655"
                y="124"
                width="180"
                height="48"
                rx="10"
                fill={activeNode === "verifier" ? "#3B2D14" : "#13233F"}
                stroke={activeNode === "verifier" ? "#fbbf24" : "rgba(251,191,36,0.45)"}
                strokeWidth={activeNode === "verifier" ? "2" : "1.2"}
              />
              <text x="745" y="145" textAnchor="middle" fill="#F8FAFC" fontSize="12" fontWeight="700">
                Verifier Agent
              </text>
              <text x="745" y="161" textAnchor="middle" fill="#94A3B8" fontSize="10">
                ±15% · ≥20% Margin Gate
              </text>
            </g>

            <g
              className="cursor-pointer"
              onMouseEnter={() => setActiveNode("execution")}
              onClick={() => setActiveNode("execution")}
            >
              <rect
                x="655"
                y="200"
                width="180"
                height="48"
                rx="10"
                fill={activeNode === "execution" ? "#113831" : "#13233F"}
                stroke={activeNode === "execution" ? "#10b981" : "rgba(16,185,129,0.45)"}
                strokeWidth={activeNode === "execution" ? "2" : "1.2"}
              />
              <text x="745" y="221" textAnchor="middle" fill="#F8FAFC" fontSize="12" fontWeight="700">
                Execution &amp; Rollback
              </text>
              <text x="745" y="237" textAnchor="middle" fill="#94A3B8" fontSize="10">
                409 Lock · v1→v2→v3
              </text>
            </g>

            {/* Bottom Infrastructure Nodes */}
            {[
              { x: 230, label: "Gemini 3.8 / 3.5", sub: "Failover · 3-Call Cap" },
              { x: 375, label: "Neon PostgreSQL", sub: "Per-SKU Bandit · SQL Locks" },
              { x: 520, label: "Welch A/B Test", sub: "Net Contribution (90/10)" },
            ].map((infra) => (
              <g key={infra.label}>
                <rect
                  x={infra.x}
                  y="302"
                  width="150"
                  height="46"
                  rx="9"
                  fill="#152442"
                  stroke="rgba(148,163,184,0.28)"
                />
                <text
                  x={infra.x + 75}
                  y="322"
                  textAnchor="middle"
                  fill="#F1F5F9"
                  fontSize="11"
                  fontWeight="700"
                >
                  {infra.label}
                </text>
                <text
                  x={infra.x + 75}
                  y="338"
                  textAnchor="middle"
                  fill="#94A3B8"
                  fontSize="9.5"
                >
                  {infra.sub}
                </text>
              </g>
            ))}
          </svg>
        </div>

        {/* Active Node Explanation Bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/10 bg-white/5 px-4 py-3 text-xs backdrop-blur-sm">
          <div className="flex items-start gap-2.5">
            <span className="mt-0.5 rounded-lg bg-emerald-500/20 p-1.5 text-emerald-300">
              {activeNode === "verifier" ? (
                <ShieldCheck className="h-3.5 w-3.5" />
              ) : activeNode === "pricing" ? (
                <TrendingUp className="h-3.5 w-3.5" />
              ) : activeNode === "execution" ? (
                <Database className="h-3.5 w-3.5" />
              ) : activeNode === "core" ? (
                <Sparkles className="h-3.5 w-3.5" />
              ) : (
                <Cpu className="h-3.5 w-3.5" />
              )}
            </span>
            <div>
              <p className="font-semibold text-white">{activeDetail.title}</p>
              <p className="text-slate-300">{activeDetail.desc}</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
