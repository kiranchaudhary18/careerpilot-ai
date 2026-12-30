"""API routes for Career Goals, Personalized Roadmaps, Learning Planner, Progress & Recommendations."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.db.session import get_db
from app.models.career_roadmap import (
    CareerGoal,
    CareerProgressReport,
    CareerRoadmap,
    LearningSchedule,
    SkillProgress,
)
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.career_roadmap import (
    AddVerifiedResourceRequest,
    AnalyzeProgressRequest,
    CareerGoalCreate,
    CareerGoalResponse,
    CareerGoalUpdate,
    CareerRoadmapDetail,
    CareerRoadmapSummary,
    GenerateRoadmapRequest,
    GenerateScheduleRequest,
    LearningScheduleResponse,
    ProgressOverviewResponse,
    ProgressReportResponse,
    ProjectRecommendationsResponse,
    RoadmapTaskResponse,
    SkillProgressResponse,
    SkillProgressUpdateRequest,
    UpdateScheduleRequest,
    UpdateTaskProgressRequest,
    VerifiedResourcesResponse,
)
from app.services.career_roadmap_service import (
    add_verified_resource,
    compute_user_progress_overview,
    create_career_goal,
    delete_career_goal,
    generate_learning_schedule,
    generate_roadmap_for_goal,
    get_owned_goal,
    get_owned_roadmap,
    get_project_recommendations_for_user,
    get_roadmap_detail,
    list_career_goals,
    list_learning_schedule,
    list_progress_reports,
    list_roadmap_tasks,
    list_skill_progress,
    list_user_roadmaps,
    list_verified_resources,
    reschedule_learning_slot,
    run_and_store_progress_analysis,
    update_career_goal,
    update_self_reported_skill,
    update_task_progress,
)

router = APIRouter(prefix="/career", tags=["Career Roadmap & Progress"])


# --- Career Goals ---

@router.post("/goals", response_model=CareerGoalResponse, status_code=status.HTTP_201_CREATED)
def create_goal_endpoint(
    payload: CareerGoalCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CareerGoal:
    return create_career_goal(db, current_user, payload)


@router.get("/goals", response_model=list[CareerGoalResponse])
def list_goals_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[CareerGoal]:
    return list_career_goals(db, current_user)


@router.get("/goals/{goal_id}", response_model=CareerGoalResponse)
def get_goal_endpoint(
    goal_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CareerGoal:
    return get_owned_goal(db, current_user, goal_id)


@router.patch("/goals/{goal_id}", response_model=CareerGoalResponse)
def update_goal_endpoint(
    goal_id: str,
    payload: CareerGoalUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CareerGoal:
    return update_career_goal(db, current_user, goal_id, payload)


@router.delete("/goals/{goal_id}", response_model=MessageResponse)
def delete_goal_endpoint(
    goal_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    delete_career_goal(db, current_user, goal_id)
    return MessageResponse(status="success", message="Career goal deleted successfully")


# --- Roadmaps ---

@router.post("/roadmaps/generate", response_model=CareerRoadmapDetail, status_code=status.HTTP_201_CREATED)
def generate_roadmap_endpoint(
    payload: GenerateRoadmapRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CareerRoadmapDetail:
    return generate_roadmap_for_goal(
        db,
        current_user,
        goal_id=payload.goal_id,
        resume_id=payload.resume_id,
        job_id=payload.job_id,
        use_knowledge_base=payload.use_knowledge_base,
    )


@router.get("/roadmaps", response_model=list[CareerRoadmapSummary])
def list_roadmaps_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[CareerRoadmap]:
    return list_user_roadmaps(db, current_user)


@router.get("/roadmaps/{roadmap_id}", response_model=CareerRoadmapDetail)
def get_roadmap_endpoint(
    roadmap_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CareerRoadmapDetail:
    return get_roadmap_detail(db, current_user, roadmap_id)


@router.post("/roadmaps/{roadmap_id}/regenerate", response_model=CareerRoadmapDetail, status_code=status.HTTP_201_CREATED)
def regenerate_roadmap_endpoint(
    roadmap_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CareerRoadmapDetail:
    rm = get_owned_roadmap(db, current_user, roadmap_id)
    return generate_roadmap_for_goal(
        db,
        current_user,
        goal_id=rm.goal_id,
        resume_id=rm.resume_id,
        job_id=rm.job_id,
    )


# --- Tasks & Learning Schedule ---

@router.get("/roadmaps/{roadmap_id}/tasks", response_model=list[RoadmapTaskResponse])
def list_tasks_endpoint(
    roadmap_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[RoadmapTaskResponse]:
    return list_roadmap_tasks(db, current_user, roadmap_id)


@router.patch("/tasks/{task_id}/progress", response_model=RoadmapTaskResponse)
def update_task_progress_endpoint(
    task_id: str,
    payload: UpdateTaskProgressRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> RoadmapTaskResponse:
    return update_task_progress(
        db,
        current_user,
        task_id,
        status=payload.status,
        actual_hours_spent=payload.actual_hours_spent,
        notes=payload.notes,
        feedback=payload.feedback,
    )


@router.get("/learning/schedule", response_model=list[LearningScheduleResponse])
def list_schedule_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    roadmap_id: str | None = Query(default=None),
) -> list[LearningSchedule]:
    return list_learning_schedule(db, current_user, roadmap_id=roadmap_id)


@router.post("/learning/schedule/generate", response_model=list[LearningScheduleResponse], status_code=status.HTTP_201_CREATED)
def generate_schedule_endpoint(
    payload: GenerateScheduleRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[LearningSchedule]:
    return generate_learning_schedule(
        db,
        current_user,
        roadmap_id=payload.roadmap_id,
        start_date=payload.start_date,
        rest_weekdays=payload.rest_weekdays,
    )


@router.patch("/learning/schedule/{schedule_id}", response_model=LearningScheduleResponse)
def reschedule_endpoint(
    schedule_id: str,
    payload: UpdateScheduleRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> LearningSchedule:
    return reschedule_learning_slot(
        db,
        current_user,
        schedule_id,
        scheduled_date=payload.scheduled_date,
        planned_hours=payload.planned_hours,
        priority=payload.priority,
        status=payload.status,
    )


# --- Progress & Skill Mastery ---

@router.get("/progress", response_model=ProgressOverviewResponse)
def progress_overview_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    roadmap_id: str | None = Query(default=None),
) -> ProgressOverviewResponse:
    rm, metrics = compute_user_progress_overview(db, current_user, roadmap_id=roadmap_id)
    return ProgressOverviewResponse(roadmap_id=rm.id, target_role=rm.target_role, metrics=metrics)


@router.get("/progress/skills", response_model=list[SkillProgressResponse])
def list_skills_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[SkillProgress]:
    return list_skill_progress(db, current_user)


@router.patch("/progress/skills/{skill_name}", response_model=SkillProgressResponse)
def update_skill_endpoint(
    skill_name: str,
    payload: SkillProgressUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SkillProgress:
    return update_self_reported_skill(db, current_user, skill_name, payload.self_reported_proficiency)


@router.get("/progress/reports", response_model=list[ProgressReportResponse])
def list_reports_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[CareerProgressReport]:
    return list_progress_reports(db, current_user)


@router.post("/progress/analyze", response_model=ProgressReportResponse, status_code=status.HTTP_201_CREATED)
def analyze_progress_endpoint(
    payload: AnalyzeProgressRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CareerProgressReport:
    return run_and_store_progress_analysis(db, current_user, roadmap_id=payload.roadmap_id)


# --- Recommendations ---

@router.get("/recommendations/projects", response_model=ProjectRecommendationsResponse)
def project_recommendations_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    goal_id: str | None = Query(default=None),
) -> ProjectRecommendationsResponse:
    result = get_project_recommendations_for_user(db, current_user, goal_id=goal_id)
    return ProjectRecommendationsResponse(**result.model_dump())


@router.get("/recommendations/resources", response_model=VerifiedResourcesResponse)
def resource_recommendations_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    skill: list[str] | None = Query(default=None),
) -> VerifiedResourcesResponse:
    items = list_verified_resources(db, current_user, skills=skill)
    return VerifiedResourcesResponse(items=items, total=len(items))


@router.post("/recommendations/resources", response_model=VerifiedResourcesResponse, status_code=status.HTTP_201_CREATED)
def add_resource_endpoint(
    payload: AddVerifiedResourceRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> VerifiedResourcesResponse:
    add_verified_resource(
        db,
        current_user,
        title=payload.title,
        resource_type=payload.resource_type,
        url=payload.url,
        provider=payload.provider,
        difficulty=payload.difficulty,
        related_skill=payload.related_skill,
        task_id=payload.task_id,
        relevance_reason=payload.relevance_reason,
    )
    items = list_verified_resources(db, current_user, skills=[payload.related_skill] if payload.related_skill else None)
    return VerifiedResourcesResponse(items=items, total=len(items))
