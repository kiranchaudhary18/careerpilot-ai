"""CLI runner for centralized evaluations: `python -m app.ai.evaluation.run_all --mode offline`."""

import argparse
from pathlib import Path

from app.ai.evaluation.evaluators import DEFAULT_BASELINE_PATH, run_all_evaluations


def main() -> None:
    parser = argparse.ArgumentParser(description="CareerPilot AI Unified Evaluation Runner")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    parser.add_argument("--save-baseline", action="store_true")
    parser.add_argument("--output", type=str, default="")
    args = parser.parse_args()

    report = run_all_evaluations(mode=args.mode)
    payload = report.model_dump_json(indent=2)
    if args.save_baseline:
        DEFAULT_BASELINE_PATH.write_text(payload, encoding="utf-8")
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload, encoding="utf-8")
    print(payload)
    if not report.overall_passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
