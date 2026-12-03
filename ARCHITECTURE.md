# CreatorRevenue AI — System Architecture

**CreatorRevenue AI** is an autonomous, closed-loop multi-agent revenue optimization system designed for **Zyrelyx's creator monetization model** (Superlink, Storefront, Intelligence, and 90/10 protected payouts). All storefront telemetry, simulated A/B experiments, and benchmarks run inside an isolated synthetic LearnLab sandbox clearly labeled `SIMULATION`.

---

## 1. High-Level System Architecture

```mermaid
flowchart TB
    User["Creator / Hackathon Judge (Browser)"] -->|HTTPS Same-Origin| VercelUI["Vercel: Next.js 15 + TypeScript\nTailwind CSS + shadcn/ui + Recharts\nIsolated Public Demo Mode"]
    VercelUI -->|"/api/v1/* + X-Demo-Session"| Proxy["Vercel Next.js API Gateway\n/api/[...path]/route.ts\nServer X-Gateway-Secret · Anti-Compression · GET Retries"]

    Proxy -->|"Primary: HTTPS Proxy\n(Async Job + Polling)"| Render["Render Docker Web Service\nPython 3.14 + FastAPI (Port $PORT)"]
    Proxy -.->|"Alt Targets"| Alt["HF Docker Spaces (7860) /\nVercel Python Functions (inline)"]

    subgraph Backend["FastAPI Backend & Reliability Layer"]
        MW["Per-IP SQL-Synced Rate Limiter\nL1+SQL TTL Cache · Pydantic · X-Demo-Session Guard"]
        Jobs["Persistent Job Service & Versioning\nrecover_stuck_jobs · Row Locks · expected_version (409) · Rollback"]
        LG["LangGraph StateGraph Orchestrator\nAudience -> Pricing -> Verifier Loop (Max 2 Revisions)"]
        ML["Locally-Weighted Ridge (alpha=0.08)\n+ Per-SKU 5D LinUCB / Beta TS Bandit (15 Rows/Session)"]
        Sim["LearnLab Storefront Simulator\n(Integer Cents, 90/10 Payouts, Bot Filter)"]
        LLM["BudgetedLLMAdapter (Max 3 Uncached Calls/Run)\nGemini 3.8 Flash -> 3.5 Flash-Lite -> 3.6 Flash\n-> Deterministic Offline Fallback"]
    end

    Render --> Backend
    Alt -.-> Backend

    LG --> ML
    LG --> Sim
    LG --> LLM
    Jobs --> LG

    Backend -->|"SQLAlchemy 2.0 + Pre-Ping + Backoff"| Neon["Neon PostgreSQL\n(+ Optional pgvector) / Local SQLite"]
    LLM -->|"Server-Side GEMINI_API_KEY"| Gemini["Google Gemini API"]
```

---

## 2. Closed-Loop LangGraph Orchestration

```mermaid
stateDiagram-v2
    [*] --> audience_node: OptimizationJob Queued (202) -> Running
    audience_node --> pricing_node: AudienceDiagnosis (Bot clicks filtered, bottleneck SKU selected)
    pricing_node --> verifier_node: PricingProposal (Bandit + Observed Ridge + Candidate Comparison)
    verifier_node --> pricing_node: Guardrail Failed (revision_count < 2)
    verifier_node --> awaiting_approval: Passed Safety Policy (Reversible Snapshot Ready)
    verifier_node --> rejected_by_guardrail: Max Revisions Exhausted
    awaiting_approval --> execution_node: Explicit Approval (expected_version + idempotency_key)
    awaiting_approval --> rejected_by_user: Creator Rejects
    execution_node --> [*]: Versioned Snapshot (v+1), Simulated A/B & Bandit Update
```

### Implemented Node & Service Contracts

1. **Audience Agent (`audience_node`):**
   - Reads the 3 LearnLab digital SKUs (*Python Starter Kit*, *ML Notebook Bundle*, *Interview Guide*), excludes synthetic bot clicks before scoring organic conversion rates, selects the highest-leverage bottleneck SKU, and produces a structured `AudienceDiagnosis`.
2. **Pricing Agent (`pricing_node`):**
   - Scores 5 discrete candidate arms (`0.85×`, `0.925×`, `1.0×`, `1.075×`, `1.15×` of `current_price_cents` across `PRICE_CHANGE` and `NO_CHANGE`) via `score_and_select_arm()` using **per-SKU isolated `BanditArmState` rows** (`{sku}::{arm_id}`, 15 rows per session).
   - Uses `estimate_price_elasticity()` powered by a locally-weighted Scikit-learn Ridge log-log model fitted on **observed session `ExperimentRun` history** once ≥2 distinct price points exist (otherwise cleanly falls back to `elasticity_prior`).
   - Records all ranked candidates (including `no_change`) in `AgentTrace.payload["candidates"]` so judges can inspect exact counterfactual alternatives alongside UCB and Thompson Sampling scores.
3. **Verifier Agent (`verifier_node`) & Deterministic Safety Policy (`app/policy/rules.py`):**
   - Validates every proposal with integer-cent arithmetic (`Decimal` half-up rounding, basis points):
     - Positive price within configured product bounds (`min_price_cents` .. `max_price_cents`)
     - Single-step change strictly within **`±15%`** of `current_price_cents`
     - Discount from `baseline_price_cents` **`≤ 20%`**
     - Net contribution margin **`≥ 20%`** after variable `cost_cents` and Zyrelyx's **10% platform fee**
     - Confidence **`≥ 0.55`** and prompt-injection / deceptive phrase blocklist (`DECEPTIVE_PHRASES`)
   - Enforced twice: inside the Verifier loop and again inside the approval database transaction (`decide_on_proposal()`).
4. **Execution, Versioning & Rollback (`app/services/job_service.py`):**
   - Rejects stale approvals with `409 Conflict` when `expected_version != DemoSession.current_version`, logging `ACTION_STALE_CONFLICT`.
   - Guarantees idempotent replay via `StorefrontAction` unique `(session_id, idempotency_key)` constraint.
   - Creates immutable `StorefrontVersion` snapshots on every applied change and supports **one-click rollback** (`POST /api/v1/actions/{id}/rollback`) restoring the prior snapshot as a new incremented version + `AuditEvent`.

---

## 3. Alignment with Zyrelyx's Creator Ecosystem

| Zyrelyx Concept | Implemented CreatorRevenue AI Behavior |
|---|---|
| **Superlink & Storefront** | Ranks and prices digital SKUs in integer cents with a live read-only Sandbox Buyer Preview on `/storefront` |
| **Intelligence & Analytics Integrity** | Filters synthetic click anomalies prior to optimization and blocks deceptive marketing or prompt-injection payloads |
| **Protected Payouts (90/10 Split, 7-Day Hold)** | Computes all dashboard KPIs and A/B outcomes in `creator_net_payout_cents` (90%), `zyrelyx_platform_fee_cents` (10%), and `protected_hold_cents` |

---

## 4. Security, Reliability & Deployment Design

1. **Same-Origin Proxy & Compression Safety (`frontend/src/app/api/[...path]/route.ts`):**
   - Forwards only allowlisted `v1/*` and `health` routes and allowlisted request headers (`content-type`, `accept`, `x-demo-session`, `idempotency-key`), injecting server-side `X-Gateway-Secret`, trusted `X-Real-Client-IP`, same-origin `Origin` checks on mutations, `accept-encoding: identity`, and `50s` cold-start timeout handling (`maxDuration = 60`).
2. **Cross-Session Isolation & Per-IP Rate Limiting:**
   - Mandatory `X-Demo-Session` header required on `/api/v1/jobs/{id}`, `/api/v1/proposals/{id}/decide`, and `/api/v1/actions/{id}/rollback` (`401` if absent, `404` if owned by another session).
   - `SlidingWindowRateLimiter` and `TTLCache` coordinate across multiple workers via SQL (`RateLimitBucket` & `SharedCacheEntry` tables on Neon PostgreSQL) with bounded L1 memory fallback (`max_keys = 10,000`), and `post_run_cycle` acquires a session row lock (`SELECT ... FOR UPDATE`) before active-job cap checks.
3. **LLM Budget Cap & Timeout:**
   - `BudgetedLLMAdapter` enforces `MAX_LLM_CALLS_PER_RUN=3`, `GeminiLLMAdapter` enforces `types.HttpOptions(timeout=timeout_seconds * 1000)`, and failures degrade cleanly to deterministic template synthesis.
4. **Startup Recovery & Bundled Benchmark Artifact:**
   - `recover_stuck_jobs()` executes on FastAPI startup to move leftover `queued`/`running` jobs into retryable `failed` state.
   - Verified benchmark results live in both `benchmarks/results/core_benchmark_latest.json` and `backend/app/data/core_benchmark_latest.json` (with `/tmp` fallback) so `/api/v1/benchmarks` works seamlessly inside Docker and serverless containers.

---

## 5. Planned Future Work (Not Yet Implemented)

- Multi-product `BUNDLE_OFFER` and `LANDING_VARIANT` / `superlink_reorder` action execution with combined margin constraints
- Creator CSV sales history import (validated & sanitized)
- Multi-creator storefront presets and real Zyrelyx OAuth storefront adapter
- Dedicated external Redis cluster for ultra-high-QPS multi-region caching (SQL `RateLimitBucket` & `SharedCacheEntry` already provide multi-worker coordination today)
