"""Service orchestration for Career Goals, 5-Phase Roadmaps, Planner, Progress, and Mastery."""

import logging
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.ai.rag.services.retrieval_service import search_user_knowledge
from app.ai.roadmap.engine import (
    analyze_career_progress,
    generate_personalized_roadmap,
    recommend_career_projects,
)
from app.ai.roadmap.planner import (
    build_weekly_schedule,
    compute_deterministic_progress,
    validate_resource_url,
)
from app.ai.roadmap.prompts import ROADMAP_PROMPT_VERSION
from app.ai.roadmap.resources import get_verified_official_resources
from app.ai.roadmap.schemas import ProjectRecommendationsDraft, VerifiedResourceItem
from app.core.exceptions import BadRequestError, NotFoundError
from app.models.career_roadmap import (
    CareerGoal,
    CareerProgressReport,
    CareerRoadmap,
    LearningProgress,
    LearningResource,
    LearningSchedule,
    RoadmapPhase,
    RoadmapTask,
    SkillProgress,
)
from app.models.interview import InterviewSession
from app.models.job import Job
from app.models.user import User
from app.schemas.career_roadmap import (
    CareerGoalCreate,
    CareerGoalUpdate,
    CareerRoadmapDetail,
    RoadmapPhaseResponse,
    RoadmapTaskResponse,
)
from app.services.resume_analysis_service import get_latest_completed_analysis
from app.services.resume_service import get_user_resume_by_id

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _load_optional_rag_excerpts(db: Session, user: User, query: str, enabled: bool) -> list[str] | None:
    if not enabled or not query.strip():
        return None
    try:
        chunks = search_user_knowledge(db, user, query=query, mode="hybrid", top_k=3)
        return [c.content for c in chunks] if chunks else None
    except Exception:
        logger.warning("Optional RAG lookup skipped during roadmap generation")
        return None


def _load_resume_and_job(
    db: Session, user: User, resume_id: str | None, job_id: str | None
) -> tuple[dict[str, Any], Job | None]:
    extracted: dict[str, Any] = {}
    if resume_id:
        get_user_resume_by_id(db, user, resume_id)
        analysis = get_latest_completed_analysis(db, user, resume_id)
        if analysis and analysis.extracted_resume_data:
            extracted = dict(analysis.extracted_resume_data)
    job = None
    if job_id:
        job = db.execute(select(Job).where(Job.id == job_id, Job.is_active.is_(True))).scalar_one_or_none()
        if job is None:
            raise NotFoundError("Selected job not found")
    return extracted, job


# --- Career Goals CRUD ---

def create_career_goal(db: Session, user: User, payload: CareerGoalCreate) -> CareerGoal:
    goal = CareerGoal(
        user_id=user.id,
        target_role=payload.target_role.strip(),
        current_experience_level=payload.current_experience_level,
        current_skills=list(dict.fromkeys(s.strip() for s in payload.current_skills if s.strip())),
        target_skills=list(dict.fromkeys(s.strip() for s in payload.target_skills if s.strip())),
        weekly_hours=payload.weekly_hours,
        target_completion_date=payload.target_completion_date,
        preferred_language=payload.preferred_language,
        learning_preferences=payload.learning_preferences,
    )
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return goal


def list_career_goals(db: Session, user: User) -> list[CareerGoal]:
    return list(
        db.execute(
            select(CareerGoal).where(CareerGoal.user_id == user.id).order_by(CareerGoal.created_at.desc())
        )
        .scalars()
        .all()
    )


def get_owned_goal(db: Session, user: User, goal_id: str) -> CareerGoal:
    goal = db.execute(
        select(CareerGoal).where(CareerGoal.id == goal_id, CareerGoal.user_id == user.id)
    ).scalar_one_or_none()
    if goal is None:
        raise NotFoundError("Career goal not found")
    return goal


def update_career_goal(db: Session, user: User, goal_id: str, payload: CareerGoalUpdate) -> CareerGoal:
    goal = get_owned_goal(db, user, goal_id)
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(goal, field, val)
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return goal


def delete_career_goal(db: Session, user: User, goal_id: str) -> None:
    goal = get_owned_goal(db, user, goal_id)
    db.delete(goal)
    db.commit()


# --- Career Roadmaps ---

def _to_task_response(task: RoadmapTask) -> RoadmapTaskResponse:
    prog = task.progress
    return RoadmapTaskResponse(
        id=task.id,
        roadmap_id=task.roadmap_id,
        phase_id=task.phase_id,
        task_order=task.task_order,
        title=task.title,
        description=task.description,
        category=task.category,
        difficulty=task.difficulty,
        estimated_hours=task.estimated_hours,
        prerequisites=list(task.prerequisites or []),
        learning_objectives=list(task.learning_objectives or []),
        completion_criteria=task.completion_criteria,
        related_skills=list(task.related_skills or []),
        suggested_project=task.suggested_project,
        status=task.status,
        actual_hours_spent=prog.actual_hours_spent if prog else 0.0,
        notes=prog.notes if prog else None,
    )


def get_owned_roadmap(db: Session, user: User, roadmap_id: str) -> CareerRoadmap:
    rm = db.execute(
        select(CareerRoadmap).where(CareerRoadmap.id == roadmap_id, CareerRoadmap.user_id == user.id)
    ).scalar_one_or_none()
    if rm is None:
        raise NotFoundError("Career roadmap not found")
    return rm


def get_roadmap_detail(db: Session, user: User, roadmap_id: str) -> CareerRoadmapDetail:
    rm = get_owned_roadmap(db, user, roadmap_id)
    phases = [
        RoadmapPhaseResponse(
            id=p.id,
            phase_number=p.phase_number,
            title=p.title,
            description=p.description,
            learning_objectives=list(p.learning_objectives or []),
            tasks=[_to_task_response(t) for t in p.tasks],
        )
        for p in rm.phases
    ]
    return CareerRoadmapDetail(
        id=rm.id,
        goal_id=rm.goal_id,
        resume_id=rm.resume_id,
        job_id=rm.job_id,
        title=rm.title,
        target_role=rm.target_role,
        version_number=rm.version_number,
        is_active=rm.is_active,
        weekly_hours_budget=rm.weekly_hours_budget,
        total_estimated_hours=rm.total_estimated_hours,
        estimated_weeks=rm.estimated_weeks,
        assumptions=list(rm.assumptions or []),
        model_name=rm.model_name,
        prompt_version=rm.prompt_version,
        created_at=rm.created_at,
        updated_at=rm.updated_at,
        phases=phases,
    )


def list_user_roadmaps(db: Session, user: User) -> list[CareerRoadmap]:
    return list(
        db.execute(
            select(CareerRoadmap)
            .where(CareerRoadmap.user_id == user.id)
            .order_by(CareerRoadmap.created_at.desc())
        )
        .scalars()
        .all()
    )


def _seed_skill_progress_rows(db: Session, user: User, goal: CareerGoal, skills: list[str]) -> None:
    existing = {
        s.skill_name.lower()
        for s in db.execute(select(SkillProgress).where(SkillProgress.user_id == user.id)).scalars().all()
    }
    for skill in skills:
        clean = skill.strip()
        if not clean or clean.lower() in existing:
            continue
        existing.add(clean.lower())
        init_level = "intermediate" if clean in (goal.current_skills or []) else "beginner"
        db.add(
            SkillProgress(
                user_id=user.id,
                skill_name=clean[:120],
                initial_proficiency=init_level,
                self_reported_proficiency=init_level,
                ai_assessed_level=None,
                ai_evidence=[],
                related_completed_tasks=[],
                related_projects=[],
            )
        )


def generate_roadmap_for_goal(
    db: Session,
    user: User,
    *,
    goal_id: str,
    resume_id: str | None = None,
    job_id: str | None = None,
    use_knowledge_base: bool = False,
    gemini_client: Any = None,
) -> CareerRoadmapDetail:
    goal = get_owned_goal(db, user, goal_id)
    extracted, job = _load_resume_and_job(db, user, resume_id, job_id)
    rag_excerpts = _load_optional_rag_excerpts(db, user, goal.target_role, use_knowledge_base)

    draft, total_hours, weeks, assumptions, model_name = generate_personalized_roadmap(
        target_role=goal.target_role,
        experience_level=goal.current_experience_level,
        current_skills=list(goal.current_skills or []),
        target_skills=list(goal.target_skills or []),
        weekly_hours=goal.weekly_hours,
        extracted_resume=extracted,
        job_description=job.description if job else None,
        job_required_skills=list(job.required_skills or []) if job else None,
        preferred_language=goal.preferred_language,
        rag_excerpts=rag_excerpts,
        client=gemini_client,
    )

    max_ver = db.execute(
        select(func.max(CareerRoadmap.version_number)).where(
            CareerRoadmap.goal_id == goal.id, CareerRoadmap.user_id == user.id
        )
    ).scalar_one_or_none()

    # Deactivate prior versions for this goal without deleting them
    db.execute(
        update(CareerRoadmap)
        .where(CareerRoadmap.goal_id == goal.id, CareerRoadmap.user_id == user.id)
        .values(is_active=False)
    )

    rm = CareerRoadmap(
        user_id=user.id,
        goal_id=goal.id,
        resume_id=resume_id,
        job_id=job.id if job else None,
        title=draft.title[:200],
        target_role=goal.target_role,
        version_number=(max_ver or 0) + 1,
        is_active=True,
        weekly_hours_budget=goal.weekly_hours,
        total_estimated_hours=total_hours,
        estimated_weeks=weeks,
        assumptions=assumptions,
        model_name=model_name,
        prompt_version=ROADMAP_PROMPT_VERSION,
    )
    db.add(rm)
    db.flush()

    all_skills: list[str] = list(goal.target_skills or [])
    for p_draft in draft.phases:
        phase = RoadmapPhase(
            roadmap_id=rm.id,
            phase_number=p_draft.phase_number,
            title=p_draft.title[:200],
            description=p_draft.description,
            learning_objectives=p_draft.learning_objectives,
        )
        db.add(phase)
        db.flush()

        for t_idx, t_draft in enumerate(p_draft.tasks, start=1):
            all_skills.extend(t_draft.related_skills)
            db.add(
                RoadmapTask(
                    roadmap_id=rm.id,
                    phase_id=phase.id,
                    user_id=user.id,
                    task_order=t_idx,
                    title=t_draft.title[:250],
                    description=t_draft.description,
                    category=t_draft.category,
                    difficulty=t_draft.difficulty,
                    estimated_hours=t_draft.estimated_hours,
                    prerequisites=t_draft.prerequisites,
                    learning_objectives=t_draft.learning_objectives,
                    completion_criteria=t_draft.completion_criteria,
                    related_skills=t_draft.related_skills,
                    suggested_project=t_draft.suggested_project,
                    status="pending",
                )
            )

    _seed_skill_progress_rows(db, user, goal, all_skills)
    db.commit()
    return get_roadmap_detail(db, user, rm.id)


# --- Tasks, Progress & Skill Mastery ---

def list_roadmap_tasks(db: Session, user: User, roadmap_id: str) -> list[RoadmapTaskResponse]:
    rm = get_owned_roadmap(db, user, roadmap_id)
    tasks = (
        db.execute(
            select(RoadmapTask)
            .where(RoadmapTask.roadmap_id == rm.id, RoadmapTask.user_id == user.id)
            .order_by(RoadmapTask.task_order.asc())
        )
        .scalars()
        .all()
    )
    return [_to_task_response(t) for t in tasks]


def update_task_progress(
    db: Session,
    user: User,
    task_id: str,
    *,
    status: str,
    actual_hours_spent: float | None = None,
    notes: str | None = None,
    feedback: str | None = None,
) -> RoadmapTaskResponse:
    task = db.execute(
        select(RoadmapTask).where(RoadmapTask.id == task_id, RoadmapTask.user_id == user.id)
    ).scalar_one_or_none()
    if task is None:
        raise NotFoundError("Roadmap task not found")

    task.status = status
    prog = task.progress
    if prog is None:
        prog = LearningProgress(
            user_id=user.id,
            roadmap_id=task.roadmap_id,
            task_id=task.id,
            status=status,
            actual_hours_spent=actual_hours_spent or 0.0,
            completed_at=_utc_now() if status == "completed" else None,
            notes=notes,
            feedback=feedback,
        )
        db.add(prog)
    else:
        prog.status = status
        if actual_hours_spent is not None:
            prog.actual_hours_spent = actual_hours_spent
        if status == "completed" and prog.completed_at is None:
            prog.completed_at = _utc_now()
        if notes is not None:
            prog.notes = notes
        if feedback is not None:
            prog.feedback = feedback
        db.add(prog)

    # Record task completion as EVIDENCE on SkillProgress — NEVER auto-mark as 'advanced'!
    if status == "completed":
        for skill in task.related_skills or []:
            sp = db.execute(
                select(SkillProgress).where(
                    SkillProgress.user_id == user.id,
                    func.lower(SkillProgress.skill_name) == skill.strip().lower(),
                )
            ).scalar_one_or_none()
            if sp is not None:
                done_list = list(sp.related_completed_tasks or [])
                if task.title not in done_list:
                    done_list.append(task.title)
                    sp.related_completed_tasks = done_list
                ev_list = list(sp.ai_evidence or [])
                note = f"Completed roadmap task: {task.title} (task completion alone does not imply mastery)"
                if note not in ev_list:
                    ev_list.append(note)
                    sp.ai_evidence = ev_list
                db.add(sp)

    db.add(task)
    db.commit()
    db.refresh(task)
    return _to_task_response(task)


# --- Daily / Weekly Study Schedule ---

def generate_learning_schedule(
    db: Session,
    user: User,
    *,
    roadmap_id: str,
    start_date: date | None = None,
    rest_weekdays: list[int] | None = None,
) -> list[LearningSchedule]:
    rm = get_owned_roadmap(db, user, roadmap_id)
    phase_num_by_id = {p.id: p.phase_number for p in rm.phases}
    task_dicts = [
        {
            "id": t.id,
            "estimated_hours": t.estimated_hours,
            "status": t.status,
            "phase_number": phase_num_by_id.get(t.phase_id, 1),
        }
        for p in rm.phases
        for t in p.tasks
    ]
    valid_rest = {d for d in (rest_weekdays if rest_weekdays is not None else [6]) if 0 <= d <= 6}
    slots = build_weekly_schedule(
        task_dicts,
        weekly_hours=rm.weekly_hours_budget,
        start_date=start_date or date.today(),
        rest_weekdays=valid_rest,
    )

    # Clear prior auto-generated slots for this roadmap cleanly
    db.execute(
        delete(LearningSchedule).where(
            LearningSchedule.roadmap_id == rm.id, LearningSchedule.user_id == user.id
        )
    )
    created: list[LearningSchedule] = []
    for s in slots:
        row = LearningSchedule(
            user_id=user.id,
            roadmap_id=rm.id,
            task_id=s["task_id"],
            scheduled_date=s["scheduled_date"],
            planned_hours=s["planned_hours"],
            priority=s["priority"],
            is_rest_day=s["is_rest_day"],
            status=s["status"],
        )
        db.add(row)
        created.append(row)
    db.commit()
    for row in created:
        db.refresh(row)
    return created


def list_learning_schedule(
    db: Session, user: User, roadmap_id: str | None = None
) -> list[LearningSchedule]:
    stmt = select(LearningSchedule).where(LearningSchedule.user_id == user.id)
    if roadmap_id:
        get_owned_roadmap(db, user, roadmap_id)
        stmt = stmt.where(LearningSchedule.roadmap_id == roadmap_id)
    stmt = stmt.order_by(LearningSchedule.scheduled_date.asc())
    return list(db.execute(stmt).scalars().all())


def reschedule_learning_slot(
    db: Session,
    user: User,
    schedule_id: str,
    *,
    scheduled_date: date | None = None,
    planned_hours: float | None = None,
    priority: str | None = None,
    status: str | None = None,
) -> LearningSchedule:
    slot = db.execute(
        select(LearningSchedule).where(
            LearningSchedule.id == schedule_id, LearningSchedule.user_id == user.id
        )
    ).scalar_one_or_none()
    if slot is None:
        raise NotFoundError("Schedule item not found")
    if scheduled_date is not None:
        slot.scheduled_date = scheduled_date
        slot.status = status or "rescheduled"
    elif status is not None:
        slot.status = status
    if planned_hours is not None:
        slot.planned_hours = planned_hours
    if priority is not None:
        slot.priority = priority
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return slot


# --- Deterministic Progress Overview & AI Progress Analysis ---

def compute_user_progress_overview(
    db: Session, user: User, roadmap_id: str | None = None
) -> tuple[CareerRoadmap, dict[str, Any]]:
    if roadmap_id:
        rm = get_owned_roadmap(db, user, roadmap_id)
    else:
        rm = db.execute(
            select(CareerRoadmap)
            .where(CareerRoadmap.user_id == user.id, CareerRoadmap.is_active.is_(True))
            .order_by(CareerRoadmap.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if rm is None:
            raise NotFoundError("No active career roadmap found")

    phases_data = [
        {"id": p.id, "phase_number": p.phase_number, "title": p.title}
        for p in rm.phases
    ]
    tasks_data = [
        {
            "id": t.id,
            "phase_id": t.phase_id,
            "status": t.status,
            "estimated_hours": t.estimated_hours,
            "actual_hours_spent": t.progress.actual_hours_spent if t.progress else 0.0,
        }
        for p in rm.phases
        for t in p.tasks
    ]
    metrics = compute_deterministic_progress(
        phases=phases_data,
        tasks=tasks_data,
        weekly_hours_budget=rm.weekly_hours_budget,
        target_completion_date=rm.goal.target_completion_date,
    )
    return rm, metrics


def run_and_store_progress_analysis(
    db: Session,
    user: User,
    *,
    roadmap_id: str | None = None,
    gemini_client: Any = None,
) -> CareerProgressReport:
    rm, metrics = compute_user_progress_overview(db, user, roadmap_id)

    interviews = (
        db.execute(
            select(InterviewSession)
            .where(InterviewSession.user_id == user.id, InterviewSession.status == "completed")
            .order_by(InterviewSession.completed_at.desc())
            .limit(6)
        )
        .scalars()
        .all()
    )
    interview_summary = [
        {
            "target_role": s.target_role,
            "total_score": s.total_score,
            "weak_areas": (s.final_report or {}).get("weak_areas", []),
        }
        for s in interviews
    ]

    missing_skills = list(rm.goal.target_skills or [])
    analysis, model_name = analyze_career_progress(
        target_role=rm.target_role,
        snapshot_metrics=metrics,
        interview_summary=interview_summary,
        missing_skills=missing_skills,
        client=gemini_client,
    )
    report = CareerProgressReport(
        user_id=user.id,
        roadmap_id=rm.id,
        snapshot_metrics=metrics,
        ai_analysis=analysis.model_dump(),
        model_name=model_name,
        prompt_version=ROADMAP_PROMPT_VERSION,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def list_progress_reports(db: Session, user: User) -> list[CareerProgressReport]:
    return list(
        db.execute(
            select(CareerProgressReport)
            .where(CareerProgressReport.user_id == user.id)
            .order_by(CareerProgressReport.created_at.desc())
        )
        .scalars()
        .all()
    )


def list_skill_progress(db: Session, user: User) -> list[SkillProgress]:
    return list(
        db.execute(
            select(SkillProgress)
            .where(SkillProgress.user_id == user.id)
            .order_by(SkillProgress.skill_name.asc())
        )
        .scalars()
        .all()
    )


def update_self_reported_skill(
    db: Session, user: User, skill_name: str, self_reported_proficiency: str
) -> SkillProgress:
    sp = db.execute(
        select(SkillProgress).where(
            SkillProgress.user_id == user.id,
            func.lower(SkillProgress.skill_name) == skill_name.strip().lower(),
        )
    ).scalar_one_or_none()
    if sp is None:
        sp = SkillProgress(
            user_id=user.id,
            skill_name=skill_name.strip()[:120],
            initial_proficiency=self_reported_proficiency,
            self_reported_proficiency=self_reported_proficiency,
            ai_assessed_level=None,
            ai_evidence=[],
            related_completed_tasks=[],
            related_projects=[],
        )
    else:
        sp.self_reported_proficiency = self_reported_proficiency
    db.add(sp)
    db.commit()
    db.refresh(sp)
    return sp


# --- Recommendations (Projects & Verified Resources) ---

def get_project_recommendations_for_user(
    db: Session,
    user: User,
    *,
    goal_id: str | None = None,
    gemini_client: Any = None,
) -> ProjectRecommendationsDraft:
    if goal_id:
        goal = get_owned_goal(db, user, goal_id)
        target_role = goal.target_role
        current_skills = list(goal.current_skills or [])
        skill_gaps = [s for s in (goal.target_skills or []) if s not in current_skills]
    else:
        goals = list_career_goals(db, user)
        if not goals:
            raise NotFoundError("Create a career goal first to receive project recommendations")
        goal = goals[0]
        target_role = goal.target_role
        current_skills = list(goal.current_skills or [])
        skill_gaps = [s for s in (goal.target_skills or []) if s not in current_skills]

    interviews = (
        db.execute(
            select(InterviewSession)
            .where(InterviewSession.user_id == user.id, InterviewSession.status == "completed")
            .order_by(InterviewSession.completed_at.desc())
            .limit(3)
        )
        .scalars()
        .all()
    )
    weaknesses = [
        area
        for s in interviews
        for area in ((s.final_report or {}).get("weak_areas") or [])
    ]
    return recommend_career_projects(
        target_role=target_role,
        current_skills=current_skills,
        skill_gaps=skill_gaps,
        interview_weaknesses=weaknesses[:6],
        client=gemini_client,
    )


def add_verified_resource(
    db: Session,
    user: User,
    *,
    title: str,
    resource_type: str,
    url: str,
    provider: str,
    difficulty: str = "beginner",
    related_skill: str | None = None,
    task_id: str | None = None,
    relevance_reason: str = "",
) -> LearningResource:
    if not validate_resource_url(url):
        raise BadRequestError("Resource URL is invalid or uses a disallowed host/scheme")
    if task_id:
        task = db.execute(
            select(RoadmapTask).where(RoadmapTask.id == task_id, RoadmapTask.user_id == user.id)
        ).scalar_one_or_none()
        if task is None:
            raise NotFoundError("Roadmap task not found")
    row = LearningResource(
        user_id=user.id,
        task_id=task_id,
        title=title.strip()[:250],
        resource_type=resource_type.strip()[:50],
        url=url.strip()[:500],
        provider=provider.strip()[:120],
        difficulty=difficulty,
        related_skill=related_skill,
        relevance_reason=relevance_reason,
        is_verified=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def list_verified_resources(
    db: Session, user: User, skills: list[str] | None = None
) -> list[VerifiedResourceItem]:
    items = get_verified_official_resources(skills)
    user_rows = (
        db.execute(select(LearningResource).where(LearningResource.user_id == user.id))
        .scalars()
        .all()
    )
    for row in user_rows:
        if validate_resource_url(row.url):
            if not skills or any(
                (row.related_skill or "").lower() in s.lower() or s.lower() in (row.related_skill or "").lower()
                for s in skills
            ):
                items.append(
                    VerifiedResourceItem(
                        title=row.title,
                        resource_type=row.resource_type,
                        url=row.url,
                        provider=row.provider,
                        difficulty=row.difficulty,
                        related_skill=row.related_skill or "General",
                        relevance_reason=row.relevance_reason,
                        is_verified=row.is_verified,
                    )
                )
    return items
