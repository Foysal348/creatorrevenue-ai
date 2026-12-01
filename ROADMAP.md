# CreatorRevenue AI — Development Roadmap (Dec 1 – Dec 7, 2026)

**Submission Deadline:** December 7, 2026 @ 11:00 AM GMT+6 (Bangladesh Time)  
**Team Compatibility:** Modular track layout — works seamlessly for a solo builder or a 2–4 person team without altering the system architecture.

---

## Parallel Work Tracks (Solo or Team)

| Track | Ownership Scope | Key Directories |
|---|---|---|
| **Track A — Backend & Agents** | FastAPI, Neon/SQLite DB, LangGraph nodes, LLM Adapter, Job queue | `backend/app/agents/`, `backend/app/llm/`, `backend/app/services/`, `backend/app/api/` |
| **Track B — ML & Simulation** | Zyrelyx storefront simulator, bot filter, Scikit-learn elasticity, LinUCB / Thompson Sampling, Benchmarks | `backend/app/simulation/`, `backend/app/ml/` |
| **Track C — Frontend & UX** | Next.js dashboard, same-origin `/api/*` proxy, Recharts visualizations, Demo Mode UI | `frontend/src/` |
| **Track D — Infra, QA & Submission** | Vercel, HF Docker Spaces / Vercel Functions, Neon setup, Pytest, Playwright, GitHub Actions, Devpost & Demo Video | `.github/workflows/`, `backend/tests/`, `frontend/e2e/` |

---

## Day-by-Day Sprint Plan

### Day 1 (Dec 1) — Scaffolding & End-to-End Vertical Slice ✅
- [x] Initialize Git repository, `.gitignore`, `ARCHITECTURE.md`, `ROADMAP.md`, `README.md`, and update `HACKATHON_INFO.md`.
- [x] Scaffold FastAPI backend with Neon PostgreSQL + SQLite fallback, rate limiting, TTL caching, and `LLMAdapter` (Gemini Flash -> Flash-Lite -> Deterministic fallback).
- [x] Implement seeded Zyrelyx Storefront Simulator, Scikit-learn + Contextual Bandit engine, and reproducible benchmark runner.
- [x] Implement LangGraph orchestrator (`audience_node` -> `pricing_node` -> `verifier_node` conditional retry -> `awaiting_approval`) and A/B execution loop.
- [x] Scaffold Next.js App Router dashboard with same-origin `/api/*` gateway, live job polling, human approval workflow, and Recharts benchmark chart.
- [x] Set up GitHub Actions CI (`pytest` + Next.js typecheck/build) and verify local end-to-end vertical slice.

### Day 2 (Dec 2) — Live Cloud Provisioning & Gemini Integration
- [ ] Provision **Neon PostgreSQL** database and verify `DATABASE_URL` connection + auto wake-up behavior.
- [ ] Configure server-side `GEMINI_API_KEY` and test real `gemini-2.5-flash` + `gemini-2.5-flash-lite` structured outputs end-to-end.
- [ ] Verify Hugging Face account eligibility for Docker Spaces; deploy primary backend to HF Docker Spaces (and verify `backend/vercel.json` backup deployment).
- [ ] Deploy Next.js frontend to **Vercel** pointing `BACKEND_URL` at the live backend and verify same-origin `/api/*` gateway in incognito mode.

### Day 3 (Dec 3) — ML Depth & Zyrelyx Domain Enrichment
- [ ] Expand `ContextualBanditEngine` diagnostics (segment-level reward attribution, exploration vs. exploitation telemetry, regret tracking).
- [ ] Add multi-round autonomous simulation mode (run 5–10 closed-loop cycles back-to-back to demonstrate cumulative learning curve).
- [ ] Enrich Superlink & Storefront scenario presets (e.g., Digital Course Creator, UI Kit / Template Seller, Newsletter + Community Creator).
- [ ] Optionally enable `pgvector` similarity memory on Neon to retrieve past winning pricing experiments for similar product profiles.

### Day 4 (Dec 4) — Dashboard Polish & Playwright E2E Suite
- [ ] Refine shadcn/ui styling, responsive mobile/tablet layout, and clear cold-start waking-up indicators.
- [ ] Add interactive LangGraph state & guardrail inspection drawer so judges can audit exact agent inputs/outputs and verifier checks.
- [ ] Expand Playwright E2E test suite covering full cycle run, approval, A/B readout, benchmark re-run, and demo reset.

### Day 5 (Dec 5) — Reproducible Benchmarks & Reliability Hardening
- [ ] Run multi-seed benchmark sweeps (e.g., seeds 42, 101, 2026) and document reproducible statistical lift vs. static & rule-based baselines.
- [ ] Stress-test rate limiting, invalid inputs, DB connection drops, and LLM fallback behavior.
- [ ] Ensure `README.md` includes a crisp architecture diagram, reproducible benchmark commands, and complete third-party credits.

### Day 6 (Dec 6) — Demo Video & Incognito Judge Walkthrough
- [ ] Record a 2–4 minute high-clarity demo video (YouTube/Vimeo Unlisted/Public) showing:
  1. Live Zyrelyx-aligned storefront telemetry & bot anomaly filtering
  2. Multi-agent LangGraph cycle + Verifier guardrail check
  3. Creator approval -> A/B test -> 90/10 protected payout update & bandit posterior update
  4. Reproducible benchmark comparison chart
- [ ] Perform full incognito smoke test against live Vercel URL + Neon DB (ensure Neon and HF Space are awake).

### Day 7 (Dec 7 — Before 11:00 AM GMT+6) — Final Submission
- [ ] Confirm GitHub repository is public with clean commit history (Dec 1–7) and complete credits.
- [ ] Publish complete Devpost submission (live URL, public repo, demo video, architecture write-up, all team members) **at least 2 hours before 11:00 AM GMT+6**.
