import type {
  CoreBenchmarkArtifact,
  DemoStateResponse,
  ExperimentRun,
  FailureCaseResult,
  HealthResponse,
  OptimizationJob,
  Proposal,
  StorefrontAction,
} from "./types";

export class ApiClientError extends Error {
  status: number;
  retryable: boolean;

  constructor(message: string, status: number, retryable = false) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.retryable = retryable;
  }
}

async function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function requestJson<T>(path: string, init?: RequestInit, retries = 2): Promise<T> {
  let attempt = 0;
  while (true) {
    try {
      const response = await fetch(path, {
        ...init,
        headers: {
          "Content-Type": "application/json",
          ...(init?.headers || {}),
        },
        cache: "no-store",
      });

      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as {
          detail?: string;
          message?: string;
          retryable?: boolean;
        };
        const isTransient = response.status === 502 || response.status === 503 || response.status === 504;
        if ((isTransient || body.retryable) && attempt < retries) {
          attempt += 1;
          await sleep(800 * attempt);
          continue;
        }
        throw new ApiClientError(
          body.message || body.detail || `Request failed with status ${response.status}`,
          response.status,
          Boolean(body.retryable || isTransient || response.status === 429)
        );
      }

      return (await response.json()) as T;
    } catch (error) {
      if (error instanceof ApiClientError) {
        throw error;
      }
      if (attempt < retries) {
        attempt += 1;
        await sleep(800 * attempt);
        continue;
      }
      throw new ApiClientError(
        "Unable to reach API gateway. Backend may still be waking up.",
        503,
        true
      );
    }
  }
}

export function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/api/health");
}

export function fetchDemoState(sessionId: string): Promise<DemoStateResponse> {
  return requestJson<DemoStateResponse>(
    `/api/v1/demo/state?session_id=${encodeURIComponent(sessionId)}`,
    {
      headers: { "X-Demo-Session": sessionId },
    }
  );
}

export function resetDemoState(sessionId: string, seed = 42): Promise<DemoStateResponse> {
  return requestJson<DemoStateResponse>("/api/v1/demo/reset", {
    method: "POST",
    headers: { "X-Demo-Session": sessionId },
    body: JSON.stringify({ session_id: sessionId, seed }),
  });
}

export function startOptimizationCycle(
  sessionId: string,
  focusProductSku?: string
): Promise<{ job_id: string; status: string; current_step: string }> {
  return requestJson("/api/v1/cycles/run", {
    method: "POST",
    headers: { "X-Demo-Session": sessionId },
    body: JSON.stringify({
      session_id: sessionId,
      focus_product_sku: focusProductSku || null,
    }),
  });
}

export function fetchJobStatus(jobId: string, sessionId?: string): Promise<OptimizationJob> {
  return requestJson<OptimizationJob>(`/api/v1/jobs/${encodeURIComponent(jobId)}`, {
    headers: sessionId ? { "X-Demo-Session": sessionId } : undefined,
  });
}

export function decideOnProposal(
  proposalId: string,
  decision: "approve" | "reject",
  expectedVersion?: number,
  visitorsPerArm = 500,
  sessionId?: string
): Promise<{
  idempotent_replay: boolean;
  proposal: Proposal;
  action: StorefrontAction | null;
  experiment: ExperimentRun | null;
  state: DemoStateResponse;
}> {
  return requestJson(`/api/v1/proposals/${encodeURIComponent(proposalId)}/decide`, {
    method: "POST",
    headers: sessionId ? { "X-Demo-Session": sessionId } : undefined,
    body: JSON.stringify({
      decision,
      visitors_per_arm: visitorsPerArm,
      expected_version: expectedVersion ?? null,
      idempotency_key: `apply_${proposalId}`,
    }),
  });
}

export function rollbackAction(actionId: string, sessionId?: string): Promise<{
  action_id: string;
  restored_from_version: number;
  before_version: number;
  after_version: number;
  audit_event_id: string;
  state: DemoStateResponse;
}> {
  return requestJson(`/api/v1/actions/${encodeURIComponent(actionId)}/rollback`, {
    method: "POST",
    headers: sessionId ? { "X-Demo-Session": sessionId } : undefined,
  });
}

export function triggerDemoFailureCase(
  sessionId: string,
  scenario: "forbidden_price" | "stale_version"
): Promise<FailureCaseResult> {
  return requestJson<FailureCaseResult>("/api/v1/demo/failure-case", {
    method: "POST",
    headers: { "X-Demo-Session": sessionId },
    body: JSON.stringify({ session_id: sessionId, scenario }),
  });
}

export function fetchCoreBenchmark(): Promise<CoreBenchmarkArtifact> {
  return requestJson<CoreBenchmarkArtifact>("/api/v1/benchmarks");
}
