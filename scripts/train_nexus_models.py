"""Train and Benchmark All 8 NEXUS ML Engines & Save Versioned Artifacts."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.seed import seed_database
from ml_engine.service import ml_engine_service


def main() -> None:
    seed_database()
    summary = ml_engine_service.train_and_benchmark_all(register_in_db=True)
    print("\n=== NEXUS FORECAST LEADERBOARD (Midnight Day-Ahead) ===")
    for row in summary["forecast_leaderboard"]:
        print(row)
    print("\n=== CQR INTERVAL SUMMARY ===")
    print(summary["cqr_summary"])
    print("\n=== NEXUS SENTINEL EVALUATION ===")
    print(json.dumps(summary["sentinel_evaluation"], indent=2))
    print("\n=== BDG2 HONEST SCALE-AWARE DAY-AHEAD ===")
    print(json.dumps(summary["bdg2_honest_day_ahead"]["results"], indent=2))


if __name__ == "__main__":
    main()
