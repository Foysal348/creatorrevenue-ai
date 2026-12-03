"""CLI runner generating the reproducible E01..E06 SIMULATION benchmark artifact."""

from pathlib import Path
import shutil
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ml.benchmark_suite import run_core_benchmark_suite  # noqa: E402


def main() -> None:
    out_file = REPO_ROOT / "benchmarks" / "results" / "core_benchmark_latest.json"
    artifact = run_core_benchmark_suite(output_path=out_file)
    bundled_copy = BACKEND_DIR / "app" / "data" / "core_benchmark_latest.json"
    bundled_copy.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(out_file, bundled_copy)
    held = artifact["aggregates"]["held_out"]
    print(f"SIMULATION benchmark complete -> {out_file} (synced -> {bundled_copy})")
    print(f"Total runs: {len(artifact['runs'])} (dev 1-5 + held-out 101-120 across 3 scenarios)")
    for exp_id in ("E01", "E02", "E03", "E04", "E05", "E06"):
        row = held[exp_id]
        ld = row["by_scenario"]["low-data"]
        print(
            f"  {exp_id} [held_out]: mean_ncpv={row['mean_ncpv_cents']:.2f}c "
            f"delta={row['mean_delta_vs_e01_cents']:+.2f}c "
            f"changes/run={row['mean_price_changes_per_run']:.2f} "
            f"mean_|pct|={row['mean_abs_price_change_pct']:.2f}% "
            f"risky_rate={row['mean_risky_change_rate']:.4f} "
            f"| low-data: changes={ld['mean_price_changes_per_run']:.2f} "
            f"risky_rate={ld['mean_risky_change_rate']:.4f} "
            f"risky_round_rate={ld['mean_risky_round_rate']:.4f}"
        )


if __name__ == "__main__":
    main()
