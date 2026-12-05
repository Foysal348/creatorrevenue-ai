# HANDOFF — CreatorRevenue AI (Zyrelyx Global AI Hackathon)

Last updated: 2026-12-05 ~21:30 (GMT+6). Deadline: **Dec 7, 11:00 AM GMT+6**.

## 0. Latest session (Dec 5, evening) — read first
- Footer commit `d4709dc` + this file are **pushed** (`eac925a..e50d992`) and live on Vercel.
- Footer verified live on all 5 pages at 1280px and 390px: readable, "System Online · postgresql" pulse works, **no horizontal overflow**. Screenshots: `*_footer_desk.png`, `*_footer_m390.png` in the artifact dir (§5).
- **Network quirk (this PC only):** Vercel's DNS answer `216.198.79.195` is unreachable from this ISP, but the Vercel edge IP `76.76.21.21` works. Playwright workaround: a temp config with `launchOptions.args: ["--host-resolver-rules=MAP creatorrevenue-ai.vercel.app 76.76.21.21"]`; for curl use `--resolve creatorrevenue-ai.vercel.app:443:76.76.21.21`. Judges are not affected.
- **Open issue: live "Run AI Optimization" fails intermittently** with `TimeoutError: optimization failed.` Measured cause: primary model `gemini-3.8-flash` returns `504 DEADLINE_EXCEEDED` twice (12s LLM timeout each), then falls back to `gemini-3.5-flash-lite`. One cold run took **42s**, which is right at `job_timeout_seconds = 45` (`backend/app/services/job_service.py`, `backend/app/core/config.py`), so slower runs exceed it and the job is marked failed. Cached runs finish in ~4s. The full E2E (`dashboard.spec.ts`) failed 3/3 times at the "Review & Approve Change" step because of this. The fix would be backend-only (for example raise `job_timeout_seconds`, or cut primary-model retries to 1) plus a Render redeploy. **That breaks the "don't touch backend" rule, so ask the user first.**
- Not done yet: `DEVPOST_SUBMISSION.md`, `DEMO_SCRIPT.md` (see `NEXT_AGENT_PROMPT.md`).

## 1. Project snapshot
- Repo: `d:\DevPost\Zyrelyx Global AI Hackathon` · GitHub `https://github.com/Foysal348/creatorrevenue-ai` (branch `main`)
- Live frontend (Vercel, auto-deploys on push to `main`, ~60–75s): https://creatorrevenue-ai.vercel.app
- Live backend (Render, service `srv-dc81hu6k1f9s73biondg`): https://creatorrevenue-ai.onrender.com — serves Commit `b33acfd`; **no redeploy needed for frontend-only changes**.
- Brand name is final: **CreatorRevenue AI** (user explicitly rejected renaming).
- Stack: Next.js 15.5 + React 19 + Tailwind v4 + Recharts (frontend); FastAPI + LangGraph + Gemini + Neon PostgreSQL (backend).

## 2. State of the work
- Backend: 48 pytest passing; benchmark (450 runs, 0 policy violations): E05 ranks #1 (held_out +3.80¢ vs E01, -78% risky changes, -76% churn). **Do not touch backend** unless asked.
- Judge audit score went 56.5 → 84.75 → 95.25 → 98.25 / 100 (4 rounds).
- Frontend visual upgrade (Stripe/Vercel/Raycast "wow" style) — all pushed & verified live **except the last commit**:
  - `RevenueWaveCanvas` (3D silk wave hero), `LiveOrchestrationGraph` (Architecture), `AnimatedDecisionPipeline` (AI Runs, with Replay Flow), `SpotlightCard` (deep hover glow + tilt + accent bar), `AnimatedNumber`, `AmbientBackgroundCanvas` (full-page constellation), `lib/chartTheme.ts` (dark-glass tooltips), gradient/area charts, animated `public/architecture.svg` (+ copy in `docs/architecture.svg`).
- Commit `d4709dc` "Midnight Navy footer" (`frontend/src/components/AppShell.tsx` + one E2E selector tweak): pushed, live, and verified on Dec 5 (see §0).

## 3. Immediate next steps (in order)
1. ~~Push + verify footer~~ (done Dec 5, see §0).
2. Ask the user whether to fix the Gemini job-timeout issue in §0 (backend change + Render redeploy).
3. Write the Devpost submission text + 3-minute YouTube demo script (`NEXT_AGENT_PROMPT.md` tasks 2–3).
4. Re-run the full live E2E. Expected `1 passed` once the AI run stops timing out (before recording, warm the backend with `/health` and do one manual run).

## 4. Known notes / possible polish
- Ambient constellation was tuned by user feedback: nodes `r=3.4–5.6`, links `3px`, ~95 nodes desktop, link distance 220px. User said "first too small → 4x bigger → too big → half". Don't resize again without asking.
- User asked to make hover on the first three screenshots (KPI cards, storefront product cards, architecture pillar cards) darker — done via `SpotlightCard` (spotlight alpha ~0.28–0.32). Confirm user is happy.
- Honest technical caveats the judges noted (keep in submission text, don't hide): BanditArmState in live demo is session-based; E03 heuristic can beat E05 on mean NCPV when static prior is right (+5.65¢ vs +3.22¢); E05 vs E04 CIs overlap on stable held_out traffic; E05's proven strength = low-data safety (-78% risky, -75% churn, 0 violations). Minor non-blocking nits: `c` vs `¢` in collapsed benchmark table, single-worker in-memory rate limit, Gross vs Net label in runs bar chart.
- Chart SVG gotcha: do NOT apply SVG `filter` to perfectly flat horizontal Recharts lines (zero-height bbox → line disappears). Already removed from storefront price chart.
- Recharts animations: E2E waits ~1.2s before screenshots so charts finish drawing.

## 5. How to verify (commands)
```powershell
# Frontend quality gate (must be 0 errors/warnings)
cd frontend; npm run lint; npx tsc --noEmit; npm run build

# Live E2E + screenshots (Edge). Needs sandbox bypass on Windows; first launch sometimes fails with TransactNamedPipe error -> just retry.
$env:PLAYWRIGHT_ARTIFACT_DIR="C:\Users\hp\.gemini\antigravity\brain\a6fa2093-bd14-40f6-8d73-51feb36d1336"
$env:PLAYWRIGHT_BASE_URL="https://creatorrevenue-ai.vercel.app"
$env:PLAYWRIGHT_CHANNEL="msedge"
cd frontend; npx playwright test --timeout=180000
```
Screenshots written: `overview_v2.png`, `runs_v2.png`, `storefront_v2.png`, `benchmark_v2.png`, `architecture_v2.png`. Expected: `1 passed`.

## 6. Rules / constraints to keep
- `git config user.email` = `159103908+Foysal348@users.noreply.github.com`. **Never force-push. Never read/print/commit `backend/.env`.**
- No new npm dependencies (no Three.js/Framer) — all motion is Canvas 2D, SVG SMIL/CSS, and CSS 3D.
- Respect `prefers-reduced-motion` and pause canvas when `document.hidden`.
- Don't fabricate metrics; report only measured results.
- PowerShell: use `;` not `&&`. Never use shell `sleep`.
- User communicates in **Bangla**; reply concisely in Bangla with clickable `file:///` links.

## 7. Key files
- `frontend/src/components/`: `AppShell.tsx` (header + new footer), `SpotlightCard.tsx`, `KpiStrip.tsx`, `AnimatedDecisionPipeline.tsx`, `LiveOrchestrationGraph.tsx`, `RevenueWaveCanvas.tsx`, `AmbientBackgroundCanvas.tsx`, `AnimatedNumber.tsx`
- `frontend/src/app/`: `page.tsx` (Overview), `runs/`, `storefront/`, `benchmark/`, `architecture/`, `globals.css`, `layout.tsx`
- `frontend/src/lib/chartTheme.ts`, `frontend/public/architecture.svg`, `frontend/e2e/dashboard.spec.ts`
