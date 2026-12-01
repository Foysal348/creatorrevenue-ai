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
  baseline_price: number;
  current_price: number;
  superlink_rank: number;
  visitors: number;
  bot_clicks: number;
  organic_visitors: number;
  conversions: number;
  organic_cvr_pct: number;
  gross_revenue: number;
  elasticity_prior: number;
  is_simulated: boolean;
}

export interface BanditArm {
  arm_id: string;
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
  target_sku: string;
  target_product_name: string;
  target_segment: string;
  action_type: string;
  arm_id: string;
  current_price: number;
  proposed_price: number;
  price_delta_pct: number;
  projected_rpv_lift_pct: number;
  projected_net_payout_delta: number;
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
  control_gross_revenue: number;
  treatment_gross_revenue: number;
  zyrelyx_fee_amount: number;
  creator_net_payout: number;
  rpv_lift_pct: number;
  p_value: number;
  winner: string;
  bandit_reward: number;
  is_simulated: boolean;
  created_at: string | null;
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
  is_simulated: boolean;
  simulation_notice: string;
  creator_profile: {
    handle: string;
    superlink_url: string;
    zyrelyx_platform_fee_rate: number;
    zyrelyx_payout_hold_days: number;
    cycle_count: number;
    seed: number;
  };
  kpis: {
    gross_revenue: number;
    zyrelyx_platform_fee: number;
    creator_net_payout: number;
    protected_hold_amount: number;
    total_raw_visitors: number;
    bot_clicks_filtered: number;
    bot_traffic_pct: number;
    organic_visitors: number;
    total_conversions: number;
    organic_conversion_rate_pct: number;
    net_rpv: number;
  };
  segments: Array<{
    segment: string;
    organic_visitors: number;
    conversions: number;
    conversion_rate_pct: number;
    price_sensitivity: number;
  }>;
  products: StorefrontProduct[];
  bandit_arms: BanditArm[];
  proposals: Proposal[];
  experiments: ExperimentRun[];
  recent_jobs: OptimizationJob[];
}

export interface BenchmarkSeriesPoint {
  round: number;
  sku: string;
  selected_arm: string;
  static_baseline_net: number;
  rule_heuristic_net: number;
  creatorrevenue_ai_net: number;
}

export interface BenchmarkResponse {
  is_simulated: boolean;
  simulation_label: string;
  seed: number;
  rounds: number;
  visitors_per_round: number;
  cached?: boolean;
  summary: {
    static_baseline_total_net: number;
    rule_heuristic_total_net: number;
    creatorrevenue_ai_total_net: number;
    lift_vs_static_pct: number;
    lift_vs_heuristic_pct: number;
  };
  series: BenchmarkSeriesPoint[];
}
