export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  database: {
    dialect: string;
    connected: boolean;
    latency_ms: number;
  };
  llm: {
    provider: string;
    primary_model: string;
    fallback_model: string;
    api_key_configured: boolean;
  };
  job_execution_mode: string;
}

export interface StorefrontProduct {
  id: string;
  sku: string;
  name: string;
  category: string;
  baseline_price_cents: number;
  current_price_cents: number;
  cost_cents: number;
  min_price_cents: number;
  max_price_cents: number;
  superlink_rank: number;
  visitors: number;
  bot_clicks: number;
  organic_visitors: number;
  conversions: number;
  organic_cvr_pct: number;
  gross_cents: number;
  elasticity_prior: number;
  is_simulated: boolean;
}

export interface StorefrontVersion {
  id: string;
  session_id: string;
  version: number;
  snapshot_json: Array<{
    sku: string;
    name: string;
    baseline_price_cents: number;
    current_price_cents: number;
    cost_cents: number;
    superlink_rank: number;
  }>;
  reason: string;
  created_at: string | null;
}

export interface StorefrontAction {
  action_id: string;
  session_id: string;
  proposal_id: string | null;
  idempotency_key: string;
  action_type: string;
  before_version: number;
  after_version: number;
  receipt_json: Record<string, unknown>;
  status: "applied" | "rolled_back";
  created_at: string | null;
}

export interface AuditEvent {
  id: string;
  session_id: string;
  job_id: string | null;
  event_type: string;
  payload_json: Record<string, unknown>;
  created_at: string | null;
}

export interface BanditArm {
  arm_id: string;
  sku?: string | null;
  base_arm_id?: string;
  label: string;
  action_type: string;
  price_multiplier: number;
  alpha: number;
  beta: number;
  posterior_mean: number;
  pulls: number;
  total_reward: number;
}

export interface Proposal {
  proposal_id: string;
  job_id: string;
  session_id: string;
  expected_version: number;
  target_sku: string;
  target_product_name: string;
  target_segment: string;
  action_type: string;
  arm_id: string;
  current_price_cents: number;
  proposed_price_cents: number;
  price_delta_pct: number;
  projected_rpv_lift_pct: number;
  projected_net_payout_delta_cents: number;
  confidence: number;
  rationale: string;
  guardrail_checks: Record<string, boolean>;
  revision_count: number;
  status: "awaiting_approval" | "approved" | "rejected" | "rejected_by_guardrail";
  is_simulated: boolean;
  created_at: string | null;
  decided_at: string | null;
}

export interface ExperimentRun {
  experiment_id: string;
  proposal_id: string;
  session_id: string;
  arm_id: string;
  visitors_per_arm: number;
  control_conversions: number;
  treatment_conversions: number;
  control_gross_cents: number;
  treatment_gross_cents: number;
  zyrelyx_fee_cents: number;
  creator_net_payout_cents: number;
  refund_cents: number;
  variable_cost_cents: number;
  net_contribution_cents: number;
  rpv_lift_pct: number;
  p_value: number;
  winner: string;
  bandit_reward: number;
  is_simulated: boolean;
  created_at: string | null;
}

export interface PricingCandidate {
  arm_id: string;
  label: string;
  action_type: string;
  proposed_price_cents: number;
  price_delta_pct: number;
  expected_rpv_lift_pct: number;
  ucb_score: number;
  thompson_sample: number;
  combined_score: number;
  selected: boolean;
}

export interface AgentTrace {
  sequence: number;
  agent_name: string;
  status: string;
  summary: string;
  payload: Record<string, unknown>;
  duration_ms: number;
  created_at: string | null;
}

export interface OptimizationJob {
  job_id: string;
  session_id: string;
  status: "queued" | "running" | "awaiting_approval" | "completed" | "rejected_by_guardrail" | "failed";
  current_step: string;
  focus_product_sku: string | null;
  error_message: string | null;
  llm_metadata: {
    provider?: string;
    model?: string;
    fallback_used?: boolean;
    cached?: boolean;
    reason?: string;
    calls_used?: number;
    max_calls?: number;
  };
  result_summary: Record<string, unknown>;
  is_simulated: boolean;
  created_at: string | null;
  updated_at: string | null;
  traces: AgentTrace[];
  proposal: Proposal | null;
}

export interface DemoStateResponse {
  session_id: string;
  current_version: number;
  is_simulated: boolean;
  simulation_notice: string;
  creator_profile: {
    handle: string;
    superlink_url: string;
    zyrelyx_platform_fee_rate: number;
    zyrelyx_payout_hold_days: number;
    current_version: number;
    cycle_count: number;
    seed: number;
  };
  kpis: {
    gross_cents: number;
    zyrelyx_platform_fee_cents: number;
    creator_net_payout_cents: number;
    protected_hold_cents: number;
    total_raw_visitors: number;
    bot_clicks_filtered: number;
    bot_traffic_pct: number;
    organic_visitors: number;
    total_conversions: number;
    organic_conversion_rate_pct: number;
    net_rpv_cents: number;
  };
  segments: Array<{
    segment: string;
    organic_visitors: number;
    conversions: number;
    conversion_rate_pct: number;
    price_sensitivity: number;
  }>;
  funnel: Array<{
    stage: string;
    short_stage: string;
    count: number;
  }>;
  profit_per_round: Array<{
    round_label: string;
    net_profit_cents: number;
    net_profit_per_visitor_cents: number;
    source: "baseline" | "experiment";
  }>;
  products: StorefrontProduct[];
  storefront_versions: StorefrontVersion[];
  actions: StorefrontAction[];
  audit_events: AuditEvent[];
  bandit_arms: BanditArm[];
  proposals: Proposal[];
  experiments: ExperimentRun[];
  recent_jobs: OptimizationJob[];
}

export interface ScenarioAggregateMetrics {
  mean_ncpv_cents: number;
  median_ncpv_cents: number;
  mean_delta_vs_e01_cents: number;
  paired_95_bootstrap_ci_vs_e01_cents: [number, number];
  paired_95_bootstrap_ci_vs_e04_cents?: [number, number];
  paired_95_bootstrap_ci_vs_e06_cents?: [number, number];
  mean_regret_cents: number;
  applied_policy_violation_rate: number;
  mean_price_changes_per_run: number;
  mean_abs_price_change_pct: number;
  mean_risky_changes_per_run: number;
  mean_risky_change_rate: number;
  mean_risky_round_rate: number;
}

export interface ExperimentAggregate extends ScenarioAggregateMetrics {
  n_runs: number;
  mean_gmv_cents: number;
  mean_conversion_rate: number;
  by_scenario: Record<string, ScenarioAggregateMetrics>;
}

export interface FailureCaseResult {
  session_id: string;
  scenario: "forbidden_price" | "stale_version";
  outcome: string;
  http_equivalent: number;
  target_sku?: string;
  current_price_cents?: number;
  attempted_price_cents?: number;
  expected_version?: number;
  current_version?: number;
  checks: Record<string, boolean>;
  feedback: string;
  audit_event_id: string;
  state: DemoStateResponse;
}

export interface LearningCurvePoint {
  round: number;
  E01_cents: number;
  E02_cents?: number;
  E03_cents?: number;
  E04_cents: number;
  E05_cents: number;
  E06_cents: number;
}

export interface CoreBenchmarkArtifact {
  label: string;
  is_simulated: boolean;
  data_source: string;
  disclaimer: string;
  profile: string;
  products: string[];
  timestamp_utc: string;
  commit_sha: string;
  python_version: string;
  config: {
    experiments: string[];
    shared_bandit_hyperparameters: {
      alpha_ucb: number;
      prior_alpha: number;
      prior_beta: number;
      arm_multipliers: number[];
    };
    scenarios: Record<
      string,
      {
        visits_per_round: number;
        rounds_per_run: number;
        elasticity_multiplier: number;
        bot_noise_multiplier: number;
      }
    >;
    dev_seeds: number[];
    held_out_seeds: number[];
    llm_mode: string;
  };
  aggregates: {
    dev: Record<string, ExperimentAggregate>;
    held_out: Record<string, ExperimentAggregate>;
  };
  learning_curves?: {
    dev: Record<string, LearningCurvePoint[]>;
    held_out: Record<string, LearningCurvePoint[]>;
  };
}
