# CreatorRevenue AI — System Architecture

**CreatorRevenue AI** is an autonomous, closed-loop multi-agent revenue optimization system designed for **Zyrelyx's creator monetization ecosystem**. Unlike a passive chatbot, it continuously observes storefront and Superlink signals, filters out synthetic/inflated traffic, optimizes pricing and storefront placement via a Contextual Bandit + Scikit-learn elasticity model, verifies safety and Zyrelyx policy compliance, awaits creator approval, runs controlled A/B experiments, and updates its bandit posteriors from realized outcomes.

---

## 1. High-Level System Architecture

```mermaid
flowchart TB
    User["Creator / Hackathon Judge (Browser)"] -->|HTTPS Same-Origin| VercelUI["Vercel: Next.js + TypeScript\nTailwind CSS + shadcn/ui + Recharts\nIsolated Public Demo Mode"]
    VercelUI -->|"/api/* Same-Origin Requests"| Proxy["Vercel Next.js API Gateway\n/api/[...path]/route.ts\nServer-side X-Gateway-Secret + Cold-Start Retries"]

    Proxy -->|"Primary: HTTPS Proxy\n(Async Job + Polling < 120s)"| HF["Hugging Face Docker Spaces\nPython 3.12 + FastAPI (Port 7860)"]
    Proxy -.->|"Backup Deployment"| VF["Vercel Python Functions\nbackend/api/index.py\n(Inline Job Execution Mode)"]

    subgraph Backend["FastAPI Backend & Reliability Layer"]
        MW["Rate Limiter (Sliding Window)\nTTL Cache · Pydantic Validation"]
        Jobs["Persistent Job Service\nQueued -> Running -> Awaiting Approval -> Completed"]
        LG["LangGraph Orchestrator\nState Management · Guardrail Loop · Recovery"]
        ML["Scikit-learn Elasticity\n+ LinUCB / Thompson Sampling Bandit"]
        Sim["Zyrelyx Storefront Simulator\n(90/10 Payouts, 7-Day Hold, Bot Filter)"]
        LLM["Provider-Independent LLMAdapter\nPrimary: Gemini Flash -> Fallback: Gemini Flash-Lite\n-> Deterministic Offline Fallback"]
    end

    HF --> Backend
    VF -.-> Backend

    LG --> ML
    LG --> Sim
    LG --> LLM
    Jobs --> LG

    Backend -->|"SQLAlchemy 2.0 + Retry/Pool Pre-Ping"| Neon["Neon PostgreSQL\n(+ Optional pgvector)"]
    LLM -->|"Server-Side GEMINI_API_KEY"| Gemini["Google Gemini API"]
```

---

## 2. Closed-Loop LangGraph Orchestration

```mermaid
stateDiagram-v2
    [*] --> audience_node: OptimizationJob Started
    audience_node --> pricing_node: AudienceDiagnosis (Bot traffic filtered, bottleneck identified)
    pricing_node --> verifier_node: PricingProposal (Bandit + Elasticity + LLM rationale)
    verifier_node --> pricing_node: Guardrail Failed (revision_count < 2)
    verifier_node --> awaiting_approval: Guardrail Passed (Safety + Zyrelyx Margin Verified)
    verifier_node --> rejected_by_guardrail: Max Revisions Exhausted
    awaiting_approval --> execution_node: Creator Approves Proposal
    awaiting_approval --> rejected_by_user: Creator Rejects Proposal
    execution_node --> [*]: A/B Split Test Completed & Bandit Posteriors Updated
```

### Agent Responsibilities

1. **Audience Agent (`audience_node`):**
   - Inspects Zyrelyx Superlink clickstreams and Storefront product conversion funnels.
   - Detects and filters synthetic/bot click anomalies before computing conversion rates — directly aligned with Zyrelyx's strict anti-inflated-analytics policies.
   - Outputs a structured `AudienceDiagnosis` identifying the highest-leverage bottleneck product and target audience segment.
2. **Pricing & Merchandising Agent (`pricing_node`):**
   - Queries `ContextualBanditEngine` (combining Scikit-learn log-linear price elasticity estimation with LinUCB contextual scoring and Beta-Bernoulli Thompson Sampling).
   - Evaluates candidate actions (`price_optimization`, `bundle_offer`, `superlink_reorder`, `checkout_offer`) and selects the optimal action via contextual UCB + posterior sampling.
   - Uses `LLMAdapter` (Gemini Flash primary, Flash-Lite fallback) to synthesize an actionable, creator-friendly `PricingProposal` with projected Revenue Per Visitor (RPV) lift.
   - If the Verifier Agent rejects a proposal, `pricing_node` receives `verifier_feedback` and tightens the action within policy constraints.
3. **Verifier Agent (`verifier_node`):**
   - Enforces deterministic Zyrelyx policy and revenue safety guardrails:
     - Price adjustment stays strictly within `[-25%, +25%]` of baseline price.
     - Net creator payout after Zyrelyx's **10% platform fee** remains strictly positive and protects against margin erosion.
     - Rejects deceptive scarcity, clickbait claims, or unverified/inflated metric assertions.
     - Enforces minimum confidence score threshold.
   - Performs an optional LLM policy audit and routes back to `pricing_node` if any check fails (`max_revisions = 2`).
4. **Execution Agent (`execute_approved_proposal`):**
   - Runs **only after explicit human-in-the-loop approval** (or rejection).
   - Executes a reproducible Control vs. Treatment A/B experiment in the `ZyrelyxStorefrontSimulator`.
   - Computes realized gross revenue, Zyrelyx 10% platform fee, **90% creator net payout** (tracking the 7-day protected payout hold), conversion rate delta, and statistical z-score/p-value.
   - Updates the Contextual Bandit arm posteriors (`BanditArmState`) in PostgreSQL/SQLite so the next cycle learns from real experiment feedback.

---

## 3. Alignment with Zyrelyx's Creator Monetization Ecosystem

| Zyrelyx Product / Rule | How CreatorRevenue AI Adds Direct Value |
|---|---|
| **Superlink** | Recommends link-order and spotlight placement changes (`superlink_reorder`) for high-intent segments |
| **Storefront** | Optimizes digital product pricing, bundles, and checkout offers (`price_optimization`, `bundle_offer`, `checkout_offer`) |
| **Intelligence & Analytics** | Surfaces true conversion signals by separating organic buyer attention from synthetic bot spikes |
| **Protected Payouts (90/10 Split, 7-Day Hold)** | Computes every revenue optimization and experiment readout in terms of **realized creator net payout (90%)** vs **Zyrelyx platform fee (10%)** |
| **Anti-Fraud & Analytics Integrity** | Guardrails actively block inflated metrics claims and filter anomalous traffic prior to decision-making |

---

## 4. Deployment Reliability & Security Design

1. **Same-Origin Reverse Proxy (No CORS Exposure, No Client Secrets):**
   - The browser only calls `/api/*` on the Vercel Next.js origin.
   - `frontend/src/app/api/[...path]/route.ts` forwards requests server-side to `BACKEND_URL`, injecting `X-Gateway-Secret` (if configured) while keeping `GEMINI_API_KEY` and `DATABASE_URL` strictly server-side.
2. **Timeout Mitigation (Vercel 120s Proxy Limit):**
   - `POST /api/v1/cycles/run` immediately persists an `OptimizationJob` (`status=queued`) and returns `202 Accepted` with `job_id` in milliseconds.
   - The frontend polls `GET /api/v1/jobs/{job_id}` until `awaiting_approval` or terminal completion.
   - For serverless backup hosting on **Vercel Functions** (`JOB_EXECUTION_MODE=inline`), the backend runs the fast LangGraph pass inline and persists the exact same job and trace rows.
3. **Cold-Start Resilience (Hugging Face Spaces & Neon Auto Wake-up):**
   - `app/db/database.py` uses `pool_pre_ping=True`, `pool_recycle=300`, and 3-attempt exponential backoff during startup/queries to survive Neon PostgreSQL auto wake-up latency.
   - Next.js proxy automatically retries idempotent `GET` requests on `502`/`503`/`504` and returns structured `{ retryable: true }` responses so the UI shows a smooth waking-up state rather than crashing.
4. **Provider-Independent LLM Adapter:**
   - `LLMAdapter` abstracts the model vendor behind `generate_structured()`.
   - Configured via `LLM_PROVIDER`, `LLM_PRIMARY_MODEL` (`gemini-2.5-flash`), and `LLM_FALLBACK_MODEL` (`gemini-2.5-flash-lite`).
   - Automatic failover on quota/429/timeout plus a deterministic fallback ensures public Demo Mode never fails even without live API quota.
5. **Isolated Public Demo Mode:**
   - Each browser session receives a unique `session_id` persisted in `localStorage`.
   - All storefront products, optimization jobs, proposals, experiments, and bandit states are scoped to `session_id`, allowing multiple hackathon judges to test concurrently without interference.
   - All simulated metrics and benchmark outputs carry explicit `is_simulated: true` flags and UI badges.
