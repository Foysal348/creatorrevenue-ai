"""CLI runner generating §10 / 02b #11-12 SIMULATION benchmark artifact."""

from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ml.benchmark_suite import run_core_benchmark_suite  # noqa: E402


def main() -> None:
    out_file = REPO_ROOT / "benchmarks" / "results" / "core_benchmark_latest.json"
    artifact = run_core_benchmark_suite(output_path=out_file)
    held = artifact["aggregates"]["held_out"]
    print(f"SIMULATION benchmark complete -> {out_file}")
    print(f"Total runs: {len(artifact['runs'])} (dev 1-5 + held-out 101-120 across 3 scenarios)")
    for exp_id in ("E01", "E04", "E05", "E06"):
        row = held[exp_id]
        print(
            f"  {exp_id} [held_out]: mean_ncpv={row['mean_ncpv_cents']:.2f}c "
            f"delta_vs_E01={row['mean_delta_vs_e01_cents']:+.2f}c "
            f"95%_CI={row['paired_95_bootstrap_ci_vs_e01_cents']} "
            f"violations={row['applied_policy_violation_rate']}"
        )


if __name__ == "__main__":
    main()
