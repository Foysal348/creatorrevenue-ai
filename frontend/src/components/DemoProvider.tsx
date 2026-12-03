"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  ApiClientError,
  decideOnProposal,
  fetchDemoState,
  fetchHealth,
  fetchJobStatus,
  resetDemoState,
  rollbackAction,
  startOptimizationCycle,
  triggerDemoFailureCase,
} from "@/lib/api-client";
import type {
  DemoStateResponse,
  FailureCaseResult,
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
  const suffix =
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID().replace(/-/g, "").slice(0, 12)
      : Math.random().toString(36).slice(2, 10);
  const generated = `demo_${suffix}`;
  window.localStorage.setItem(SESSION_STORAGE_KEY, generated);
  return generated;
}

interface DemoContextValue {
  sessionId: string;
  health: HealthResponse | null;
  demoState: DemoStateResponse | null;
  activeJob: OptimizationJob | null;
  setActiveJob: React.Dispatch<React.SetStateAction<OptimizationJob | null>>;
  loadingInitial: boolean;
  slowLoading: boolean;
  runningCycle: boolean;
  pollingJob: boolean;
  submittingDecision: boolean;
  rollingBackActionId: string | null;
  resetting: boolean;
  error: string | null;
  clearError: () => void;
  refreshWorkspace: () => Promise<void>;
  runCycle: (focusSku?: string) => Promise<OptimizationJob | null>;
  decideProposal: (
    proposalId: string,
    decision: "approve" | "reject",
    expectedVersion?: number
  ) => Promise<boolean>;
  rollbackStorefront: (actionId: string) => Promise<{
    restoredFrom: number;
    afterVersion: number;
  } | null>;
  triggerFailureCase: (
    scenario: "forbidden_price" | "stale_version"
  ) => Promise<FailureCaseResult | null>;
  resetDemo: () => Promise<void>;
}

const DemoContext = createContext<DemoContextValue | null>(null);

export function DemoProvider({ children }: { children: React.ReactNode }) {
  const [sessionId, setSessionId] = useState("");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [demoState, setDemoState] = useState<DemoStateResponse | null>(null);
  const [activeJob, setActiveJob] = useState<OptimizationJob | null>(null);
  const [loadingInitial, setLoadingInitial] = useState(true);
  const [slowLoading, setSlowLoading] = useState(false);
  const [runningCycle, setRunningCycle] = useState(false);
  const [pollingJob, setPollingJob] = useState(false);
  const [submittingDecision, setSubmittingDecision] = useState(false);
  const [rollingBackActionId, setRollingBackActionId] = useState<string | null>(null);
  const [resetting, setResetting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadWorkspace = useCallback(async (sid: string) => {
    setError(null);
    setLoadingInitial(true);
    try {
      const [healthData, stateData] = await Promise.all([fetchHealth(), fetchDemoState(sid)]);
      setHealth(healthData);
      setDemoState(stateData);
      if (stateData.recent_jobs.length > 0) {
        setActiveJob(stateData.recent_jobs[0]);
      } else {
        setActiveJob(null);
      }
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to connect to CreatorRevenue AI gateway."
      );
    } finally {
      setLoadingInitial(false);
    }
  }, []);

  useEffect(() => {
    const sid = getOrCreateSessionId();
    setSessionId(sid);
    void loadWorkspace(sid);
  }, [loadWorkspace]);

  useEffect(() => {
    if (!loadingInitial) {
      setSlowLoading(false);
      return;
    }
    const timer = window.setTimeout(() => setSlowLoading(true), 3000);
    return () => window.clearTimeout(timer);
  }, [loadingInitial]);

  const refreshWorkspace = useCallback(async () => {
    if (!sessionId) return;
    await loadWorkspace(sessionId);
  }, [sessionId, loadWorkspace]);

  const runCycle = useCallback(
    async (focusSku?: string): Promise<OptimizationJob | null> => {
      if (!sessionId) return null;
      setRunningCycle(true);
      setError(null);
      let finalJob: OptimizationJob | null = null;
      try {
        const started = await startOptimizationCycle(sessionId, focusSku);
        setPollingJob(true);

        for (let attempt = 0; attempt < 90; attempt++) {
          const job = await fetchJobStatus(started.job_id, sessionId);
          setActiveJob(job);
          finalJob = job;
          if (
            job.status === "awaiting_approval" ||
            job.status === "completed" ||
            job.status === "rejected_by_guardrail" ||
            job.status === "failed"
          ) {
            break;
          }
          await new Promise((resolve) => setTimeout(resolve, 750));
        }

        const refreshed = await fetchDemoState(sessionId);
        setDemoState(refreshed);
        return finalJob;
      } catch (err) {
        setError(err instanceof Error ? err.message : "Optimization cycle failed.");
        return null;
      } finally {
        setPollingJob(false);
        setRunningCycle(false);
      }
    },
    [sessionId]
  );

  const decideProposal = useCallback(
    async (
      proposalId: string,
      decision: "approve" | "reject",
      expectedVersion?: number
    ): Promise<boolean> => {
      setSubmittingDecision(true);
      setError(null);
      try {
        const result = await decideOnProposal(
          proposalId,
          decision,
          expectedVersion,
          500,
          sessionId
        );
        setDemoState(result.state);
        if (result.state.recent_jobs.length > 0) {
          setActiveJob(result.state.recent_jobs[0]);
        }
        return true;
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to apply decision.");
        return false;
      } finally {
        setSubmittingDecision(false);
      }
    },
    [sessionId]
  );

  const rollbackStorefront = useCallback(
    async (actionId: string) => {
      setRollingBackActionId(actionId);
      setError(null);
      try {
        const res = await rollbackAction(actionId, sessionId);
        setDemoState(res.state);
        return {
          restoredFrom: res.restored_from_version,
          afterVersion: res.after_version,
        };
      } catch (err) {
        setError(err instanceof Error ? err.message : "Rollback failed.");
        return null;
      } finally {
        setRollingBackActionId(null);
      }
    },
    [sessionId]
  );

  const triggerFailureCase = useCallback(
    async (scenario: "forbidden_price" | "stale_version"): Promise<FailureCaseResult | null> => {
      if (!sessionId) return null;
      setError(null);
      try {
        const res = await triggerDemoFailureCase(sessionId, scenario);
        setDemoState(res.state);
        return res;
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failure-case simulation failed.");
        return null;
      }
    },
    [sessionId]
  );

  const resetDemo = useCallback(async () => {
    if (!sessionId) return;
    setResetting(true);
    setError(null);
    try {
      const fresh = await resetDemoState(sessionId, 42);
      setDemoState(fresh);
      setActiveJob(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reset demo session.");
    } finally {
      setResetting(false);
    }
  }, [sessionId]);

  return (
    <DemoContext.Provider
      value={{
        sessionId,
        health,
        demoState,
        activeJob,
        setActiveJob,
        loadingInitial,
        slowLoading,
        runningCycle,
        pollingJob,
        submittingDecision,
        rollingBackActionId,
        resetting,
        error,
        clearError: () => setError(null),
        refreshWorkspace,
        runCycle,
        decideProposal,
        rollbackStorefront,
        triggerFailureCase,
        resetDemo,
      }}
    >
      {children}
    </DemoContext.Provider>
  );
}

export function useDemo() {
  const ctx = useContext(DemoContext);
  if (!ctx) {
    throw new Error("useDemo must be used within a DemoProvider");
  }
  return ctx;
}
