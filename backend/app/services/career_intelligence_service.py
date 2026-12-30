"""Service aggregating Steps 3-10 records into unified profile, readiness, reviews & milestones."""

from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.intelligence.engine import generate_weekly_review_narrative
from app.ai.intelligence.path_comparator import compare_two_career_paths
from app.ai.intelligence.proactive_rules import detect_proactive_recommendations
from app.ai.intelligence.prompts import INTELLIGENCE_PROMPT_VERSION
from app.ai.intelligence.readiness import compute_career_readiness
from app.ai.intelligence.schemas import (
    CareerPathComparisonResult,
    ReadinessAssessmentResult,
    UnifiedCareerProfile,
)
from app.ai.services.candidate_profile import build_candidate_profile
from app.ai.services.job_matching_service import analyze_skill_gaps
from app.core.exceptions import ConflictError, NotFoundError
from app.models.career_intelligence import (
    CareerMilestone,
    CareerRecommendation,
    WeeklyCareerReview,
)
from app.models.career_roadmap import (
    CareerGoal,
    CareerRoadmap,
    LearningSchedule,
    RoadmapTask,
    SkillProgress,
)
from app.models.conversation import CareerContext
from app.models.interview import InterviewSession
from app.models.job import Job
from app.models.job_match import JobMatch
from app.models.resume import Resume
from app.models.resume_analysis import ResumeAnalysis
from app.models.resume_version import ResumeVersion
from app.models.user import User
from app.services.resume_analysis_service import get_latest_completed_analysis
from app.services.resume_service import get_user_resume_by_id


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _latest_user_extracted_and_score(
    db: Session, user: User, resume_id: str | None = None
) -> tuple[Resume | None, ResumeAnalysis | None, dict[str, Any]]:
    if resume_id:
        res = get_user_resume_by_id(db, user, resume_id)
        analysis = get_latest_completed_analysis(db, user, resume_id)
        return res, analysis, (dict(analysis.extracted_resume_data) if analysis and analysis.extracted_resume_data else {})

    res = db.execute(
        select(Resume).where(Resume.user_id == user.id).order_by(Resume.created_at.desc()).limit(1)
    ).scalar_one_or_none()
    if res is None:
        return None, None, {}
    analysis = get_latest_completed_analysis(db, user, res.id)
    return res, analysis, (dict(analysis.extracted_resume_data) if analysis and analysis.extracted_resume_data else {})


def build_unified_career_profile(db: Session, user: User) -> UnifiedCareerProfile:
    """Aggregate existing Step 3-10 records without duplicating any source data."""
    latest_resume, latest_analysis, extracted = _latest_user_extracted_and_score(db, user)
    cand_profile = build_candidate_profile(extracted) if extracted else None

    goals = list(
        db.execute(select(CareerGoal).where(CareerGoal.user_id == user.id).order_by(CareerGoal.created_at.desc()))
        .scalars()
        .all()
    )
    matches = list(
        db.execute(select(JobMatch).where(JobMatch.user_id == user.id).order_by(JobMatch.overall_score.desc()).limit(10))
        .scalars()
        .all()
    )
    interviews = list(
        db.execute(
            select(InterviewSession)
            .where(InterviewSession.user_id == user.id, InterviewSession.status == "completed")
            .order_by(InterviewSession.completed_at.desc())
        )
        .scalars()
        .all()
    )
    active_roadmap = db.execute(
        select(CareerRoadmap)
        .where(CareerRoadmap.user_id == user.id, CareerRoadmap.is_active.is_(True))
        .order_by(CareerRoadmap.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    skills = list(db.execute(select(SkillProgress).where(SkillProgress.user_id == user.id)).scalars().all())
    ctx = db.execute(select(CareerContext).where(CareerContext.user_id == user.id)).scalar_one_or_none()

    tasks = (
        list(db.execute(select(RoadmapTask).where(RoadmapTask.roadmap_id == active_roadmap.id)).scalars().all())
        if active_roadmap
        else []
    )
    completed_tasks = sum(1 for t in tasks if t.status == "completed")
    pending_tasks = sum(1 for t in tasks if t.status in {"pending", "in_progress"})

    int_scores = [float(s.total_score) for s in interviews if s.total_score is not None]
    avg_int = round(sum(int_scores) / len(int_scores), 2) if int_scores else None

    notes: list[str] = []
    if latest_resume is None:
        notes.append("No resume uploaded yet.")
    elif latest_analysis is None:
        notes.append("Resume uploaded but no completed analysis found.")
    if not goals:
        notes.append("No career goals defined yet.")
    if not interviews:
        notes.append("No completed mock interviews recorded yet.")
    if active_roadmap is None:
        notes.append("No active career roadmap generated yet.")

    return UnifiedCareerProfile(
        user_id=user.id,
        full_name=user.full_name,
        verified_data={
            "has_resume": latest_resume is not None,
            "latest_resume_id": latest_resume.id if latest_resume else None,
            "resume_overall_score": latest_analysis.overall_score if latest_analysis else None,
            "technical_skills": cand_profile.technical_skills if cand_profile else [],
            "soft_skills": cand_profile.soft_skills if cand_profile else [],
            "projects": [p.get("project_name") for p in (cand_profile.projects if cand_profile else []) if p.get("project_name")],
            "estimated_professional_years": cand_profile.estimated_professional_years if cand_profile else None,
            "completed_mock_interviews": len(interviews),
            "average_interview_score": avg_int,
            "top_job_matches": [
                {"job_id": m.job_id, "overall_score": m.overall_score, "skill_score": m.skill_score}
                for m in matches[:5]
            ],
            "active_roadmap_id": active_roadmap.id if active_roadmap else None,
            "roadmap_completed_tasks": completed_tasks,
            "roadmap_pending_tasks": pending_tasks,
        },
        user_reported_data={
            "career_goals": [
                {
                    "id": g.id,
                    "target_role": g.target_role,
                    "experience_level": g.current_experience_level,
                    "weekly_hours": g.weekly_hours,
                    "target_skills": g.target_skills,
                }
                for g in goals
            ],
            "self_reported_skills": [
                {
                    "skill_name": s.skill_name,
                    "self_reported_proficiency": s.self_reported_proficiency,
                    "ai_assessed_level": s.ai_assessed_level,
                    "completed_tasks_count": len(s.related_completed_tasks or []),
                }
                for s in skills
            ],
            "preferences": {
                "target_role": ctx.target_role if ctx else None,
                "preferred_location": ctx.preferred_location if ctx else None,
                "preferred_employment_type": ctx.preferred_employment_type if ctx else None,
                "learning_goals": list(ctx.learning_goals or []) if ctx else [],
            },
        },
        summary_counts={
            "goals": len(goals),
            "job_matches": len(matches),
            "completed_interviews": len(interviews),
            "tracked_skills": len(skills),
        },
        data_completeness_notes=notes,
    )


def assess_user_readiness(
    db: Session,
    user: User,
    *,
    target_role: str,
    resume_id: str | None = None,
    job_id: str | None = None,
    required_skills: list[str] | None = None,
    preferred_skills: list[str] | None = None,
    required_experience_min: float | None = None,
) -> ReadinessAssessmentResult:
    _res, analysis, extracted = _latest_user_extracted_and_score(db, user, resume_id=resume_id)
    cand = build_candidate_profile(extracted) if extracted else None

    eff_req = list(required_skills or [])
    eff_pref = list(preferred_skills or [])
    eff_exp_min = required_experience_min
    edu_required = False

    if job_id:
        job = db.execute(select(Job).where(Job.id == job_id, Job.is_active.is_(True))).scalar_one_or_none()
        if job is None:
            raise NotFoundError("Selected job not found")
        eff_req = eff_req or list(job.required_skills or [])
        eff_pref = eff_pref or list(job.preferred_skills or [])
        eff_exp_min = eff_exp_min if eff_exp_min is not None else job.experience_min
        edu_required = bool(job.education_requirements)

    interviews = (
        db.execute(
            select(InterviewSession).where(
                InterviewSession.user_id == user.id,
                InterviewSession.status == "completed",
            )
        )
        .scalars()
        .all()
    )
    scores = [float(s.total_score) for s in interviews if s.total_score is not None]
    avg_int = (sum(scores) / len(scores)) if scores else None

    return compute_career_readiness(
        target_role=target_role,
        required_skills=eff_req,
        preferred_skills=eff_pref,
        demonstrated_skills=(cand.technical_skills + cand.soft_skills) if cand else [],
        resume_score=analysis.overall_score if analysis else None,
        projects=cand.projects if cand else [],
        interview_avg_score=avg_int,
        experience_years=cand.estimated_professional_years if cand else None,
        required_experience_min=eff_exp_min,
        has_education=bool(cand and cand.education),
        education_required=edu_required,
    )


def compare_user_career_paths(
    db: Session,
    user: User,
    *,
    path_a_name: str,
    path_a_skills: list[str],
    path_b_name: str,
    path_b_skills: list[str],
    resume_id: str | None = None,
) -> CareerPathComparisonResult:
    _res, _analysis, extracted = _latest_user_extracted_and_score(db, user, resume_id=resume_id)
    cand = build_candidate_profile(extracted) if extracted else None
    user_skills = (cand.technical_skills + cand.soft_skills) if cand else []
    projects = cand.projects if cand else []

    active_jobs = list(db.execute(select(Job).where(Job.is_active.is_(True))).scalars().all())

    def _count_matching_jobs(role_name: str) -> int:
        toks = [t for t in role_name.lower().split() if len(t) >= 2]
        return sum(1 for j in active_jobs if any(t in j.title.lower() for t in toks))

    return compare_two_career_paths(
        path_a_name=path_a_name,
        path_a_skills=path_a_skills,
        path_a_job_count=_count_matching_jobs(path_a_name),
        path_b_name=path_b_name,
        path_b_skills=path_b_skills,
        path_b_job_count=_count_matching_jobs(path_b_name),
        user_skills=user_skills,
        projects=projects,
    )


def generate_proactive_recommendations(db: Session, user: User) -> list[CareerRecommendation]:
    """Detect evidence-backed actions and persist without duplicating existing dedup_keys."""
    latest_resume, latest_analysis, extracted = _latest_user_extracted_and_score(db, user)
    cand = build_candidate_profile(extracted) if extracted else None
    demo_skills = (cand.technical_skills + cand.soft_skills) if cand else []

    goals = list(db.execute(select(CareerGoal).where(CareerGoal.user_id == user.id)).scalars().all())
    primary_goal_id = goals[0].id if goals else None

    target_job_gaps: list[tuple[str, str, str | None]] = []
    for g in goals:
        gap = analyze_skill_gaps(
            candidate_skills=demo_skills,
            required_skills=list(g.target_skills or []),
            preferred_skills=[],
            job_title=g.target_role,
        )
        for missing in gap.missing_required_skills[:4]:
            target_job_gaps.append((g.target_role, missing, g.id))

    interviews = list(
        db.execute(
            select(InterviewSession)
            .where(InterviewSession.user_id == user.id, InterviewSession.status == "completed")
            .order_by(InterviewSession.completed_at.desc())
            .limit(3)
        )
        .scalars()
        .all()
    )
    weak_areas = [
        area
        for s in interviews
        for area in ((s.final_report or {}).get("weak_areas") or [])
    ]

    overdue_slots = list(
        db.execute(
            select(LearningSchedule).where(
                LearningSchedule.user_id == user.id,
                LearningSchedule.status == "overdue",
            )
        )
        .scalars()
        .all()
    )
    overdue_titles = []
    for slot in overdue_slots:
        if slot.task_id:
            t = db.get(RoadmapTask, slot.task_id)
            if t:
                overdue_titles.append(t.title)

    active_rm = db.execute(
        select(CareerRoadmap).where(CareerRoadmap.user_id == user.id, CareerRoadmap.is_active.is_(True)).limit(1)
    ).scalar_one_or_none()
    completed_phase_titles: list[str] = []
    if active_rm:
        for p in active_rm.phases:
            if p.tasks and all(t.status == "completed" for t in p.tasks):
                completed_phase_titles.append(p.title)

    matches = list(
        db.execute(
            select(JobMatch, Job)
            .join(Job, Job.id == JobMatch.job_id)
            .where(JobMatch.user_id == user.id, JobMatch.overall_score >= 70.0)
            .order_by(JobMatch.overall_score.desc())
            .limit(3)
        ).all()
    )
    high_match_jobs = [(j.title, float(m.overall_score)) for m, j in matches]

    drafts = detect_proactive_recommendations(
        has_resume=latest_resume is not None,
        has_resume_analysis=latest_analysis is not None,
        demonstrated_skills=demo_skills,
        target_job_gaps=target_job_gaps,
        interview_weak_areas=weak_areas,
        overdue_task_titles=overdue_titles,
        completed_phase_titles=completed_phase_titles,
        high_match_jobs=high_match_jobs,
        primary_goal_id=primary_goal_id,
    )

    existing_keys = {
        r.dedup_key
        for r in db.execute(
            select(CareerRecommendation).where(CareerRecommendation.user_id == user.id)
        )
        .scalars()
        .all()
    }
    created: list[CareerRecommendation] = []
    for d in drafts:
        if d.dedup_key in existing_keys:
            continue
        row = CareerRecommendation(
            user_id=user.id,
            goal_id=d.goal_id,
            dedup_key=d.dedup_key,
            title=d.title[:250],
            category=d.category,
            priority=d.priority,
            reason=d.reason,
            supporting_evidence=d.supporting_evidence,
            suggested_action=d.suggested_action,
            estimated_effort=d.estimated_effort,
            source=d.source,
            status="new",
        )
        db.add(row)
        existing_keys.add(d.dedup_key)
        created.append(row)

    db.commit()
    return list_user_recommendations(db, user)


def list_user_recommendations(
    db: Session, user: User, status: str | None = None
) -> list[CareerRecommendation]:
    stmt = select(CareerRecommendation).where(CareerRecommendation.user_id == user.id)
    if status:
        stmt = stmt.where(CareerRecommendation.status == status)
    stmt = stmt.order_by(CareerRecommendation.created_at.desc())
    return list(db.execute(stmt).scalars().all())


def update_recommendation_status(
    db: Session, user: User, recommendation_id: str, status: str
) -> CareerRecommendation:
    rec = db.execute(
        select(CareerRecommendation).where(
            CareerRecommendation.id == recommendation_id,
            CareerRecommendation.user_id == user.id,
        )
    ).scalar_one_or_none()
    if rec is None:
        raise NotFoundError("Recommendation not found")
    rec.status = status
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def create_weekly_career_review(
    db: Session,
    user: User,
    *,
    period_start: date | None = None,
    period_end: date | None = None,
    gemini_client: Any = None,
) -> WeeklyCareerReview:
    end = period_end or date.today()
    start = period_start or (end - timedelta(days=6))

    existing = db.execute(
        select(WeeklyCareerReview).where(
            WeeklyCareerReview.user_id == user.id,
            WeeklyCareerReview.period_start == start,
            WeeklyCareerReview.period_end == end,
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(
            f"A weekly career review already exists for {start.isoformat()} to {end.isoformat()}."
        )

    tasks_done = db.execute(
        select(func.count(RoadmapTask.id)).where(
            RoadmapTask.user_id == user.id,
            RoadmapTask.status == "completed",
        )
    ).scalar_one()
    overdue_count = db.execute(
        select(func.count(LearningSchedule.id)).where(
            LearningSchedule.user_id == user.id,
            LearningSchedule.status == "overdue",
        )
    ).scalar_one()
    interviews_done = db.execute(
        select(func.count(InterviewSession.id)).where(
            InterviewSession.user_id == user.id,
            InterviewSession.status == "completed",
        )
    ).scalar_one()
    resume_versions = db.execute(
        select(func.count(ResumeVersion.id)).where(ResumeVersion.user_id == user.id)
    ).scalar_one()
    top_match = db.execute(
        select(func.max(JobMatch.overall_score)).where(JobMatch.user_id == user.id)
    ).scalar_one_or_none()

    metrics_snapshot = {
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "completed_roadmap_tasks": int(tasks_done or 0),
        "overdue_scheduled_tasks": int(overdue_count or 0),
        "completed_mock_interviews": int(interviews_done or 0),
        "resume_versions_created": int(resume_versions or 0),
        "best_job_match_score": float(top_match) if top_match is not None else None,
    }
    narrative, model_name = generate_weekly_review_narrative(
        period_label=f"{start.isoformat()} to {end.isoformat()}",
        metrics_snapshot=metrics_snapshot,
        client=gemini_client,
    )
    review = WeeklyCareerReview(
        user_id=user.id,
        period_start=start,
        period_end=end,
        metrics_snapshot=metrics_snapshot,
        ai_summary=narrative.model_dump(),
        model_name=model_name,
        prompt_version=INTELLIGENCE_PROMPT_VERSION,
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


def list_weekly_reviews(db: Session, user: User) -> list[WeeklyCareerReview]:
    return list(
        db.execute(
            select(WeeklyCareerReview)
            .where(WeeklyCareerReview.user_id == user.id)
            .order_by(WeeklyCareerReview.period_start.desc())
        )
        .scalars()
        .all()
    )


# --- Milestones ---

def create_milestone(
    db: Session,
    user: User,
    *,
    title: str,
    description: str = "",
    category: str = "custom",
    goal_id: str | None = None,
    roadmap_task_id: str | None = None,
    evidence: list[str] | None = None,
) -> CareerMilestone:
    ms = CareerMilestone(
        user_id=user.id,
        goal_id=goal_id,
        roadmap_task_id=roadmap_task_id,
        title=title.strip()[:200],
        description=description,
        category=category,
        status="pending",
        evidence=list(evidence or []),
    )
    db.add(ms)
    db.commit()
    db.refresh(ms)
    return ms


def list_milestones(db: Session, user: User) -> list[CareerMilestone]:
    return list(
        db.execute(
            select(CareerMilestone)
            .where(CareerMilestone.user_id == user.id)
            .order_by(CareerMilestone.created_at.desc())
        )
        .scalars()
        .all()
    )


def get_owned_milestone(db: Session, user: User, milestone_id: str) -> CareerMilestone:
    ms = db.execute(
        select(CareerMilestone).where(
            CareerMilestone.id == milestone_id, CareerMilestone.user_id == user.id
        )
    ).scalar_one_or_none()
    if ms is None:
        raise NotFoundError("Milestone not found")
    return ms


def update_milestone(
    db: Session,
    user: User,
    milestone_id: str,
    *,
    title: str | None = None,
    description: str | None = None,
    status: str | None = None,
    evidence: list[str] | None = None,
) -> CareerMilestone:
    ms = get_owned_milestone(db, user, milestone_id)
    if title is not None:
        ms.title = title.strip()[:200]
    if description is not None:
        ms.description = description
    if status is not None:
        ms.status = status
        if status == "completed" and ms.completed_at is None:
            ms.completed_at = _utc_now()
        elif status != "completed":
            ms.completed_at = None
    if evidence is not None:
        ms.evidence = list(evidence)
    db.add(ms)
    db.commit()
    db.refresh(ms)
    return ms


def delete_milestone(db: Session, user: User, milestone_id: str) -> None:
    ms = get_owned_milestone(db, user, milestone_id)
    db.delete(ms)
    db.commit()
