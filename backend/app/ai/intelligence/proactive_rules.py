"""Deterministic rule-based proactive recommendation detector with stable dedup keys."""

from app.ai.intelligence.schemas import ProactiveRecommendationDraft
from app.ai.services.job_matching_service import canonicalize_skill


def detect_proactive_recommendations(
    *,
    has_resume: bool,
    has_resume_analysis: bool,
    demonstrated_skills: list[str],
    target_job_gaps: list[tuple[str, str, str | None]],
    interview_weak_areas: list[str],
    overdue_task_titles: list[str],
    completed_phase_titles: list[str],
    high_match_jobs: list[tuple[str, float]],
    primary_goal_id: str | None = None,
) -> list[ProactiveRecommendationDraft]:
    """Generate evidence-backed, deduplicatable proactive recommendations.

    `target_job_gaps`: list of (job_title, missing_skill, goal_id)
    `high_match_jobs`: list of (job_title, overall_score)
    """
    recs: list[ProactiveRecommendationDraft] = []
    demo_canon = {canonicalize_skill(s) for s in demonstrated_skills if s.strip()}

    # Rule 1: Resume uploaded but never analyzed
    if has_resume and not has_resume_analysis:
        recs.append(
            ProactiveRecommendationDraft(
                dedup_key="rule:resume-not-analyzed",
                title="Analyze your uploaded resume",
                category="resume",
                priority="high",
                reason="You have uploaded a resume without a completed AI analysis report.",
                supporting_evidence=["Uploaded resume exists with no completed ResumeAnalysis."],
                suggested_action="Run POST /api/v1/resumes/{resume_id}/analyze to unlock scoring, matching, and tailoring.",
                estimated_effort="5 minutes",
                goal_id=primary_goal_id,
            )
        )

    # Rule 2: Important skill gap on a target job (skip already-demonstrated skills!)
    seen_skills: set[str] = set()
    for job_title, skill, gid in target_job_gaps:
        sk_key = canonicalize_skill(skill)
        if not sk_key or sk_key in demo_canon or sk_key in seen_skills:
            continue
        seen_skills.add(sk_key)
        recs.append(
            ProactiveRecommendationDraft(
                dedup_key=f"rule:skill-gap:{sk_key}",
                title=f"Close skill gap: {skill}",
                category="skill_gap",
                priority="high",
                reason=f"{skill} is listed as a missing requirement for {job_title}.",
                supporting_evidence=[f"Skill gap detected against job '{job_title}'."],
                suggested_action=f"Add a focused practice task or mini-project demonstrating {skill}.",
                estimated_effort="6-12 hours",
                goal_id=gid or primary_goal_id,
            )
        )

    # Rule 3: Recurring interview weakness
    if interview_weak_areas:
        topic = interview_weak_areas[0]
        recs.append(
            ProactiveRecommendationDraft(
                dedup_key=f"rule:interview-weakness:{topic.strip().lower()[:60]}",
                title=f"Revise interview topic: {topic}",
                category="interview",
                priority="high",
                reason="Recent mock interview performance flagged this area as needing improvement.",
                supporting_evidence=[f"Interview report weak area: '{topic}'."],
                suggested_action="Review notes in your RAG knowledge base and retake a targeted mock interview.",
                estimated_effort="2-4 hours",
                goal_id=primary_goal_id,
            )
        )

    # Rule 4: Overdue roadmap task
    if overdue_task_titles:
        task_title = overdue_task_titles[0]
        recs.append(
            ProactiveRecommendationDraft(
                dedup_key=f"rule:overdue-task:{task_title.strip().lower()[:60]}",
                title=f"Reschedule overdue task: {task_title}",
                category="roadmap",
                priority="medium",
                reason=f"{len(overdue_task_titles)} scheduled learning task(s) are past their planned date.",
                supporting_evidence=[f"Overdue task: '{task_title}'."],
                suggested_action="Use PATCH /api/v1/career/learning/schedule/{schedule_id} to reschedule realistically.",
                estimated_effort="15 minutes",
                goal_id=primary_goal_id,
            )
        )

    # Rule 5: Completed phase ready to advance
    if completed_phase_titles:
        phase_title = completed_phase_titles[-1]
        recs.append(
            ProactiveRecommendationDraft(
                dedup_key=f"rule:phase-completed:{phase_title.strip().lower()[:60]}",
                title=f"Advance beyond completed phase: {phase_title}",
                category="roadmap",
                priority="medium",
                reason=f"All tasks in '{phase_title}' are marked completed.",
                supporting_evidence=[f"Phase '{phase_title}' reached 100% completion."],
                suggested_action="Generate an updated study schedule and begin the next roadmap phase.",
                estimated_effort="30 minutes",
                goal_id=primary_goal_id,
            )
        )

    # Rule 6: High-scoring job match in DB
    for job_title, score in high_match_jobs[:2]:
        recs.append(
            ProactiveRecommendationDraft(
                dedup_key=f"rule:job-match:{job_title.strip().lower()[:60]}",
                title=f"Review strong job match: {job_title}",
                category="job_match",
                priority="medium",
                reason=f"A stored job scored {score:.1f}/100 against your resume profile.",
                supporting_evidence=[f"Step 5 hybrid match score: {score:.1f}/100."],
                suggested_action="Tailor your resume via Step 8 and review missing requirements before applying.",
                estimated_effort="1-2 hours",
                goal_id=primary_goal_id,
            )
        )

    return recs
