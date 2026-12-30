"""Deterministic difficulty adaptation, follow-up gating, and transparent report scoring."""

from app.ai.interview.schemas import InterviewLevel, QuestionDifficulty

_DIFF_ORDER: list[QuestionDifficulty] = ["easy", "medium", "hard"]


def initial_difficulty_for_level(level: InterviewLevel) -> QuestionDifficulty:
    """Map selected interview level to opening question difficulty."""
    return {
        "beginner": "easy",
        "intermediate": "medium",
        "advanced": "hard",
    }[level]


def adapt_difficulty(current: QuestionDifficulty, last_score: float) -> QuestionDifficulty:
    """Adapt next question difficulty based on candidate score (0-10)."""
    idx = _DIFF_ORDER.index(current)
    if last_score >= 8.0 and idx < len(_DIFF_ORDER) - 1:
        return _DIFF_ORDER[idx + 1]
    if last_score < 5.0 and idx > 0:
        return _DIFF_ORDER[idx - 1]
    return current


def should_ask_follow_up(
    *,
    last_score: float,
    current_follow_up_depth: int,
    max_follow_up_depth: int,
    missing_points: list[str],
    incorrect_concepts: list[str],
    last_category: str = "",
) -> tuple[bool, str]:
    """Deterministically decide whether to ask an adaptive follow-up within depth limits."""
    if current_follow_up_depth >= max_follow_up_depth:
        return False, "max_follow_up_depth_reached"
    if incorrect_concepts:
        return True, "clarify_incorrect_concept"
    if last_score < 7.0 and missing_points:
        return True, "probe_missing_points"
    if last_category == "project" and current_follow_up_depth == 0:
        return True, "deepen_project_architecture"
    return False, "advance_new_topic"


def _avg(values: list[float], fallback: float = 0.0) -> float:
    return round(sum(values) / len(values), 2) if values else fallback


def compute_deterministic_report_scores(answered_records: list[dict]) -> dict[str, float]:
    """Calculate transparent 0-100 category scores strictly from recorded evaluations.

    Weights for overall_score:
      - technical_knowledge_score: 40%
      - problem_solving_score: 25%
      - communication_score: 20%
      - project_explanation_score: 15%
    """
    if not answered_records:
        return {
            "overall_score": 0.0,
            "technical_knowledge_score": 0.0,
            "problem_solving_score": 0.0,
            "communication_score": 0.0,
            "project_explanation_score": 0.0,
        }

    tech_acc_vals = [float(r["evaluation"].get("technical_accuracy", r["score"])) * 10.0 for r in answered_records]
    comm_vals = [float(r["evaluation"].get("communication_quality", r["score"])) * 10.0 for r in answered_records]
    prob_vals = [
        float(r["score"]) * 10.0
        for r in answered_records
        if r.get("category") in {"dsa", "coding", "system_design", "technical", "ai_ml"}
    ]
    proj_vals = [
        float(r["score"]) * 10.0
        for r in answered_records
        if r.get("category") == "project"
    ]

    overall_avg = _avg([float(r["score"]) * 10.0 for r in answered_records])
    tech_score = _avg(tech_acc_vals, fallback=overall_avg)
    prob_score = _avg(prob_vals, fallback=overall_avg)
    comm_score = _avg(comm_vals, fallback=overall_avg)
    proj_score = _avg(proj_vals, fallback=overall_avg)

    overall = round(
        (0.40 * tech_score)
        + (0.25 * prob_score)
        + (0.20 * comm_score)
        + (0.15 * proj_score),
        2,
    )
    return {
        "overall_score": max(0.0, min(100.0, overall)),
        "technical_knowledge_score": max(0.0, min(100.0, tech_score)),
        "problem_solving_score": max(0.0, min(100.0, prob_score)),
        "communication_score": max(0.0, min(100.0, comm_score)),
        "project_explanation_score": max(0.0, min(100.0, proj_score)),
    }
