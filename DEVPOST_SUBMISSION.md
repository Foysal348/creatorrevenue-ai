# CreatorRevenue AI: Devpost Submission

**Tagline:** Turn audience signals into safe, measurable revenue decisions.

**Links**
- Live app: https://creatorrevenue-ai.vercel.app
- Backend health: https://creatorrevenue-ai.onrender.com/health
- Source code: https://github.com/Foysal348/creatorrevenue-ai
- Architecture diagram: https://creatorrevenue-ai.vercel.app/architecture.svg
- Benchmark protocol and results: https://github.com/Foysal348/creatorrevenue-ai/blob/main/docs/BENCHMARK.md
- Demo video: _add YouTube link here_

> **Simulation notice:** All storefront traffic, A/B outcomes and benchmark runs come from a seeded synthetic simulator (LearnLab). Every result is labeled `SIMULATION` (`is_simulated: true`) in the API and the UI. We make no claim of live Zyrelyx integration or real-world revenue lift.

---

## Inspiration

Creators who sell digital products (courses, templates, notebooks) set prices by guessing. Their traffic data is noisy: bot clicks inflate visits and make conversion look worse than it is. A pricing change can quietly lose money, and most creators have no safe way to test one or undo it.

Most "AI for creators" tools are chatbots that give advice. We wanted an agent system that actually runs the loop: look at the data, propose a bounded change, prove it is safe, wait for the creator's approval, measure the result, and roll back when it fails.

## What it does

CreatorRevenue AI is a closed-loop, multi-agent revenue optimizer built around the Zyrelyx creator model (Storefront, Superlink, 90/10 payouts). It runs on a sandbox storefront called LearnLab with three products.

One optimization cycle:
1. **Observe:** reads storefront telemetry and filters out synthetic bot clicks.
2. **Diagnose:** finds the product with the biggest conversion bottleneck on clean organic traffic.
3. **Propose:** a contextual bandit picks one of five bounded price moves (−15% to +15%, or no change).
4. **Verify:** a deterministic safety policy checks the proposal in integer cents. If it fails, the graph sends it back for revision (up to 2 times).
5. **Approve:** nothing changes until the creator approves in the UI.
6. **Apply:** the change is saved as a new immutable storefront version.
7. **Measure:** a simulated Control vs. New Price A/B test (Welch's t-test) reports the winner, or says "inconclusive" when the evidence is weak. If the new price lost, the agent recommends a one-click rollback.

The dashboard has five views: Overview, AI Runs (the live 7-stage pipeline), Storefront (version history and rollback), Benchmark, and Architecture.

## How we built it

**Agents (LangGraph, 4 agents)**
- **Audience Agent:** separates organic visits from bot bursts and returns a structured `AudienceDiagnosis` (Pydantic schema).
- **Pricing Agent:** scores 5 discrete price arms with 5D LinUCB plus Beta-Bernoulli Thompson Sampling. Each SKU has its own bandit state. Once at least two prices have been observed, a locally weighted Ridge model refits price elasticity from the session's own history.
- **Verifier Agent:** a deterministic policy gate, not an LLM. It checks:
  - price within product bounds;
  - at most ±15% change per step;
  - discount at most 20% below baseline;
  - net margin of at least 20% after the 10% platform fee;
  - a minimum confidence threshold;
  - abstention on low-sample traffic;
  - positive expected lift;
  - no deceptive or prompt-injected claims.
- **Execution Agent:** waits for human approval and applies the change. It enforces optimistic versioning (`409` on a stale version), idempotency keys and a transactional re-check of the safety policy (`422` if the proposal was tampered with). Every step is written to an immutable audit log, and rollback creates a new version snapshot.

**LLM layer**
- Provider-independent adapter with structured JSON output.
- Gemini Flash is the primary model, with Gemini Flash-Lite as failover. If every cloud model fails, a deterministic offline fallback takes over, and the UI labels which model actually answered.
- Hard cap of 3 LLM calls per run. Cache hits are not counted toward the cap.

**Reliability and security**
- Async jobs with polling, so long runs never hit proxy timeouts.
- Recovery of stuck jobs at startup.
- Same-origin Next.js API gateway that injects a server-side secret.
- Per-session tenant isolation through a mandatory `X-Demo-Session` header.
- Rate limiting and a guided "failure case" panel where judges can trigger the `422` and `409` refusals themselves.

**Stack:** Next.js 15, React 19, TypeScript, Tailwind CSS v4, Recharts (frontend, on Vercel). Python, FastAPI, LangGraph, Pydantic, SQLAlchemy, scikit-learn, NumPy (backend, Docker on Render). Neon PostgreSQL. Google Gemini API.

## Benchmark results (SIMULATION)

We compared 6 methods over **450 runs**:
- LearnLab simulator, 36 rounds per run;
- 3 scenarios: normal, low-data and high-elasticity;
- 5 dev seeds plus 20 frozen held-out seeds that were never tuned on.

Optimizers can only see observable data. Any attempt to read hidden simulator parameters raises an `OracleLeakageError`.

Experiments: E01 Static baseline, E02 Random feasible, E03 Rule heuristic, E04 Bandit only, **E05 Full system**, E06 Full system without the Verifier.

Metric: net contribution per visitor (NCPV), in cents.

| Held-out (60 runs each) | Mean NCPV | Δ vs Static | 95% CI vs Static | Price changes / run |
|---|---:|---:|---|---:|
| E01 Static | 101.17¢ | 0.00¢ | n/a | 0.00 |
| E02 Random | 94.75¢ | −6.41¢ | [−8.33, −4.58] | 27.45 |
| E03 Rule heuristic | 103.02¢ | +1.85¢ | [+1.59, +2.09] | 2.00 |
| E04 Bandit only | 94.77¢ | −6.39¢ | [−8.79, −4.06] | 25.25 |
| **E05 Full system** | **104.96¢** | **+3.80¢** | **[+3.23, +4.40]** | 10.73 |
| E06 No Verifier | 104.41¢ | +3.24¢ | [+2.60, +3.86] | 19.67 |

What the numbers show:
- **E05 has the highest mean NCPV on the held-out split (+3.80¢ vs Static).** It is also highest on the dev split (+3.31¢).
- **Bot filtering and Ridge refit matter.** E04 (bandit alone, misled by bot spikes) loses 6.39¢. E05 beats E04 by +10.19¢ (95% CI [+7.93, +12.45]).
- **The Verifier makes the system calmer and safer.** E05 changes price 45% less often than E06 (10.73 vs 19.67 changes per run). In low-data traffic it turns E06's −2.03¢ into +0.59¢. It also cuts risky changes by **78%** vs E04 and 76% vs E06, and cuts price churn by **76%** vs E04.
- **0 applied policy violations across all 450 runs.**

### Honest caveats
- **Simulation only.** These results describe optimizer behavior under the simulator's assumptions, not real market lift.
- **E05's lead comes mostly from one scenario.** Per-scenario held-out means vs Static:

  | Scenario | E03 | E05 | E06 |
  |---|---:|---:|---:|
  | normal | +1.51¢ | +0.49¢ | +0.54¢ |
  | low-data | +1.36¢ | +0.59¢ | −2.03¢ |
  | high-elasticity | +2.69¢ | +10.31¢ | +11.21¢ |

  - On stable normal traffic the simple rule heuristic (E03) earns more than E05.
  - E06 (no Verifier) is slightly ahead of E05 in normal and high-elasticity traffic.
- **E05's main proven strength is safety under low data,** not maximum profit. In low-data traffic its gain over Static (+0.59¢, 95% CI [−0.21, +1.44]) is not statistically significant. What it does show there is far fewer risky changes and far less churn.
- **The live demo learns per session.** Bandit state is stored per demo session, so learning starts fresh for each visitor.
- **Known limits:**
  - In production, rate limiting and caching coordinate through PostgreSQL, with a bounded in-memory fallback.
  - The backend runs on Render's free tier, so the first request after idle can take about 40–50 seconds.

## Challenges we ran into

- **Bot noise fooled the bandit.** Additive bot bursts inflated visit counts, so the bandit-only variant learned the wrong prices. Filtering bots before learning was the single biggest improvement.
- **Proving we didn't cheat.** We had to make sure no optimizer could peek at the simulator's hidden demand curve. Guarded views that raise errors on hidden fields turned that rule into something tests can check.
- **LLM latency on a live demo.** During the final week the primary Gemini model sometimes returned `504 DEADLINE_EXCEEDED`. Two 12-second retries per agent pushed whole runs past the job time limit. We changed the adapter to fail over immediately on a timeout and to skip a timed-out model for 90 seconds. We also raised the job limit to 60 seconds and added a test for this behavior.
- **Cold starts.** The free-tier backend sleeps when idle. Async jobs, GET retries in the gateway and a visible warm-up notice keep the demo usable while it wakes.

## Accomplishments we're proud of

- A full loop that really runs end to end on a live deployment: observe, diagnose, propose, verify, approve, apply, measure, roll back.
- The safety rules are enforced by code in integer cents, not by a prompt.
- A benchmark with frozen held-out seeds, ablations for each agent, 95% bootstrap CIs, and a plain statement of where our system does not win.
- 49 backend tests (pytest) and a Playwright end-to-end test of the full judge journey, including a 390px mobile overflow check.

## What we learned

- In noisy, low-data settings, deciding not to act is often worth more than a clever model.
- Deterministic guardrails around an LLM are easier to trust and test than asking the LLM to behave.
- Reporting where a method loses makes the results more credible.

## What's next

- A real Zyrelyx storefront adapter behind OAuth, starting with read-only telemetry.
- More action types: bundle offers, landing-page variants and Superlink reordering.
- CSV telemetry import, so creators can test the system on their own data.
- More creator profiles (design assets, productivity templates) and the optional E07/E08 benchmarks.

## Built with

nextjs · react · typescript · tailwindcss · recharts · python · fastapi · langgraph · pydantic · sqlalchemy · scikit-learn · numpy · google-gemini · postgresql · neon · vercel · render · docker · pytest · playwright

## Third-party disclosure

All third-party libraries, models and services are credited in the README "Credits & Third-Party Disclosures" section. The project was built during the Dec 1–7, 2026 sprint with AI coding assistance. All results were checked against the automated tests and the benchmark artifact.
