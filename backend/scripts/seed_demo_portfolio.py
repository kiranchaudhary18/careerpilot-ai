"""Safe, repeatable synthetic demo-data seeder for local portfolio demonstrations.

Usage (from backend/):
  python -m scripts.seed_demo_portfolio          # Idempotent create/skip
  python -m scripts.seed_demo_portfolio --clean  # Remove ONLY synthetic demo user/records

SAFETY:
- Refuses to run when APP_ENV=production.
- Uses synthetic non-real email (`demo.candidate@careerpilot.local`) only.
- Reuses `seed_sample_jobs` without duplicating or overwriting existing records.
"""

import argparse
from datetime import date, timedelta

from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.career_intelligence import CareerMilestone
from app.models.career_roadmap import CareerGoal
from app.models.job import Job
from app.models.user import User

DEMO_EMAIL = "demo.candidate@careerpilot.local"
DEMO_FULL_NAME = "Alex Demo Candidate [Synthetic]"


def seed_demo_data() -> None:
    settings = get_settings()
    if settings.app_env.lower() == "production":
        raise SystemExit("Refusing to seed synthetic demo data when APP_ENV=production.")

    db = SessionLocal()
    try:
        user = db.execute(select(User).where(User.email == DEMO_EMAIL)).scalar_one_or_none()
        if user is None:
            user = User(
                full_name=DEMO_FULL_NAME,
                email=DEMO_EMAIL,
                hashed_password=hash_password("DemoOnlyPass123!"),
                is_active=True,
                is_admin=False,
            )
            db.add(user)
            db.flush()
            print(f"Created synthetic demo user: {DEMO_EMAIL}")
        else:
            print(f"Synthetic demo user already exists: {DEMO_EMAIL}")

        existing_job = db.execute(
            select(Job).where(Job.source == "synthetic_sample").limit(1)
        ).scalar_one_or_none()
        if existing_job is None:
            db.add(
                Job(
                    title="Entry-Level AI & Backend Engineer [Synthetic Demo]",
                    company_name="Northstar Synthetic Labs",
                    location="Remote",
                    employment_type="Full-time",
                    experience_min=0.0,
                    experience_max=2.0,
                    description="Build Python, FastAPI, PostgreSQL, pgvector, and RAG services.",
                    responsibilities=["Implement REST APIs", "Maintain evaluation pipelines"],
                    required_skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
                    preferred_skills=["pgvector", "LangGraph"],
                    education_requirements="Bachelor's degree in CS or equivalent",
                    source="synthetic_sample",
                    is_active=True,
                )
            )
            print("Seeded synthetic sample job listing.")

        existing_goal = db.execute(
            select(CareerGoal).where(CareerGoal.user_id == user.id).limit(1)
        ).scalar_one_or_none()
        if existing_goal is None:
            goal = CareerGoal(
                user_id=user.id,
                target_role="AI Engineer",
                current_experience_level="beginner",
                current_skills=["Python", "FastAPI"],
                target_skills=["Python", "FastAPI", "PostgreSQL", "pgvector", "Docker"],
                weekly_hours=10.0,
                target_completion_date=date.today() + timedelta(days=60),
                preferred_language="Python",
            )
            db.add(goal)
            db.flush()
            db.add(
                CareerMilestone(
                    user_id=user.id,
                    goal_id=goal.id,
                    title="Ship first cited RAG API [Synthetic Demo]",
                    description="Build and evaluate a user-scoped document Q&A endpoint.",
                    category="project",
                    status="pending",
                    evidence=[],
                )
            )
            print("Seeded synthetic career goal and starter milestone.")

        db.commit()
    finally:
        db.close()


def clean_demo_data() -> None:
    settings = get_settings()
    if settings.app_env.lower() == "production":
        raise SystemExit("Refusing to delete demo data when APP_ENV=production.")

    db = SessionLocal()
    try:
        user = db.execute(select(User).where(User.email == DEMO_EMAIL)).scalar_one_or_none()
        if user is not None:
            db.delete(user)
            db.commit()
            print(f"Removed synthetic demo user and cascaded records: {DEMO_EMAIL}")
        else:
            print("No synthetic demo user found to clean.")
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="CareerPilot AI synthetic demo-data helper")
    parser.add_argument("--clean", action="store_true", help="Remove ONLY synthetic demo user records")
    args = parser.parse_args()
    if args.clean:
        clean_demo_data()
    else:
        seed_demo_data()


if __name__ == "__main__":
    main()
