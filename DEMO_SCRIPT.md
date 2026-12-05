# CreatorRevenue AI: 3-Minute Demo Script

**Target length:** 3:00. The rules allow 2–4 minutes, and the video must be Public or Unlisted.
**Speaking pace:** about 140 words per minute. The voiceover below is about 420 words.

## Before you record
1. Open https://creatorrevenue-ai.onrender.com/health and wait for `"status":"ok"` (the first request can take ~40s).
2. Open https://creatorrevenue-ai.vercel.app in an incognito window, at 1280–1440px width and 100% zoom.
3. Do one practice run on **AI Runs** so the backend and the LLM path are warm, then click **Reset Demo**.
4. Hide bookmarks and notifications. Record at 1080p.
5. If a run is slow during recording, keep talking over the progress bar, or cut the wait in editing. Never fake the result.

---

## Shot list

| Time | Screen / action | Voiceover |
|---|---|---|
| **0:00–0:15** | **Overview.** Hold on the hero, then slowly move the mouse over the KPI cards. Point at the yellow `SIMULATION · LearnLab` badge. | "Creators price digital products by guessing, and their traffic is full of bot clicks. CreatorRevenue AI is a multi-agent system that turns that noisy data into safe, measurable pricing decisions. Everything you'll see runs in a simulation sandbox called LearnLab. No real buyers are charged." |
| **0:15–0:30** | Scroll to **Storefront Conversion Funnel** and **Bot vs Organic Traffic**, then **Net Profit per Round**. | "The dashboard separates organic visits from bot bursts before anything else. Bots inflate visits and hide the real conversion rate, so this filtering step matters for everything after it." |
| **0:30–0:50** | Click **AI Runs**. Click **Run AI Optimization**. Let the 7-stage pipeline animate (Observe → Diagnose → Propose → Verify). | "One click starts a LangGraph cycle with four agents. The Audience agent filters bots and finds the bottleneck product. The Pricing agent uses a contextual bandit, LinUCB with a Ridge elasticity model, to choose one of five bounded price moves." |
| **0:50–1:05** | Click the **4. Verify** stage card to open the checks. Point at the model badge (for example `Live Gemini · gemini-3.5-flash-lite`). | "Then the Verifier checks the proposal with deterministic code, not a prompt. It allows at most fifteen percent per step and requires at least a twenty percent margin after the platform fee. Low-sample guesses are rejected. The badge shows exactly which model answered, including fallbacks." |
| **1:05–1:25** | Click **Review & Approve Change**. In the dialog, click **Confirm & Apply to Sandbox**. | "Nothing changes without the creator. I approve it, and the change is saved as a new storefront version, with a version check so a stale approval can't overwrite newer data." |
| **1:25–1:45** | Show **Simulated A/B Outcome** (winner, or "Inconclusive") and the **Closed-Loop Agent Recommendation**. If it recommends rollback, click **Approve Rollback**. | "The system then runs a controlled A/B test with a t-test. Here it reports honestly what happened. When the new price loses, the agent recommends rolling back, and one click restores the previous version." |
| **1:45–1:55** | Scroll to **Safety Refusal Tests**. Click **Test Forbidden +50% Price**, show the refusal, then click **Test Stale Version (409)**. | "Judges can try to break it. A fifty percent price surge is blocked, and a stale version is rejected with a 409." |
| **1:55–2:15** | Click **Storefront**. Show **Price History Across Storefront Versions**. Click **Rollback v2**, and the label changes to **Current Version: v3**. | "Every change is an immutable version with an audit trail. Rolling back doesn't delete history. It creates a new version, so you can always see what happened and when." |
| **2:15–2:45** | Click **Benchmark**. Show **Measured Benchmark Findings**, then the **Cumulative Net Profit Learning Curve** and the **95% Bootstrap CI** chart. Click **Inspect Full Table** at the end. | "We benchmarked six methods over 450 simulated runs, with frozen held-out seeds and no access to hidden simulator data. The full system has the highest mean profit per visitor, plus 3.8 cents over a static price. With low data, it makes 78 percent fewer risky changes than the bandit alone, and there were zero policy violations. We also show where it doesn't win: on stable traffic, a simple rule does better." |
| **2:45–3:00** | Click **Architecture**. Show the animated system diagram. End on the footer, which shows the GitHub link and the sandbox notice. | "Next.js on Vercel, FastAPI and LangGraph on Render, Neon Postgres, and Gemini with a deterministic fallback. The code, tests and benchmark are open source. CreatorRevenue AI: safe, measurable revenue decisions for creators." |

---

## Notes
- **Numbers spoken in the video** (all from `docs/BENCHMARK.md`, held-out split):
  - 450 runs;
  - E05 +3.80¢ vs static;
  - −78% risky changes vs E04 in low-data;
  - 0 policy violations.
  - Don't round them up or add new ones.
- **If the A/B result is "Inconclusive,"** say: "Here the evidence isn't strong enough, so the system doesn't claim a win." This is a strength, so keep it in.
- **Fallback model.** The live run may use `gemini-3.5-flash-lite` because the primary model is often rate-limited. The badge shows this, and the voiceover already covers it.
- **Title suggestion:** "CreatorRevenue AI: Safe Multi-Agent Pricing for Creators (Zyrelyx Global AI Hackathon)"
- **Description:** paste the tagline, the live link, the GitHub link and the simulation notice from `DEVPOST_SUBMISSION.md`.
