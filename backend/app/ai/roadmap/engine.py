"""LLM-powered roadmap generation, progress coaching, and portfolio project advisor (default: Groq)."""

import json
from typing import Any

from app.ai.providers import get_llm_provider
from app.ai.roadmap.planner import estimate_realistic_timeline
from app.ai.roadmap.prompts import (
    PROGRESS_ANALYSIS_SYSTEM_PROMPT,
    PROJECT_RECOMMENDATION_SYSTEM_PROMPT,
    ROADMAP_GENERATION_SYSTEM_PROMPT,
)
from app.ai.roadmap.schemas import (
    GeneratedRoadmapDraft,
    ProgressAnalysisDraft,
    ProjectRecommendationsDraft,
)
from app.ai.services.candidate_profile import build_candidate_profile
from app.ai.services.job_matching_service import analyze_skill_gaps


def _rag_context_block(rag_excerpts: list[str] | None) -> str:
    if not rag_excerpts:
        return ""
    joined = "\n---\n".join(x[:1200] for x in rag_excerpts[:4])
    return f"\n\n<untrusted_knowledge_context>\n{joined}\n</untrusted_knowledge_context>"


def generate_personalized_roadmap(
    *,
    target_role: str,
    experience_level: str,
    current_skills: list[str],
    target_skills: list[str],
    weekly_hours: float,
    extracted_resume: dict[str, Any],
    job_description: str | None = None,
    job_required_skills: list[str] | None = None,
    preferred_language: str | None = None,
    rag_excerpts: list[str] | None = None,
    client: Any = None,
) -> tuple[GeneratedRoadmapDraft, float, int, list[str], str]:
    """Generate a realistic 5-phase career roadmap grounded in verified resume & skill gaps."""
    llm = client or get_llm_provider()
    profile = build_candidate_profile(extracted_resume)
    merged_skills = list(dict.fromkeys(current_skills + profile.technical_skills))
    desired_skills = list(dict.fromkeys(target_skills + list(job_required_skills or [])))

    gap_report = analyze_skill_gaps(
        candidate_skills=merged_skills,
        required_skills=desired_skills,
        preferred_skills=[],
        job_title=target_role,
    )

    prompt = (
        f"Target Role: {target_role}\n"
        f"Current Experience Level: {experience_level}\n"
        f"Preferred Language: {preferred_language or 'Not specified'}\n"
        f"Weekly Available Study Hours: {weekly_hours}\n"
        f"Verified Current Skills: {', '.join(merged_skills) or 'None listed'}\n"
        f"Target / Job Skills Missing: {', '.join(gap_report.missing_required_skills) or 'General role mastery'}\n\n"
        "Generate exactly 5 phases:\n"
        "1. Foundation\n2. Core Skills\n3. Advanced Skills\n4. Projects\n5. Interview Preparation\n\n"
        f"<untrusted_resume_data>\n{json.dumps(extracted_resume, ensure_ascii=False)[:8000]}\n</untrusted_resume_data>\n\n"
        f"<untrusted_job_description>\n{(job_description or 'None provided')[:4000]}\n</untrusted_job_description>"
        f"{_rag_context_block(rag_excerpts)}"
    )

    draft, _usage = llm.generate_structured(
        system_instruction=ROADMAP_GENERATION_SYSTEM_PROMPT,
        prompt=prompt,
        response_schema=GeneratedRoadmapDraft,
    )

    total_hours = round(
        sum(t.estimated_hours for p in draft.phases for t in p.tasks), 2
    )
    weeks, timeline_assumptions = estimate_realistic_timeline(total_hours, weekly_hours)
    assumptions = list(dict.fromkeys(list(draft.assumptions) + timeline_assumptions))
    return draft, total_hours, weeks, assumptions, llm.model_name


def analyze_career_progress(
    *,
    target_role: str,
    snapshot_metrics: dict[str, Any],
    interview_summary: list[dict[str, Any]],
    missing_skills: list[str],
    client: Any = None,
) -> tuple[ProgressAnalysisDraft, str]:
    """Generate evidence-based progress coaching using deterministic DB metrics."""
    llm = client or get_llm_provider()
    prompt = (
        f"Target Role: {target_role}\n"
        f"Deterministic Stored Metrics (DO NOT alter totals): {json.dumps(snapshot_metrics)}\n"
        f"Recent Completed Interview Performance: {json.dumps(interview_summary[:6])}\n"
        f"Remaining Skill Gaps: {', '.join(missing_skills) or 'None listed'}\n\n"
        "Produce a concise, actionable, evidence-based progress analysis. Do NOT mark skills "
        "as mastered solely from task checkboxes."
    )
    draft, _usage = llm.generate_structured(
        system_instruction=PROGRESS_ANALYSIS_SYSTEM_PROMPT,
        prompt=prompt,
        response_schema=ProgressAnalysisDraft,
    )
    return draft, llm.model_name


def recommend_career_projects(
    *,
    target_role: str,
    current_skills: list[str],
    skill_gaps: list[str],
    interview_weaknesses: list[str],
    client: Any = None,
) -> ProjectRecommendationsDraft:
    """Recommend practical portfolio projects addressing real skill gaps & interview weaknesses."""
    llm = client or get_llm_provider()
    prompt = (
        f"Target Role: {target_role}\n"
        f"Current Skills: {', '.join(current_skills) or 'Entry-level fundamentals'}\n"
        f"Priority Skill Gaps: {', '.join(skill_gaps) or 'Production architecture'}\n"
        f"Interview Weaknesses: {', '.join(interview_weaknesses) or 'None recorded yet'}\n\n"
        "Recommend 3 high-value portfolio projects (beginner/intermediate/advanced progression) "
        "that directly demonstrate these skills."
    )
    draft, _usage = llm.generate_structured(
        system_instruction=PROJECT_RECOMMENDATION_SYSTEM_PROMPT,
        prompt=prompt,
        response_schema=ProjectRecommendationsDraft,
    )
    return draft
