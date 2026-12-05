# HANDOFF — CreatorRevenue AI (Zyrelyx Global AI Hackathon)

Last updated: 2026-12-05 ~21:30 (GMT+6). Deadline: **Dec 7, 11:00 AM GMT+6**.

## 0. Latest session (Dec 5, evening) — read first
- Footer commit `d4709dc` + this file are **pushed** (`eac925a..e50d992`) and live on Vercel.
- Footer verified live on all 5 pages at 1280px and 390px: readable, "System Online · postgresql" pulse works, **no horizontal overflow**. Screenshots: `*_footer_desk.png`, `*_footer_m390.png` in the artifact dir (§5).
- **Network quirk (this PC only):** Vercel's DNS answer `216.198.79.195` is unreachable from this ISP, but the Vercel edge IP `76.76.21.21` works. Playwright workaround: a temp config with `launchOptions.args: ["--host-resolver-rules=MAP creatorrevenue-ai.vercel.app 76.76.21.21"]`; for curl use `--resolve creatorrevenue-ai.vercel.app:443:76.76.21.21`. Judges are not affected.
- **AI-run timeout: fixed (user approved the backend change), commit `244ba24`.** Cause: `gemini-3.8-flash` returned `504 DEADLINE_EXCEEDED` twice per agent call (12s each), so a run took ~42s against a 45s job limit and often failed with `TimeoutError: optimization failed.` (full E2E failed 3/3 times before the fix).
  - `backend/app/llm/adapter.py`: a timeout (504 / DEADLINE_EXCEEDED / timeout) now fails over to the fallback model immediately with no retry, and puts the model in a 90s cooldown so the next agent call skips it. `fallback_used`/`reason` metadata is now correct when the primary is skipped.
  - `backend/app/core/config.py`: `job_timeout_seconds` 45 → 60 (the frontend polls ~67s).
  - Tests: new `test_gemini_adapter_timeout_fails_over_without_retry_and_cools_down`; autouse cooldown reset in `tests/conftest.py`. **49 pytest passing** (was 48).
  - After the push: 3 fresh API runs finished in 33s / 29s / 13s (all `awaiting_approval`), and the full live E2E gave **`1 passed` (55.7s)**.
  - **Unconfirmed:** whether Render auto-deployed `244ba24`. Health stayed up the whole time, and Gemini returned 429/503 (not 504) during the tests, so the new code path wasn't exercised. Check the Render dashboard (service `srv-dc81hu6k1f9s73biondg`) for the deployed commit. If it is still `b33acfd`, click "Manual Deploy → Deploy latest commit".
  - Gemini quota note: during testing the primary model often returned `429 RESOURCE_EXHAUSTED`, so most live runs use `gemini-3.5-flash-lite` (the UI shows this honestly).
- **Written (Dec 5, late):** [`DEVPOST_SUBMISSION.md`](DEVPOST_SUBMISSION.md) and [`DEMO_SCRIPT.md`](DEMO_SCRIPT.md). All numbers come from `docs/BENCHMARK.md` and `benchmarks/results/core_benchmark_latest.json` (commit `b33acfd`).
  - The old caveat "E03 +5.65¢ vs E05 +3.22¢" in §4 does **not** match the current artifact, so it was not used. The submission uses the per-scenario held-out means computed from the JSON instead: normal E03 +1.51 / E05 +0.49 / E06 +0.54; low-data E03 +1.36 / E05 +0.59 / E06 −2.03; high-elasticity E03 +2.69 / E05 +10.31 / E06 +11.21 (¢ vs E01).
  - README links checked: all local targets exist, and the live, health and GitHub URLs return 200.
- Remaining for the user:
  - Confirm on Render that `244ba24` (or later) is deployed.
  - Record the video using `DEMO_SCRIPT.md` and upload it as Public or Unlisted.
  - Paste the YouTube link into `DEVPOST_SUBMISSION.md` and onto Devpost.
  - Publish on Devpost before Dec 7, 11:00 GMT+6.

## 1. Project snapshot
- Repo: `d:\DevPost\Zyrelyx Global AI Hackathon` · GitHub `https://github.com/Foysal348/creatorrevenue-ai` (branch `main`)
- Live frontend (Vercel, auto-deploys on push to `main`, ~60–75s): https://creatorrevenue-ai.vercel.app
- Live backend (Render, service `srv-dc81hu6k1f9s73biondg`): https://creatorrevenue-ai.onrender.com — serves Commit `b33acfd`; **no redeploy needed for frontend-only changes**.
- Brand name is final: **CreatorRevenue AI** (user explicitly rejected renaming).
- Stack: Next.js 15.5 + React 19 + Tailwind v4 + Recharts (frontend); FastAPI + LangGraph + Gemini + Neon PostgreSQL (backend).

## 2. State of the work
- Backend: 49 pytest passing (48 + 1 timeout-failover test added Dec 5); benchmark (450 runs, 0 policy violations): E05 ranks #1 (held_out +3.80¢ vs E01, -78% risky changes, -76% churn). **Do not touch backend** unless asked.
- Judge audit score went 56.5 → 84.75 → 95.25 → 98.25 / 100 (4 rounds).
- Frontend visual upgrade (Stripe/Vercel/Raycast "wow" style) — all pushed & verified live **except the last commit**:
  - `RevenueWaveCanvas` (3D silk wave hero), `LiveOrchestrationGraph` (Architecture), `AnimatedDecisionPipeline` (AI Runs, with Replay Flow), `SpotlightCard` (deep hover glow + tilt + accent bar), `AnimatedNumber`, `AmbientBackgroundCanvas` (full-page constellation), `lib/chartTheme.ts` (dark-glass tooltips), gradient/area charts, animated `public/architecture.svg` (+ copy in `docs/architecture.svg`).
- Commit `d4709dc` "Midnight Navy footer" (`frontend/src/components/AppShell.tsx` + one E2E selector tweak): pushed, live, and verified on Dec 5 (see §0).

## 3. Immediate next steps (in order)
1. ~~Push + verify footer~~ (done Dec 5, see §0).
2. ~~Fix the Gemini job timeout~~ (done in `244ba24`). Only open item: confirm on Render that `244ba24` is deployed.
3. ~~Write the Devpost submission text + demo script~~ (done: `DEVPOST_SUBMISSION.md`, `DEMO_SCRIPT.md`).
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
