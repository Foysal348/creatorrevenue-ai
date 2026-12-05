# Prompt for the next AI agent (copy-paste)

You are continuing work on **CreatorRevenue AI** in this folder (`d:\DevPost\Zyrelyx Global AI Hackathon`) for the Zyrelyx Global AI Hackathon. **Deadline: Dec 7, 2026, 11:00 AM GMT+6.**

**First, read `HANDOFF.md` in the repo root.** It has the full state, rules, commands and key files. The user speaks Bangla; reply in concise Bangla with clickable `file:///` links.

## Current state
- Live frontend: https://creatorrevenue-ai.vercel.app (Vercel auto-deploys from `main`). Backend on Render is final: **do not touch the backend.**
- The footer is pushed, live, and verified (desktop + 390px, no overflow). Read `HANDOFF.md` §0 first.
- **Open issue:** the live "Run AI Optimization" sometimes fails with `TimeoutError` (Gemini primary model 504 → fallback → job exceeds the 45s backend timeout). Fixing it means a backend change + Render redeploy, so **ask the user before touching the backend**.
- On this PC, `creatorrevenue-ai.vercel.app` only works through edge IP `76.76.21.21` (workaround in `HANDOFF.md` §0).

## Your tasks, in order
1. **Ask the user** whether to fix the AI-run timeout (HANDOFF §0). If they say yes, make the smallest backend change, run the 48 pytest tests, redeploy, then re-run the full live E2E (expected `1 passed`).
2. **Write the Devpost submission text** (English), saved as `DEVPOST_SUBMISSION.md`.
   - Cover: problem, solution, how it works (LangGraph 4 agents, 5D LinUCB, deterministic safety policy, human approval, rollback), tech stack, benchmark results, challenges, what's next, and links.
   - Use only measured numbers: held_out E05 +3.80¢ vs E01, -78% risky changes, -76% churn, 0 policy violations, 450 runs, 48 pytest passing.
   - Include the honest caveats from `HANDOFF.md` §4.
3. **Write a 3-minute YouTube demo script** (`DEMO_SCRIPT.md`) with a timestamped shot list:
   - Overview, then AI Runs (Run, Approve, Apply, Measure, Rollback), Storefront, Benchmark, Architecture.
   - Mention that the demo is a simulation sandbox.
4. Final check: README links work, repo is clean, and everything is pushed.

## Hard rules
- Never read, print or commit `backend/.env`. Never force-push.
- `git config user.email` must stay `159103908+Foysal348@users.noreply.github.com`.
- No new npm dependencies.
- Frontend quality gate (`npm run lint`, `npx tsc --noEmit`, `npm run build`) must show 0 errors and 0 warnings before every push.
- Do not invent metrics or test results.
- Don't resize the background constellation again without asking the user.
- PowerShell: use `;`, not `&&`. Don't use shell `sleep`.
- If you change anything, update `HANDOFF.md` at the end.
