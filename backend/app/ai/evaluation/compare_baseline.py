"""CLI regression comparator: `python -m app.ai.evaluation.compare_baseline`."""

import argparse
import json
from pathlib import Path

from app.ai.evaluation.evaluators import (
    DEFAULT_BASELINE_PATH,
    compare_against_baseline,
    run_all_evaluations,
)
from app.ai.evaluation.schemas import UnifiedEvalReport


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare current offline evaluation against baseline")
    parser.add_argument("--baseline", type=str, default=str(DEFAULT_BASELINE_PATH))
    parser.add_argument("--threshold", type=float, default=0.01)
    args = parser.parse_args()

    base_path = Path(args.baseline)
    if not base_path.exists():
        raise SystemExit(
            f"Baseline file not found at {base_path}. Run `python -m app.ai.evaluation.run_all --mode offline --save-baseline` first."
        )
    baseline = UnifiedEvalReport.model_validate_json(base_path.read_text(encoding="utf-8"))
    current = run_all_evaluations(mode="offline")
    regressions = compare_against_baseline(current, baseline, drop_threshold=args.threshold)
    print(
        json.dumps(
            {
                "overall_passed": current.overall_passed and not regressions,
                "regression_count": len(regressions),
                "regressions": [r.model_dump() for r in regressions],
            },
            indent=2,
        )
    )
    if regressions or not current.overall_passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
