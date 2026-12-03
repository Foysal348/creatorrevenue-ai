# HANDOFF — CreatorRevenue AI (Zyrelyx Global AI Hackathon)

Last updated: 2026-12-03 ~18:12 (GMT+6). Deadline: **Dec 7, 11:00 AM GMT+6**.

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
- **UNPUSHED:** commit `d4709dc` "Midnight Navy footer" (in `frontend/src/components/AppShell.tsx` + one E2E selector tweak). Lint/tsc/build passed locally (0 errors). It has NOT been pushed, deployed, or visually verified.

## 3. Immediate next steps (in order)
1. `git push origin main` (needs network; in this Windows sandbox it must run with sandbox bypass).
2. Wait ~75s for Vercel, then run live E2E (see §5) and read the screenshots — especially check the new footer at the bottom of every page, plus 390px mobile (no horizontal overflow).
3. Verify footer contrast/readability over the constellation canvas; the E2E test now uses `getByRole("banner").getByText("CreatorRevenue AI")` because the footer repeats the brand text.
4. Then offer/produce: Devpost submission text + 3-minute YouTube demo script.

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
