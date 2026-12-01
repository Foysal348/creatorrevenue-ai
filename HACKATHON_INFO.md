# Zyrelyx Global AI Hackathon — Key Information

**URL:** https://zyrelyx-global-ai-hackathon.devpost.com/
**Tagline:** Architect, deploy, and scale next generation AI agents and autonomous SaaS.
**Categories:** Machine Learning/AI · Open Ended · Web
**Format:** Online, public · ~196 participants (as of Dec 1, 2026)
**Organizer contact:** zyrelyx@gmail.com

---

## Timeline

| Phase | Date |
|---|---|
| Build & submit (Round 1 — Open Global Sprint) | Dec 1 – Dec 7, 2026 |
| **Submission deadline** | **Dec 7, 2026 @ 11:00 AM GMT+6 (Bangladesh time) — morning, not night!** |
| Judging (asynchronous) | Dec 8 – Dec 12, 2026 |
| Winners announced | Dec 13, 2026 |

## Prize

- **$15,000 cash — 1 winner (winner takes all)**

## Eligibility

- **Students only**
- Above the legal age of majority in your country of residence (18+ in Bangladesh)
- Companies / professional organizations excluded
- All countries/territories except standard exceptions (Bangladesh is eligible)

## Official Rules (key points)

- **Original sprint work:** All core code, prompts/agent logic, and creative work must be built **during Dec 1 – Dec 7, 2026**. Allowed: open-source libraries, frameworks, public APIs, pre-trained foundation models, starter templates — **but every third-party component must be credited/disclosed in the repo and submission** (add a "Credits / Third-party" section to README).
- **Teams:** Solo or teams of **up to 4**. One team and one project per person. All team members must be registered on the Devpost submission.
- **IP:** You keep full ownership. Zyrelyx gets a non-exclusive, royalty-free license to display your project name, team details, summary, and video in Devpost/event recaps.
- **Disqualification:** plagiarism, submitting pre-existing commercial products as new, **fabricating demo results or metrics**, tampering with submissions, harassment. Follow Devpost Community Guidelines.
- **Completeness:** Incomplete submissions or missing links/media after the deadline may be disqualified. All judging decisions are final.

## Theme

Design, build, and **deploy** AI agents, multi-agent orchestration systems, and practical AI-powered applications / autonomous SaaS. Must be **working, inspectable software**, not slide decks, mockups, or toy prompts.

## Judging Rubric

| Criterion | Weight | What judges look for |
|---|---|---|
| **Technical Architecture & Engineering Depth** | **35%** | System design, clean modular code, orchestration of AI models/APIs/data layers, error handling, production readiness |
| Innovation & Originality | 25% | Fresh idea/approach, not a generic wrapper, creative problem-solving |
| Real-World Utility & Scalability | 25% | Solves a real user/workflow problem, performs under realistic inputs, scalable |
| Execution & Demo Clarity | 15% | Working end-to-end prototype, accurate docs, clear well-paced video |

### What makes a strong build
- **End-to-end execution:** live deployment + clean source code beats claims/mockups
- **Thoughtful model & tool integration:** good agent/prompt design, structured outputs, retrieval/tool calling where warranted, handling of failures, rate limits, edge cases
- **Practical value:** solves a concrete workflow bottleneck reliably
- **Clear technical communication:** concise architecture explanation + focused demo showing the system running

## Submission Requirements

1. **Live deployed app** (judges must be able to access it)
2. **Public GitHub/GitLab repo** with a working `README.md`
3. **Demo video** on YouTube/Vimeo — **Public or Unlisted** (not Private), **2–4 minutes**
4. Concise **architecture explanation** (diagram recommended)
5. Complete project published on Devpost before the deadline

## Suggested Stack (from Resources — optional)

- **App & agents:** Next.js, React, TypeScript, Tailwind CSS, Python, FastAPI, LangGraph, Node.js, REST/GraphQL/MCP
- **Data:** PostgreSQL (pgvector), SQLite, Redis, Supabase, object storage
- **Hosting:** Vercel, Railway, Render, Fly.io, AWS, GCP, Hugging Face Spaces

## Pre-Submission Checklist

- [ ] Live link tested in an **incognito/private window** (no login wall, no CORS errors; add demo mode/test account if needed)
- [ ] Environment variables / API keys set correctly on the host
- [ ] Repo is **public** with a working README (setup steps, architecture diagram)
- [ ] Video is Public/Unlisted and **2–4 minutes**, shows the system actually running
- [ ] README credits all third-party libraries, APIs, models, templates
- [ ] All team members added to the Devpost submission
- [ ] Git history shows work done Dec 1–7 (commit regularly)
- [ ] Devpost submission published before **Dec 7, 11:00 AM GMT+6**

## Strategy Notes

- Architecture is worth the most (35%): show multi-agent orchestration, tool calling, structured outputs, retries, rate-limit and error handling.
- Pick one concrete, real workflow problem; keep scope small but fully working.
- Avoid "ChatGPT wrapper" feel — originality is 25%.

## Our Plan — CreatorRevenue AI (Finalized)

- **Core Concept:** Autonomous, closed-loop multi-agent revenue optimization system built specifically for Zyrelyx's creator monetization ecosystem (Superlink, Storefront, Intelligence, and 90/10 protected payouts).
- **Closed-Loop Workflow:** Observe storefront telemetry & filter bot/inflated clicks → Diagnose segment bottlenecks (`Audience Agent`) → Compute elasticity & Contextual Bandit recommendations (`Pricing Agent`) → Enforce Zyrelyx margin & integrity guardrails (`Verifier Agent` with conditional revision loop) → Human-in-the-loop approval → Reproducible A/B experiment (`Execution Agent`) → Bandit posterior update.
- **Transparency & Integrity:** All simulated storefront data, A/B outcomes, and benchmark runs are clearly labeled **"Simulated"** and strictly separated from real-world claims.
- **Finalized Technology Stack:**
  - **Frontend:** Next.js + TypeScript + Tailwind CSS + shadcn/ui + Recharts
  - **Frontend Hosting:** **Vercel** (same-origin `/api/*` server-side reverse proxy gateway; zero client-exposed secrets)
  - **Backend:** Python + FastAPI + LangGraph + Pydantic + Scikit-learn + Contextual Bandit (LinUCB + Thompson Sampling)
  - **Backend Hosting:** **Hugging Face Docker Spaces** (subject to account eligibility) with **Vercel Functions** as a ready backup deployment (`backend/vercel.json`)
  - **Database:** **Neon PostgreSQL** (auto wake-up, optional `pgvector`, local SQLite fallback for zero-config dev/tests)
  - **LLM Layer:** Provider-independent adapter (`LLMAdapter`) with **Gemini Flash** primary, **Gemini Flash-Lite** fallback, and deterministic offline fallback for resilient Demo Mode
  - **Testing & CI/CD:** Pytest + Playwright + GitHub Actions
- **Deployment Reliability:**
  - Persistent asynchronous jobs + status polling (avoids Vercel's 120s external proxy timeout)
  - Automatic cold-start retries & loading states for Hugging Face Spaces and Neon wake-up
  - Per-client sliding-window rate limiting, TTL caching, error recovery, and isolated per-session public Demo Mode
  - Solo and team-ready modular codebase (details in [ARCHITECTURE.md](ARCHITECTURE.md) and [ROADMAP.md](ROADMAP.md))

## About the Host — Zyrelyx (zyrelyx.com)

- **Creator-economy monetization platform**: "Creator commerce, refined." / "Earn Revenue From Your Content."
- Products: **Superlink** (one public creator profile), **Storefront** (sell digital products), **Intelligence** (audience attention, conversion signals, revenue analytics), **Protected payouts** (7-day hold, verified bank account).
- Economics: 10% platform fee, 90% to creator. Payments via Razorpay, GST pricing → India-based.
- B2B model; bridges creators with **premium brands** ("Zyrelyx Connect").
- Terms prohibit fraud and **inflated analytics** → trust/fraud and analytics integrity matter to them.
- Site has no AI features yet → an AI-agent project for creator commerce directly fits their roadmap.
