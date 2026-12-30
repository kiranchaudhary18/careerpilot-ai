"""Modular AI Career Roadmap, Learning Planner, Resource Validation, and Progress Engine."""

from app.ai.roadmap.engine import (
    analyze_career_progress,
    generate_personalized_roadmap,
    recommend_career_projects,
)
from app.ai.roadmap.planner import (
    build_weekly_schedule,
    compute_deterministic_progress,
    estimate_realistic_timeline,
    validate_resource_url,
)
from app.ai.roadmap.resources import get_verified_official_resources

__all__ = [
    "generate_personalized_roadmap",
    "analyze_career_progress",
    "recommend_career_projects",
    "build_weekly_schedule",
    "compute_deterministic_progress",
    "estimate_realistic_timeline",
    "validate_resource_url",
    "get_verified_official_resources",
]
