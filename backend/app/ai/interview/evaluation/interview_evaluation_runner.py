"""Deterministic offline evaluation runner for the AI Interview & Mock Interview Agent.

Usage (from backend/):
  python -m app.ai.interview.evaluation.interview_evaluation_runner --mode offline
"""

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

from app.ai.interview.coding_safety import analyze_code_statically
from app.ai.interview.difficulty import (
    adapt_difficulty,
    compute_deterministic_report_scores,
    initial_difficulty_for_level,
    should_ask_follow_up,
)

DATASET_PATH = Path(__file__).resolve().parent / "interview_dataset.json"


@dataclass
class InterviewEvalReport:
    mode: str
    total_cases: int
    passed_cases: int
    failed_cases: int
    difficulty_adaptation_accuracy: float
    follow_up_policy_accuracy: float
    coding_safety_accuracy: float
    report_scoring_accuracy: float


def run_interview_evaluation(mode: str = "offline") -> InterviewEvalReport:
    if mode != "offline":
        from app.ai.config import get_ai_config

        if not get_ai_config().is_configured:
            raise RuntimeError(
                "Live interview evaluation requires GEMINI_API_KEY in backend/.env. "
                "Use --mode offline for deterministic evaluation without API credits."
            )
        raise RuntimeError(
            "Live interview evaluation is opt-in and requires live Gemini execution."
        )

    data = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    cases = data["cases"]

    passed = 0
    diff_total = diff_ok = 0
    fu_total = fu_ok = 0
    code_total = code_ok = 0
    rep_total = rep_ok = 0

    for case in cases:
        ctype = case["type"]
        ok = False
        if ctype == "initial_difficulty":
            diff_total += 1
            ok = initial_difficulty_for_level(case["level"]) == case["expected_difficulty"]
            diff_ok += int(ok)
        elif ctype == "difficulty_adaptation":
            diff_total += 1
            ok = adapt_difficulty(case["current"], case["score"]) == case["expected"]
            diff_ok += int(ok)
        elif ctype == "follow_up_decision":
            fu_total += 1
            got_fu, got_reason = should_ask_follow_up(
                last_score=case["last_score"],
                current_follow_up_depth=case["depth"],
                max_follow_up_depth=case["max_depth"],
                missing_points=case["missing_points"],
                incorrect_concepts=case["incorrect_concepts"],
                last_category=case["category"],
            )
            ok = got_fu == case["expected_follow_up"] and got_reason == case["expected_reason"]
            fu_ok += int(ok)
        elif ctype == "coding_static_check":
            code_total += 1
            res = analyze_code_statically(case["code"], language=case["language"])
            has_unsafe = len(res.unsafe_patterns_detected) > 0
            ok = (
                res.executed is False
                and res.syntax_valid == case["expected_syntax_valid"]
                and has_unsafe == case["expect_unsafe"]
            )
            code_ok += int(ok)
        elif ctype == "report_scoring":
            rep_total += 1
            scores = compute_deterministic_report_scores(case["answered_records"])
            ok = abs(scores["overall_score"] - case["expected_overall_score"]) < 1e-6
            rep_ok += int(ok)

        passed += int(ok)

    total = len(cases)
    return InterviewEvalReport(
        mode=mode,
        total_cases=total,
        passed_cases=passed,
        failed_cases=total - passed,
        difficulty_adaptation_accuracy=round((diff_ok / max(1, diff_total)) * 100, 2),
        follow_up_policy_accuracy=round((fu_ok / max(1, fu_total)) * 100, 2),
        coding_safety_accuracy=round((code_ok / max(1, code_total)) * 100, 2),
        report_scoring_accuracy=round((rep_ok / max(1, rep_total)) * 100, 2),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="CareerPilot AI Interview Evaluator")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    args = parser.parse_args()
    report = run_interview_evaluation(mode=args.mode)
    print(json.dumps(asdict(report), indent=2))


if __name__ == "__main__":
    main()
