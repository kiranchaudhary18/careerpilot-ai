"""Deterministic offline evaluation runner for CareerPilot AI Career Roadmap Engine.

Usage (from backend/):
  python -m app.ai.roadmap.evaluation.roadmap_evaluation_runner --mode offline
"""

import argparse
import json
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from app.ai.roadmap.planner import (
    build_weekly_schedule,
    compute_deterministic_progress,
    estimate_realistic_timeline,
    validate_resource_url,
)
from app.ai.roadmap.resources import get_verified_official_resources

DATASET_PATH = Path(__file__).resolve().parent / "roadmap_dataset.json"


@dataclass
class RoadmapEvalReport:
    mode: str
    total_cases: int
    passed_cases: int
    failed_cases: int
    timeline_feasibility_accuracy: float
    url_validation_accuracy: float
    schedule_constraint_accuracy: float
    progress_calculation_accuracy: float


def run_roadmap_evaluation(mode: str = "offline") -> RoadmapEvalReport:
    if mode != "offline":
        from app.ai.config import get_ai_config

        if not get_ai_config().is_configured:
            raise RuntimeError(
                "Live roadmap evaluation requires GEMINI_API_KEY in backend/.env. "
                "Use --mode offline for deterministic evaluation without API credits."
            )
        raise RuntimeError(
            "Live roadmap evaluation is opt-in and requires live Gemini execution."
        )

    data = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    cases = data["cases"]

    passed = 0
    tl_total = tl_ok = 0
    url_total = url_ok = 0
    sch_total = sch_ok = 0
    pr_total = pr_ok = 0

    for case in cases:
        ctype = case["type"]
        ok = False
        if ctype == "timeline":
            tl_total += 1
            weeks, _ = estimate_realistic_timeline(case["total_hours"], case["weekly_hours"])
            ok = weeks == case["expected_weeks"]
            tl_ok += int(ok)
        elif ctype == "url_validation":
            url_total += 1
            ok = validate_resource_url(case["url"]) == case["expected_valid"]
            url_ok += int(ok)
        elif ctype == "schedule_cap":
            sch_total += 1
            slots = build_weekly_schedule(
                case["tasks"],
                weekly_hours=case["weekly_hours"],
                start_date=date.fromisoformat(case["start_date"]),
                rest_weekdays=set(case["rest_weekdays"]),
            )
            by_week: dict[tuple[int, int], float] = {}
            rest_clean = True
            for s in slots:
                d = s["scheduled_date"]
                if d.weekday() in case["rest_weekdays"]:
                    rest_clean = rest_clean and s["is_rest_day"] and s["planned_hours"] == 0.0
                wk = d.isocalendar()[:2]
                by_week[wk] = round(by_week.get(wk, 0.0) + s["planned_hours"], 2)
            ok = rest_clean and all(hrs <= case["weekly_hours"] + 1e-6 for hrs in by_week.values())
            sch_ok += int(ok)
        elif ctype == "schedule_skip_completed":
            sch_total += 1
            slots = build_weekly_schedule(
                case["tasks"],
                weekly_hours=case["weekly_hours"],
                start_date=date.fromisoformat(case["start_date"]),
            )
            scheduled_ids = {s["task_id"] for s in slots if s["task_id"]}
            ok = "t-done" not in scheduled_ids and "t-todo" in scheduled_ids
            sch_ok += int(ok)
        elif ctype == "schedule_overdue":
            sch_total += 1
            slots = build_weekly_schedule(
                case["tasks"],
                weekly_hours=case["weekly_hours"],
                start_date=date.fromisoformat(case["start_date"]),
                today=date.fromisoformat(case["today"]),
            )
            ok = any(s["status"] == "overdue" for s in slots if not s["is_rest_day"])
            sch_ok += int(ok)
        elif ctype == "progress_math":
            pr_total += 1
            metrics = compute_deterministic_progress(
                phases=case["phases"],
                tasks=case["tasks"],
                weekly_hours_budget=case["weekly_hours_budget"],
            )
            ok = (
                metrics["overall_completion_percentage"] == case["expected_pct"]
                and metrics["total_actual_hours_spent"] == case["expected_actual_hours"]
            )
            pr_ok += int(ok)
        elif ctype == "target_date":
            pr_total += 1
            metrics = compute_deterministic_progress(
                phases=case["phases"],
                tasks=case["tasks"],
                weekly_hours_budget=case["weekly_hours_budget"],
                target_completion_date=date.fromisoformat(case["target_completion_date"]),
                today=date.fromisoformat(case["today"]),
            )
            ok = metrics["on_track_for_target_date"] == case["expected_on_track"]
            pr_ok += int(ok)
        elif ctype == "official_resources":
            url_total += 1
            items = get_verified_official_resources(case["skills"])
            ok = len(items) >= case["min_count"] and all(
                r.is_verified and validate_resource_url(r.url) for r in items
            )
            url_ok += int(ok)

        passed += int(ok)

    total = len(cases)
    return RoadmapEvalReport(
        mode=mode,
        total_cases=total,
        passed_cases=passed,
        failed_cases=total - passed,
        timeline_feasibility_accuracy=round((tl_ok / max(1, tl_total)) * 100, 2),
        url_validation_accuracy=round((url_ok / max(1, url_total)) * 100, 2),
        schedule_constraint_accuracy=round((sch_ok / max(1, sch_total)) * 100, 2),
        progress_calculation_accuracy=round((pr_ok / max(1, pr_total)) * 100, 2),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="CareerPilot AI Roadmap Evaluator")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    args = parser.parse_args()
    report = run_roadmap_evaluation(mode=args.mode)
    print(json.dumps(asdict(report), indent=2))


if __name__ == "__main__":
    main()
