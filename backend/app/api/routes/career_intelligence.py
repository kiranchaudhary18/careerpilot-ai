"""API routes for Unified Career Profile, Readiness, Recommendations, Comparisons, Reviews & Milestones."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.db.session import get_db
from app.models.career_intelligence import (
    CareerMilestone,
    CareerRecommendation,
    WeeklyCareerReview,
)
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.career_intelligence import (
    CareerMilestoneResponse,
    CareerRecommendationResponse,
    ComparePathsRequest,
    ComparePathsResponse,
    MilestoneCreateRequest,
    MilestoneUpdateRequest,
    ProfileResponse,
    ReadinessRequest,
    ReadinessResponse,
    RecommendationUpdateRequest,
    WeeklyCareerReviewResponse,
    WeeklyReviewRequest,
)
from app.services.career_intelligence_service import (
    assess_user_readiness,
    build_unified_career_profile,
    compare_user_career_paths,
    create_milestone,
    create_weekly_career_review,
    delete_milestone,
    generate_proactive_recommendations,
    list_milestones,
    list_user_recommendations,
    list_weekly_reviews,
    update_milestone,
    update_recommendation_status,
)

router = APIRouter(prefix="/career", tags=["Career Intelligence & Mentor"])


@router.get("/intelligence/profile", response_model=ProfileResponse)
def get_intelligence_profile_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ProfileResponse:
    profile = build_unified_career_profile(db, current_user)
    return ProfileResponse(**profile.model_dump())


@router.post("/intelligence/readiness", response_model=ReadinessResponse)
def assess_readiness_endpoint(
    payload: ReadinessRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ReadinessResponse:
    result = assess_user_readiness(
        db,
        current_user,
        target_role=payload.target_role,
        resume_id=payload.resume_id,
        job_id=payload.job_id,
        required_skills=payload.required_skills,
        preferred_skills=payload.preferred_skills,
        required_experience_min=payload.required_experience_min,
    )
    return ReadinessResponse(**result.model_dump())


@router.get("/intelligence/recommendations", response_model=list[CareerRecommendationResponse])
def list_recommendations_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    status_filter: str | None = Query(default=None, alias="status"),
) -> list[CareerRecommendation]:
    return list_user_recommendations(db, current_user, status=status_filter)


@router.post("/intelligence/recommendations/generate", response_model=list[CareerRecommendationResponse])
def generate_recommendations_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[CareerRecommendation]:
    return generate_proactive_recommendations(db, current_user)


@router.patch("/intelligence/recommendations/{recommendation_id}", response_model=CareerRecommendationResponse)
def update_recommendation_endpoint(
    recommendation_id: str,
    payload: RecommendationUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CareerRecommendation:
    return update_recommendation_status(db, current_user, recommendation_id, payload.status)


@router.post("/intelligence/compare-paths", response_model=ComparePathsResponse)
def compare_paths_endpoint(
    payload: ComparePathsRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ComparePathsResponse:
    result = compare_user_career_paths(
        db,
        current_user,
        path_a_name=payload.path_a_name,
        path_a_skills=payload.path_a_skills,
        path_b_name=payload.path_b_name,
        path_b_skills=payload.path_b_skills,
        resume_id=payload.resume_id,
    )
    return ComparePathsResponse(**result.model_dump())


@router.post(
    "/intelligence/weekly-review",
    response_model=WeeklyCareerReviewResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_weekly_review_endpoint(
    payload: WeeklyReviewRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> WeeklyCareerReview:
    return create_weekly_career_review(
        db,
        current_user,
        period_start=payload.period_start,
        period_end=payload.period_end,
    )


@router.get("/intelligence/weekly-reviews", response_model=list[WeeklyCareerReviewResponse])
def list_weekly_reviews_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[WeeklyCareerReview]:
    return list_weekly_reviews(db, current_user)


@router.post("/milestones", response_model=CareerMilestoneResponse, status_code=status.HTTP_201_CREATED)
def create_milestone_endpoint(
    payload: MilestoneCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CareerMilestone:
    return create_milestone(
        db,
        current_user,
        title=payload.title,
        description=payload.description,
        category=payload.category,
        goal_id=payload.goal_id,
        roadmap_task_id=payload.roadmap_task_id,
        evidence=payload.evidence,
    )


@router.get("/milestones", response_model=list[CareerMilestoneResponse])
def list_milestones_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[CareerMilestone]:
    return list_milestones(db, current_user)


@router.patch("/milestones/{milestone_id}", response_model=CareerMilestoneResponse)
def update_milestone_endpoint(
    milestone_id: str,
    payload: MilestoneUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CareerMilestone:
    return update_milestone(
        db,
        current_user,
        milestone_id,
        title=payload.title,
        description=payload.description,
        status=payload.status,
        evidence=payload.evidence,
    )


@router.delete("/milestones/{milestone_id}", response_model=MessageResponse)
def delete_milestone_endpoint(
    milestone_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    delete_milestone(db, current_user, milestone_id)
    return MessageResponse(status="success", message="Milestone deleted successfully")
