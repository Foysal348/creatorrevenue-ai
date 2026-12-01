"use client";

import { useCallback, useEffect, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { HeaderStatusBar } from "@/components/HeaderStatusBar";
import { KpiStrip } from "@/components/KpiStrip";
import { AgentPipelinePanel } from "@/components/AgentPipelinePanel";
import { ProposalApprovalCard } from "@/components/ProposalApprovalCard";
import { BenchmarkChartPanel } from "@/components/BenchmarkChartPanel";
import { StorefrontOverviewPanel } from "@/components/StorefrontOverviewPanel";
import {
  ApiClientError,
  decideOnProposal,
  fetchDemoState,
  fetchHealth,
  fetchJobStatus,
  resetDemoState,
  rollbackAction,
  runBenchmark,
  startOptimizationCycle,
} from "@/lib/api-client";
import type {
  BenchmarkResponse,
  DemoStateResponse,
  HealthResponse,
  OptimizationJob,
} from "@/lib/types";

const SESSION_STORAGE_KEY = "creatorrevenue_demo_session_id";

function getOrCreateSessionId(): string {
  if (typeof window === "undefined") {
    return "demo_ssr";
  }
  const existing = window.localStorage.getItem(SESSION_STORAGE_KEY);
  if (existing) {
    return existing;
  }
  const generated = `demo_${Math.random().toString(36).slice(2, 10)}`;
  window.localStorage.setItem(SESSION_STORAGE_KEY, generated);
  return generated;
}

export default function DashboardPage() {
  const [sessionId, setSessionId] = useState<string>("");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [demoState, setDemoState] = useState<DemoStateResponse | null>(null);
  const [activeJob, setActiveJob] = useState<OptimizationJob | null>(null);
  const [benchmark, setBenchmark] = useState<BenchmarkResponse | null>(null);

  const [loadingInitial, setLoadingInitial] = useState(true);
  const [runningCycle, setRunningCycle] = useState(false);
  const [pollingJob, setPollingJob] = useState(false);
  const [submittingDecision, setSubmittingDecision] = useState(false);
  const [rollingBackActionId, setRollingBackActionId] = useState<string | null>(null);
  const [loadingBenchmark, setLoadingBenchmark] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [bannerError, setBannerError] = useState<string | null>(null);

  const loadWorkspace = useCallback(async (sid: string) => {
    setBannerError(null);
    try {
      const [healthData, stateData, benchData] = await Promise.all([
        fetchHealth(),
        fetchDemoState(sid),
        runBenchmark(30, 42),
      ]);
      setHealth(healthData);
      setDemoState(stateData);
      setBenchmark(benchData);
      if (stateData.recent_jobs.length > 0) {
        setActiveJob(stateData.recent_jobs[0]);
      } else {
        setActiveJob(null);
      }
    } catch (err) {
      const message =
        err instanceof ApiClientError
          ? err.message
          : "Failed to load CreatorRevenue AI workspace.";
      setBannerError(message);
    } finally {
      setLoadingInitial(false);
    }
  }, []);

  useEffect(() => {
    const sid = getOrCreateSessionId();
    setSessionId(sid);
    void loadWorkspace(sid);
  }, [loadWorkspace]);

  const handleRunCycle = async () => {
    if (!sessionId) return;
    setRunningCycle(true);
    setBannerError(null);
    try {
      const started = await startOptimizationCycle(sessionId);
      setPollingJob(true);

      for (let attempt = 0; attempt < 30; attempt++) {
        const job = await fetchJobStatus(started.job_id);
        setActiveJob(job);
        if (
          job.status === "awaiting_approval" ||
          job.status === "completed" ||
          job.status === "rejected_by_guardrail" ||
          job.status === "failed"
        ) {
          break;
        }
        await new Promise((resolve) => setTimeout(resolve, 600));
      }

      const refreshed = await fetchDemoState(sessionId);
      setDemoState(refreshed);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Optimization cycle failed.");
    } finally {
      setPollingJob(false);
      setRunningCycle(false);
    }
  };

  const handleDecide = async (proposalId: string, decision: "approve" | "reject") => {
    setSubmittingDecision(true);
    setBannerError(null);
    try {
      const expectedVersion = activeProposal?.expected_version ?? demoState?.current_version;
      const result = await decideOnProposal(proposalId, decision, expectedVersion, 500);
      setDemoState(result.state);
      if (result.state.recent_jobs.length > 0) {
        setActiveJob(result.state.recent_jobs[0]);
      }
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Failed to submit decision.");
    } finally {
      setSubmittingDecision(false);
    }
  };

  const handleRollback = async (actionId: string) => {
    setRollingBackActionId(actionId);
    setBannerError(null);
    try {
      const res = await rollbackAction(actionId);
      setDemoState(res.state);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Rollback failed.");
    } finally {
      setRollingBackActionId(null);
    }
  };

  const handleResetDemo = async () => {
    if (!sessionId) return;
    setResetting(true);
    setBannerError(null);
    try {
      const fresh = await resetDemoState(sessionId, 42);
      setDemoState(fresh);
      setActiveJob(null);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Failed to reset demo workspace.");
    } finally {
      setResetting(false);
    }
  };

  const handleRerunBenchmark = async () => {
    setLoadingBenchmark(true);
    setBannerError(null);
    try {
      const bench = await runBenchmark(30, 42);
      setBenchmark(bench);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "Failed to run benchmark.");
    } finally {
      setLoadingBenchmark(false);
    }
  };

  const activeProposal =
    activeJob?.proposal ||
    demoState?.proposals.find((p) => p.status === "awaiting_approval") ||
    demoState?.proposals[0] ||
    null;

  const latestExperiment = demoState?.experiments[0] || null;

  return (
    <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8 space-y-6">
      <HeaderStatusBar
        health={health}
        sessionId={sessionId || "initializing"}
        creatorHandle={demoState?.creator_profile.handle || "LearnLab"}
        cycleCount={demoState?.creator_profile.cycle_count || 0}
        runningCycle={runningCycle}
        resetting={resetting}
        onRunCycle={handleRunCycle}
        onResetDemo={handleResetDemo}
      />

      {demoState?.simulation_notice && (
        <Alert variant="warning">
          <strong>Simulation Disclosure:</strong> {demoState.simulation_notice}
        </Alert>
      )}

      {bannerError && (
        <Alert variant="error">
          <strong>Gateway Notice:</strong> {bannerError}
        </Alert>
      )}

      {loadingInitial || !demoState ? (
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-10 text-center text-sm text-slate-300">
          Connecting to CreatorRevenue AI gateway and initializing isolated Demo Mode...
        </div>
      ) : (
        <>
          <KpiStrip state={demoState} />

          <div className="grid gap-6 lg:grid-cols-2">
            <AgentPipelinePanel activeJob={activeJob} polling={pollingJob} />
            <ProposalApprovalCard
              proposal={activeProposal}
              latestExperiment={latestExperiment}
              submitting={submittingDecision}
              onDecide={handleDecide}
            />
          </div>

          <BenchmarkChartPanel
            benchmark={benchmark}
            loading={loadingBenchmark}
            onRerunBenchmark={handleRerunBenchmark}
          />

          <StorefrontOverviewPanel
            state={demoState}
            rollingBackActionId={rollingBackActionId}
            onRollback={handleRollback}
          />
        </>
      )}
    </main>
  );
}
