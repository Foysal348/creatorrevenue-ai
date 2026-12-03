"""Typed state passed across LangGraph orchestration nodes."""

from typing import Any, TypedDict


class OptimizationGraphState(TypedDict, total=False):
    session_id: str
    job_id: str
    seed: int
    focus_sku: str | None
    products: list[dict[str, Any]]
    telemetry_snapshot: dict[str, Any]
    bandit_arms: list[dict[str, Any]]
    bandit_arms_by_sku: dict[str, list[dict[str, Any]]]
    observed_history: dict[str, list[dict[str, Any]]]
    diagnosis: dict[str, Any]
    proposal: dict[str, Any]
    verification: dict[str, Any]
    excluded_arms: list[str]
    revision_count: int
    max_revisions: int
    traces: list[dict[str, Any]]
    llm_metadata: dict[str, Any]
    llm_nodes: dict[str, Any]
    final_status: str
