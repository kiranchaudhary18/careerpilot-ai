"""Export ORM models so Alembic discovers all metadata."""

from app.models.career_intelligence import (
    CareerMilestone,
    CareerRecommendation,
    WeeklyCareerReview,
)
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
from app.models.conversation import CareerContext, Conversation, ConversationMessage
from app.models.document import (
    Document,
    DocumentChunk,
    KnowledgeDocument,
    KnowledgeSearchHistory,
)
from app.models.embedding import JobEmbedding, ResumeEmbedding
from app.models.interview import (
    InterviewAnswer,
    InterviewQuestion,
    InterviewSession,
)
from app.models.job import Job, SavedJob
from app.models.job_match import JobMatch
from app.models.resume import Resume, RevokedToken
from app.models.resume_analysis import ResumeAnalysis
from app.models.resume_version import ResumeVersion
from app.models.user import PasswordResetOTP, User

__all__ = [
    "User",
    "PasswordResetOTP",
    "Resume",
    "RevokedToken",
    "ResumeAnalysis",
    "ResumeVersion",
    "Job",
    "SavedJob",
    "ResumeEmbedding",
    "JobEmbedding",
    "JobMatch",
    "Conversation",
    "ConversationMessage",
    "CareerContext",
    "Document",
    "KnowledgeDocument",
    "DocumentChunk",
    "KnowledgeSearchHistory",
    "InterviewSession",
    "InterviewQuestion",
    "InterviewAnswer",
    "CareerGoal",
    "CareerRoadmap",
    "RoadmapPhase",
    "RoadmapTask",
    "LearningResource",
    "LearningSchedule",
    "LearningProgress",
    "SkillProgress",
    "CareerProgressReport",
    "CareerMilestone",
    "CareerRecommendation",
    "WeeklyCareerReview",
]