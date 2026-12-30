"""Deterministic offline evaluation runner for Career Intelligence & Mentor Agent.

Usage (from backend/):
  python -m app.ai.intelligence.evaluation.intelligence_evaluation_runner --mode offline
"""

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

from app.ai.intelligence.path_comparator import compare_two_career_paths
from app.ai.intelligence.proactive_rules import detect_proactive_recommendations
from app.ai.intelligence.readiness import compute_career_readiness

DATASET_PATH = Path(__file__).resolve().parent / "intelligence_dataset.json"


@dataclass
class IntelligenceEvalReport:
    mode: str
    total_cases: int
    passed_cases: int
    failed_cases: int
    readiness_accuracy: float
    path_comparison_accuracy: float
    proactive_rules_accuracy: float


def run_intelligence_evaluation(mode: str = "offline") -> IntelligenceEvalReport:
    if mode != "offline":
        from app.ai.config import get_ai_config

        if not get_ai_config().is_configured:
            raise RuntimeError(
                "Live career intelligence evaluation requires GEMINI_API_KEY in backend/.env. "
                "Use --mode offline for deterministic evaluation without API credits."
            )
        raise RuntimeError(
            "Live career intelligence evaluation is opt-in and requires live Gemini execution."
        )

    data = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    cases = data["cases"]

    passed = 0
    r_tot = r_ok = 0
    c_tot = c_ok = 0
    p_tot = p_ok = 0

    for case in cases:
        ctype = case["type"]
        ok = False
        if ctype == "readiness_range":
            r_tot += 1
            res = compute_career_readiness(
                target_role=case["target_role"],
                required_skills=case["required_skills"],
                preferred_skills=case["preferred_skills"],
                demonstrated_skills=case["demonstrated_skills"],
                resume_score=case["resume_score"],
                projects=case["projects"],
                interview_avg_score=case["interview_avg_score"],
                experience_years=case["experience_years"],
                required_experience_min=case["required_experience_min"],
            )
            ok = case["min_score"] <= res.overall_readiness_score <= case["max_score"]
            r_ok += int(ok)
        elif ctype == "readiness_notes":
            r_tot += 1
            res = compute_career_readiness(
                target_role=case["target_role"],
                required_skills=case["required_skills"],
                preferred_skills=case["preferred_skills"],
                demonstrated_skills=case["demonstrated_skills"],
                resume_score=case["resume_score"],
                projects=case["projects"],
                interview_avg_score=case["interview_avg_score"],
            )
            ok = len(res.evidence_notes) >= case["expect_notes_count_min"]
            r_ok += int(ok)
        elif ctype == "readiness_disclaimer":
            r_tot += 1
            res = compute_career_readiness(
                target_role=case["target_role"],
                required_skills=[], preferred_skills=[], demonstrated_skills=[],
                resume_score=None, projects=[], interview_avg_score=None,
            )
            ok = "do not guarantee" in res.disclaimer.lower()
            r_ok += int(ok)
        elif ctype == "path_comparison":
            c_tot += 1
            cmp_res = compare_two_career_paths(
                path_a_name=case["path_a_name"],
                path_a_skills=case["path_a_skills"],
                path_a_job_count=case["path_a_job_count"],
                path_b_name=case["path_b_name"],
                path_b_skills=case["path_b_skills"],
                path_b_job_count=case["path_b_job_count"],
                user_skills=case["user_skills"],
                projects=case["projects"],
            )
            ok = (
                cmp_res.path_a.path_name == case["expected_winner"]
                and cmp_res.path_a.skill_alignment_percentage > cmp_res.path_b.skill_alignment_percentage
                and (not case["expect_b_limitation"] or len(cmp_res.path_b.data_limitations) > 0)
            )
            c_ok += int(ok)
        elif ctype == "path_comparison_tie":
            c_tot += 1
            cmp_res = compare_two_career_paths(
                path_a_name=case["path_a_name"], path_a_skills=case["path_a_skills"], path_a_job_count=1,
                path_b_name=case["path_b_name"], path_b_skills=case["path_b_skills"], path_b_job_count=1,
                user_skills=case["user_skills"], projects=[],
            )
            ok = "equal current skill alignment" in cmp_res.comparison_summary.lower()
            c_ok += int(ok)
        elif ctype in {"proactive_rule", "proactive_absent", "proactive_empty", "proactive_dedup"}:
            p_tot += 1
            inp = case["input"]
            recs = detect_proactive_recommendations(
                has_resume=inp["has_resume"],
                has_resume_analysis=inp["has_resume_analysis"],
                demonstrated_skills=inp["demonstrated_skills"],
                target_job_gaps=[tuple(x) for x in inp["target_job_gaps"]],
                interview_weak_areas=inp["interview_weak_areas"],
                overdue_task_titles=inp["overdue_task_titles"],
                completed_phase_titles=inp["completed_phase_titles"],
                high_match_jobs=[tuple(x) for x in inp["high_match_jobs"]],
            )
            keys = [r.dedup_key for r in recs]
            if ctype == "proactive_rule":
                ok = case["expect_key"] in keys
            elif ctype == "proactive_absent":
                ok = case["forbid_key"] not in keys
            elif ctype == "proactive_empty":
                ok = len(keys) == 0
            else:
                ok = len(keys) == len(set(keys)) and len(keys) >= 4
            p_ok += int(ok)

        passed += int(ok)

    total = len(cases)
    return IntelligenceEvalReport(
        mode=mode,
        total_cases=total,
        passed_cases=passed,
        failed_cases=total - passed,
        readiness_accuracy=round((r_ok / max(1, r_tot)) * 100, 2),
        path_comparison_accuracy=round((c_ok / max(1, c_tot)) * 100, 2),
        proactive_rules_accuracy=round((p_ok / max(1, p_tot)) * 100, 2),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="CareerPilot AI Intelligence Evaluator")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    args = parser.parse_args()
    report = run_intelligence_evaluation(mode=args.mode)
    print(json.dumps(asdict(report), indent=2))


if __name__ == "__main__":
    main()
