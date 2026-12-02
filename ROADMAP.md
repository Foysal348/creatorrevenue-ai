# CreatorRevenue AI — Development Roadmap (Dec 1 – Dec 7, 2026)

**Submission Deadline:** December 7, 2026 @ 11:00 AM GMT+6 (Bangladesh Time)  
**Team Compatibility:** Modular track layout supporting solo or 2–4 member collaboration.

---

## Completed Sprint Milestones (Dec 1 – Dec 2)

### Phase 1 — Core Vertical Slice, LearnLab Catalog & Integer Cents ✅
- [x] FastAPI + Neon PostgreSQL / SQLite dual-engine setup with cold wake-up retry (`pool_pre_ping`) and `pgvector` toggle.
- [x] LearnLab 3-product catalog (*Python Starter Kit*, *ML Notebook Bundle*, *Interview Guide*) with integer-cent accounting and Zyrelyx 90/10 economics.
- [x] LangGraph `StateGraph` (`audience_node` -> `pricing_node` -> `verifier_node` conditional revision loop -> `awaiting_approval`).
- [x] Provider-independent `LLMAdapter` (Gemini `3.8-flash` -> `3.5-flash-lite` -> `3.6-flash` with HTTP timeout & 404 recovery -> deterministic fallback) + `BudgetedLLMAdapter` (`MAX_LLM_CALLS_PER_RUN=3`).

### Phase 2 — Versioning, Rollback & Zero-Oracle-Leakage Benchmarks ✅
- [x] Deterministic Safety Policy engine (`±15%` max step, `≤20%` baseline discount, `≥20%` contribution margin, prompt-injection & deception blocklist).
- [x] `StorefrontVersion`, `StorefrontAction` (idempotency keys), `AuditEvent`, `409 Conflict` stale-version protection, and one-click rollback restoring prior snapshots as new versions.
- [x] Reproducible benchmark suite (`E01`–`E06`) across `dev` (`1–5`) and frozen `held_out` (`101–120`) seeds with strict `GuardedScenarioView`/`GuardedProductView` anti-leakage trap tests and secondary risk/volatility metrics ([docs/BENCHMARK.md](docs/BENCHMARK.md)).

### Phase 3 — Frontend App, Security & Pre-Deployment Hardening ✅
- [x] Next.js 15 + Tailwind CSS + Recharts app (`/`, `/runs`, `/storefront`, `/benchmark`) routed strictly through same-origin `/api/[...path]` with proxy `Content-Encoding` safety.
- [x] Interactive trace inspector (evidence + ranked bandit candidate comparison), Approval Dialog (before/after price, margin, policy checks), Storefront version diff + Sandbox Buyer Preview, and Guided Failure-Case Demo (`422` & `409`).
- [x] Mandatory `X-Demo-Session` cross-session isolation (`401`/`404`), `X-Gateway-Secret` auth (`401`), startup `recover_stuck_jobs()`, live observed-history Ridge elasticity refitting, and Docker/Vercel bundled benchmark artifact fallback.

---

## Upcoming Milestones (Dec 2 – Dec 7)

### Step 2 — Live Cloud Deployment & Verification ✅
- [x] Push clean `main` branch to public GitHub repository (`Foysal348/creatorrevenue-ai`) and verify green test & build checks.
- [x] Provision Neon PostgreSQL (`DATABASE_URL`), configure live `GEMINI_API_KEY` and shared `GATEWAY_SECRET`.
- [x] Deploy backend to **Render Docker Web Service** (`https://creatorrevenue-ai.onrender.com`, compatible with HF Docker Spaces / Vercel Python Functions) and frontend to **Vercel** (`https://creatorrevenue-ai.vercel.app`).
- [x] Complete automated Playwright incognito walkthrough, JS bundle secret audit (`0` leaks), and direct backend `401` lock verification against live URLs.

### Step 3 — Optional High-Value Utilities (Only After Live Deploy Passes)
- [ ] Add `BUNDLE_OFFER` action support (validated combined cost + 20% margin policy) behind clean modular checks.
- [ ] Add sanitized creator CSV telemetry upload / scenario selector so judges can test custom inputs.

### Step 4 — Demo Video & Devpost Submission (Before Dec 7, 11:00 AM GMT+6)
- [ ] Record 2.5–3.5 minute Public/Unlisted YouTube demo covering live telemetry, multi-agent trace & candidate table, approval & rollback, failure-case refusal, and honest `SIMULATION` benchmarks.
- [ ] Finalize Devpost submission draft with verified live links, architecture diagram, and third-party credits well ahead of the Dec 7 morning deadline.
