"""Modular AI Career Mentor & Personalized Growth Intelligence Engine."""

from app.ai.intelligence.engine import generate_weekly_review_narrative
from app.ai.intelligence.path_comparator import compare_two_career_paths
from app.ai.intelligence.proactive_rules import detect_proactive_recommendations
from app.ai.intelligence.readiness import compute_career_readiness

__all__ = [
    "compute_career_readiness",
    "compare_two_career_paths",
    "detect_proactive_recommendations",
    "generate_weekly_review_narrative",
]
