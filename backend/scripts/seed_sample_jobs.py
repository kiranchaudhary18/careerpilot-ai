"""Idempotent seed script inserting clearly labeled SYNTHETIC sample job listings.

Note: All entries below are fictional placeholder listings created solely for
local development and testing — NOT real vacancies or scraped company data.

Usage (from backend/):
  python -m scripts.seed_sample_jobs
"""

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.job import Job
from app.schemas.job import JobCreateRequest
from app.services.job_service import ensure_job_embedding
from app.ai.services.embedding_service import get_embedding_config

SYNTHETIC_SAMPLE_JOBS: list[dict] = [
    {
        "title": "Senior Backend Engineer (Python / FastAPI) [Synthetic]",
        "company_name": "Northstar Cloud Labs (Synthetic)",
        "company_description": "Fictional cloud SaaS company used for CareerPilot AI development.",
        "location": "Remote, US",
        "employment_type": "Full-time",
        "experience_min": 3.0,
        "experience_max": 6.0,
        "salary_min": 140000,
        "salary_max": 175000,
        "description": "Design and scale multi-tenant APIs using Python, FastAPI, PostgreSQL, and Docker.",
        "responsibilities": [
            "Build high-throughput REST APIs with FastAPI and SQLAlchemy.",
            "Optimize PostgreSQL queries, indexing, and migrations.",
            "Containerize services with Docker and collaborate with frontend squads.",
        ],
        "required_skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "REST APIs"],
        "preferred_skills": ["Redis", "AWS", "pgvector", "Pytest"],
        "education_requirements": "Bachelor's degree in Computer Science or equivalent.",
        "source": "synthetic_sample",
        "is_active": True,
    },
    {
        "title": "Frontend Developer (React / Next.js) [Synthetic]",
        "company_name": "Veridian Interface Studio (Synthetic)",
        "company_description": "Fictional software studio used for CareerPilot AI development.",
        "location": "San Francisco, CA",
        "employment_type": "Full-time",
        "experience_min": 2.0,
        "experience_max": 5.0,
        "salary_min": 125000,
        "salary_max": 155000,
        "description": "Craft responsive SaaS web interfaces using React, Next.js App Router, TypeScript, and Tailwind CSS.",
        "responsibilities": [
            "Build reusable accessible React component libraries.",
            "Integrate frontend screens with FastAPI REST endpoints.",
            "Optimize web performance and Core Web Vitals.",
        ],
        "required_skills": ["React", "Next.js", "TypeScript", "Tailwind CSS"],
        "preferred_skills": ["Playwright", "Storybook", "REST APIs"],
        "education_requirements": "Bachelor's degree or equivalent practical experience.",
        "source": "synthetic_sample",
        "is_active": True,
    },
    {
        "title": "Python Developer Internship (Freshers) [Synthetic]",
        "company_name": "Harbor Learning Systems (Synthetic)",
        "company_description": "Fictional EdTech organization used for CareerPilot AI development.",
        "location": "Remote",
        "employment_type": "Internship",
        "experience_min": 0.0,
        "experience_max": 1.0,
        "salary_min": 24000,
        "salary_max": 36000,
        "description": "Remote internship for students and fresh graduates eager to learn Python APIs, SQL, and automated testing.",
        "responsibilities": [
            "Assist backend engineers with Python scripts and API endpoints.",
            "Write unit tests using Pytest and document endpoints.",
        ],
        "required_skills": ["Python", "SQL", "Git"],
        "preferred_skills": ["FastAPI", "PostgreSQL", "Pytest"],
        "education_requirements": "Currently pursuing or completed Bachelor's degree.",
        "source": "synthetic_sample",
        "is_active": True,
    },
    {
        "title": "Entry-Level AI Engineer [Synthetic]",
        "company_name": "Meridian Applied AI (Synthetic)",
        "company_description": "Fictional AI research startup used for CareerPilot AI development.",
        "location": "Austin, TX",
        "employment_type": "Full-time",
        "experience_min": 0.0,
        "experience_max": 2.0,
        "salary_min": 95000,
        "salary_max": 120000,
        "description": "Build document intelligence pipelines, semantic search, and evaluation suites using Python and machine learning fundamentals.",
        "responsibilities": [
            "Implement text extraction, embeddings, and vector similarity search.",
            "Evaluate model extraction accuracy and prompt safety.",
        ],
        "required_skills": ["Python", "Machine Learning", "SQL"],
        "preferred_skills": ["FastAPI", "PostgreSQL", "pgvector", "Docker"],
        "education_requirements": "Bachelor's degree in Computer Science, Data Science, or related field.",
        "source": "synthetic_sample",
        "is_active": True,
    },
    {
        "title": "Full-Stack Product Engineer [Synthetic]",
        "company_name": "Kestrel Workspace (Synthetic)",
        "company_description": "Fictional B2B SaaS platform used for CareerPilot AI development.",
        "location": "New York, NY",
        "employment_type": "Full-time",
        "experience_min": 3.0,
        "experience_max": 5.0,
        "salary_min": 135000,
        "salary_max": 165000,
        "description": "Own end-to-end SaaS features spanning React/TypeScript UIs and Python/PostgreSQL backend APIs.",
        "responsibilities": [
            "Ship customer-facing features from database migration to React UI.",
            "Maintain API contracts, testing suites, and deployment pipelines.",
        ],
        "required_skills": ["Python", "React", "TypeScript", "PostgreSQL"],
        "preferred_skills": ["FastAPI", "Next.js", "Docker", "AWS"],
        "education_requirements": "Bachelor's degree in Computer Science or equivalent.",
        "source": "synthetic_sample",
        "is_active": True,
    },
]


def seed_jobs() -> None:
    db = SessionLocal()
    emb_cfg = get_embedding_config("job")
    created = 0
    embedded = 0
    try:
        for raw in SYNTHETIC_SAMPLE_JOBS:
            payload = JobCreateRequest(**raw)
            existing = db.execute(
                select(Job).where(
                    Job.title == payload.title,
                    Job.company_name == payload.company_name,
                )
            ).scalar_one_or_none()
            if existing is None:
                job = Job(**payload.model_dump())
                db.add(job)
                db.commit()
                db.refresh(job)
                created += 1
            else:
                job = existing

            if emb_cfg.is_configured:
                ensure_job_embedding(db, job)
                embedded += 1

        print(
            f"Seed complete: {created} new synthetic job(s) created, "
            f"{embedded} job embedding(s) ensured (Gemini configured={emb_cfg.is_configured})."
        )
    finally:
        db.close()


if __name__ == "__main__":
    seed_jobs()
