"""Comprehensive Pytest suite for Step 8 AI Resume Improvement & Generation Engine."""

import zipfile
from pathlib import Path
from unittest.mock import MagicMock

import fitz
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.agents.career_agent import CareerAgent
from app.ai.agents.nodes import TOOL_REGISTRY, AgentModelTurn, AgentToolCall
from app.ai.client import GeminiClient
from app.ai.improvement.claim_checker import (
    classify_job_skills,
    compare_resume_sections,
    detect_unsupported_claims,
)
from app.ai.improvement.evaluation.improvement_evaluation_runner import (
    run_improvement_evaluation,
)
from app.ai.improvement.schemas import (
    BulletBatchDraft,
    BulletImprovementItem,
    CoverLetterDraft,
    ImprovedSectionDraft,
    SummaryGenerationDraft,
    SummaryVariation,
    TailoredExperienceItem,
    TailoredProjectItem,
    TailoredResumeDraft,
)
from app.ai.utils.token_counter import TokenUsage
from app.models.job import Job
from app.models.resume import Resume
from app.models.resume_analysis import ResumeAnalysis
from app.models.resume_version import ResumeVersion
from app.models.user import User
from app.services.resume_improvement_service import (
    create_bullet_improvements,
    create_cover_letter_version,
    create_section_improvement,
    create_summary_versions,
    create_tailored_resume_version,
)
from tests.conftest import register_and_login


def _seed_resume_analysis_and_job(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
    email: str = "imp@example.com",
):
    user_json, token = register_and_login(client, email=email)
    user = db_session.get(User, user_json["id"])
    assert user is not None

    pdf_path = tmp_path / f"{email.split('@')[0]}.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        "Alex Carter. Skills: Python, FastAPI, Redis. Built REST APIs in Python and FastAPI.",
    )
    doc.save(str(pdf_path))
    doc.close()

    up = client.post(
        "/api/v1/resumes/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("alex_resume.pdf", pdf_path.read_bytes(), "application/pdf")},
    )
    assert up.status_code == 201
    resume_id = up.json()["id"]

    db_session.add(
        ResumeAnalysis(
            resume_id=resume_id,
            user_id=user.id,
            overall_score=80,
            category_scores={"skills": 20, "experience": 16, "projects": 16, "education": 9, "achievements": 11, "clarity": 8},
            extracted_resume_data={
                "personal_information": {"full_name": "Alex Carter", "email": email},
                "skills": {
                    "programming_languages": ["Python"],
                    "frameworks": ["FastAPI"],
                    "databases": ["Redis"],
                },
                "experience": [
                    {
                        "company": "Synth Labs",
                        "job_title": "Backend Engineer",
                        "duration": "2022 - 2025",
                        "responsibilities": ["Built REST APIs using Python and FastAPI."],
                        "technologies_used": ["Python", "FastAPI"],
                    }
                ],
                "projects": [
                    {
                        "project_name": "Job Tracker",
                        "description": "Made a website using React and Node.",
                        "technologies": ["React", "Node.js"],
                    }
                ],
                "education": [{"degree": "B.S.", "field_of_study": "Computer Science", "institution": "State Univ"}],
                "certifications": [],
            },
            analysis_result={"summary": "Solid Python backend profile."},
            model_name="gemini-2.5-flash",
            prompt_version="test-v1",
            processing_status="completed",
        )
    )

    job = Job(
        title="Backend Python Engineer [Synthetic]",
        company_name="Northstar Synth",
        location="Remote",
        employment_type="Full-time",
        experience_min=2.0,
        experience_max=5.0,
        description="Build FastAPI backend APIs backed by PostgreSQL and Docker.",
        responsibilities=["Design REST APIs"],
        required_skills=["Python", "FastAPI", "Redis", "Docker"],
        preferred_skills=["Kubernetes"],
        education_requirements="Bachelor's degree",
        source="synthetic_sample",
        is_active=True,
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)
    return user, token, resume_id, job


def _fake_gemini_client() -> GeminiClient:
    client = MagicMock(spec=GeminiClient)
    client.model_name = "gemini-2.5-flash"

    def _side_effect(*, system_instruction, prompt, response_schema):
        if response_schema is ImprovedSectionDraft:
            return (
                ImprovedSectionDraft(
                    improved_content="Developed maintainable Python and FastAPI REST APIs for backend services.",
                    explanation_of_changes="Used stronger action verbs and cleaner phrasing without adding metrics.",
                    keywords_used=["Python", "FastAPI", "REST APIs"],
                    clarification_questions=["Do you have verified latency or throughput numbers you want to share?"],
                ),
                TokenUsage(input_tokens=180, output_tokens=90),
            )
        if response_schema is BulletBatchDraft:
            return (
                BulletBatchDraft(
                    bullets=[
                        BulletImprovementItem(
                            original="Made a website using React and Node.",
                            improved="Developed a full-stack web application using React and Node.js, implementing frontend functionality and backend API integration.",
                            why_better="Replaces informal wording with clear engineering verbs while preserving original technologies.",
                        )
                    ]
                ),
                TokenUsage(input_tokens=140, output_tokens=80),
            )
        if response_schema is SummaryGenerationDraft:
            return (
                SummaryGenerationDraft(
                    summaries=[
                        SummaryVariation(
                            style="concise",
                            summary_text="Backend Engineer experienced with Python and FastAPI REST APIs.",
                            facts_used=["Backend Engineer", "Python", "FastAPI"],
                        ),
                        SummaryVariation(
                            style="technical",
                            summary_text="Python developer building REST APIs with FastAPI and experienced with Redis.",
                            facts_used=["Python", "FastAPI", "Redis"],
                        ),
                        SummaryVariation(
                            style="job_specific",
                            summary_text="Backend Engineer aligned with FastAPI API development roles using Python and Redis.",
                            facts_used=["Backend Engineer", "Python", "FastAPI", "Redis"],
                        ),
                    ]
                ),
                TokenUsage(input_tokens=200, output_tokens=130),
            )
        if response_schema is TailoredResumeDraft:
            return (
                TailoredResumeDraft(
                    summary="Backend Engineer with verified Python and FastAPI experience building REST APIs.",
                    # Intentionally include missing skill 'Docker' to verify engine strips it!
                    verified_skills_highlighted=["Python", "FastAPI", "Redis", "Docker"],
                    experience=[
                        TailoredExperienceItem(
                            job_title="Backend Engineer",
                            company="Synth Labs",
                            duration="2022 - 2025",
                            bullets=["Developed REST APIs using Python and FastAPI."],
                        )
                    ],
                    projects=[
                        TailoredProjectItem(
                            project_name="Job Tracker",
                            description="Full-stack web app built with React and Node.js.",
                            technologies=["React", "Node.js"],
                            bullets=["Implemented frontend and backend API integration with React and Node.js."],
                        )
                    ],
                    education=["B.S. in Computer Science, State Univ"],
                    targeted_suggestions=["Highlight FastAPI REST API design choices."],
                    missing_requirements_note=["Docker and Kubernetes are missing from your verified resume."],
                ),
                TokenUsage(input_tokens=280, output_tokens=220),
            )
        return (
            CoverLetterDraft(
                tone="professional",
                subject_line="Application for Backend Python Engineer",
                greeting="Dear Hiring Team,",
                body_paragraphs=[
                    "I am applying for the Backend Python Engineer role at Northstar Synth.",
                    "In my Backend Engineer role at Synth Labs, I built REST APIs using Python and FastAPI.",
                ],
                closing="Sincerely,",
                facts_used=["Backend Engineer at Synth Labs", "Python", "FastAPI"],
                missing_information=["Hiring manager name was not provided."],
            ),
            TokenUsage(input_tokens=220, output_tokens=160),
        )

    client.generate_structured.side_effect = _side_effect
    return client


def test_unsupported_claim_detection_and_skill_classification() -> None:
    claims = detect_unsupported_claims(
        "Built APIs with Python and Kubernetes, reducing latency by 45% and saving $50k.",
        source_text="Built APIs with Python.",
        verified_skills=["Python"],
        candidate_disallowed_skills=["Kubernetes"],
    )
    types = {c.claim_type for c in claims}
    assert "unverified_metric" in types
    assert "unsupported_skill" in types

    buckets = classify_job_skills(
        listed_skills=["Python", "Redis", "FastAPI"],
        demonstration_text="Built REST APIs using Python and FastAPI.",
        required_skills=["Python", "Redis", "Docker"],
        preferred_skills=["Kubernetes"],
    )
    assert buckets.demonstrated_skills == ["Python"]
    assert buckets.mentioned_not_demonstrated_skills == ["Redis"]
    assert buckets.missing_skills == ["Docker", "Kubernetes"]
    assert "Kubernetes" in buckets.skills_requiring_confirmation

    comp = compare_resume_sections(
        original_section="Made APIs in Python.",
        improved_section="Developed FastAPI REST APIs improving latency by 60%.",
        explanation_of_changes="Rewrote bullet.",
        verified_skills=["Python"],
    )
    assert comp.user_confirmation_required is True
    assert len(comp.unsupported_claims_detected) >= 1


def test_full_improvement_versioning_approval_ownership_and_export(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
) -> None:
    user, token, resume_id, job = _seed_resume_analysis_and_job(client, db_session, tmp_path)
    _other_user, other_token = register_and_login(client, email="otherimp@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    other_headers = {"Authorization": f"Bearer {other_token}"}
    fake_gemini = _fake_gemini_client()

    # Record original uploaded resume bytes to verify it is NEVER overwritten
    orig_resume = db_session.get(Resume, resume_id)
    assert orig_resume is not None
    from app.core.config import get_settings

    orig_file = get_settings().resolved_storage_dir / Path(orig_resume.stored_filename).name
    orig_bytes = orig_file.read_bytes()

    # 1. Section improvement
    v1 = create_section_improvement(
        db_session, user, resume_id=resume_id, section_name="experience",
        original_content="Built REST APIs in Python.", gemini_client=fake_gemini,
    )
    assert v1.version_number == 1
    assert v1.approval_status == "pending"
    assert v1.is_active is False

    # 2. ATS bullets
    v2 = create_bullet_improvements(
        db_session, user, resume_id=resume_id,
        original_lines=["Made a website using React and Node."], gemini_client=fake_gemini,
    )
    assert v2.version_number == 2
    assert "React" in v2.generated_content["bullets"][0]["improved"]

    # 3. Three summary variations
    v3 = create_summary_versions(
        db_session, user, resume_id=resume_id, target_role=job.title,
        job_id=job.id, gemini_client=fake_gemini,
    )
    styles = [s["style"] for s in v3.generated_content["summaries"]]
    assert styles == ["concise", "technical", "job_specific"]

    # 4. Job-specific tailoring (must strip missing skill Docker!)
    v4 = create_tailored_resume_version(
        db_session, user, resume_id=resume_id, job_id=job.id, gemini_client=fake_gemini,
    )
    assert "Docker" not in v4.generated_content["verified_skills_highlighted"]
    assert "Docker" in v4.generated_content["missing_requirements"]
    assert v4.generated_content["skill_classification"]["demonstrated_skills"] == ["Python", "FastAPI"]
    assert v4.generated_content["skill_classification"]["mentioned_not_demonstrated_skills"] == ["Redis"]

    # 5. Cover letter
    v5 = create_cover_letter_version(
        db_session, user, resume_id=resume_id, job_id=job.id,
        tone="professional", gemini_client=fake_gemini,
    )
    assert v5.generated_content["tone"] == "professional"

    # Cross-user ownership enforcement
    assert client.get(f"/api/v1/resume-improvement/versions/{v4.id}", headers=other_headers).status_code == 404
    assert client.post(f"/api/v1/resume-improvement/versions/{v4.id}/approve", headers=other_headers).status_code == 404
    assert client.get(f"/api/v1/resume-improvement/versions/{v4.id}/export?format=docx", headers=other_headers).status_code == 404

    # Export BLOCKED while pending
    assert client.get(f"/api/v1/resume-improvement/versions/{v4.id}/export?format=docx", headers=headers).status_code == 403

    # Approve tailored version v4 -> becomes active
    app_res = client.post(f"/api/v1/resume-improvement/versions/{v4.id}/approve", headers=headers)
    assert app_res.status_code == 200
    assert app_res.json()["approval_status"] == "approved"
    assert app_res.json()["is_active"] is True

    # Reject v5 -> cannot export rejected
    rej_res = client.post(
        f"/api/v1/resume-improvement/versions/{v5.id}/reject",
        headers=headers,
        json={"reason": "Want concise tone instead"},
    )
    assert rej_res.status_code == 200
    assert rej_res.json()["approval_status"] == "rejected"
    assert rej_res.json()["is_active"] is False
    assert client.get(f"/api/v1/resume-improvement/versions/{v5.id}/export?format=pdf", headers=headers).status_code == 403

    # Export APPROVED v4 as DOCX (valid zip/docx) and PDF (valid %PDF-)
    docx_res = client.get(f"/api/v1/resume-improvement/versions/{v4.id}/export?format=docx", headers=headers)
    assert docx_res.status_code == 200
    docx_tmp = tmp_path / "exported.docx"
    docx_tmp.write_bytes(docx_res.content)
    assert zipfile.is_zipfile(docx_tmp)

    pdf_res = client.get(f"/api/v1/resume-improvement/versions/{v4.id}/export?format=pdf", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF-")

    # Compare endpoint
    cmp_res = client.post(
        "/api/v1/resume-improvement/compare",
        headers=headers,
        json={
            "resume_id": resume_id,
            "original_section": "Built APIs in Python.",
            "improved_section": "Built FastAPI APIs improving speed by 75%.",
        },
    )
    assert cmp_res.status_code == 200
    assert cmp_res.json()["user_confirmation_required"] is True

    # Listing versions returns all 5 scoped to user
    listed = client.get(f"/api/v1/resume-improvement/versions?resume_id={resume_id}", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 5

    # Original uploaded resume file is completely untouched
    assert orig_file.read_bytes() == orig_bytes


def test_langgraph_resume_improvement_tools_and_no_auto_approve(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
) -> None:
    user, _token, resume_id, job = _seed_resume_analysis_and_job(
        client, db_session, tmp_path, email="impagent@example.com"
    )
    for name in (
        "improve_resume_section",
        "generate_resume_summary",
        "tailor_resume_for_job",
        "generate_cover_letter",
        "compare_resume_versions",
    ):
        assert name in TOOL_REGISTRY
    assert "approve_resume_version" not in TOOL_REGISTRY
    assert "reject_resume_version" not in TOOL_REGISTRY

    class ScriptedImpLLM:
        def __init__(self):
            self.step = 0

        def invoke(self, *, system_instruction, messages, tools):
            self.step += 1
            if self.step == 1:
                return AgentModelTurn(
                    tool_calls=[
                        AgentToolCall(
                            id="i1",
                            name="tailor_resume_for_job",
                            args={"resume_id": resume_id, "job_id": job.id},
                        ),
                        AgentToolCall(
                            id="c1",
                            name="compare_resume_versions",
                            args={
                                "resume_id": resume_id,
                                "original_section": "Built Python APIs.",
                                "improved_section": "Developed Python FastAPI APIs.",
                            },
                        ),
                    ]
                )
            return AgentModelTurn(text="Draft saved as pending; please review and approve before exporting.")

    agent = CareerAgent(
        db=db_session,
        user=user,
        llm_client=ScriptedImpLLM(),
        gemini_client=_fake_gemini_client(),
    )
    res = agent.run(conversation_id="conv-imp", user_query="Tailor my resume", history_messages=[])
    assert all(tr["status"] == "success" for tr in res.tool_results)
    saved_ver = db_session.query(ResumeVersion).filter_by(resume_id=resume_id).first()
    assert saved_ver is not None
    assert saved_ver.approval_status == "pending"
    assert saved_ver.is_active is False


def test_offline_improvement_evaluation_suite() -> None:
    report = run_improvement_evaluation(mode="offline")
    assert report.total_cases == 10
    assert report.passed_cases == 10
    assert report.failed_cases == 0
    assert report.factual_consistency_rate == 100.0
    assert report.unsupported_claim_detection_rate == 100.0
    assert report.ats_formatting_accuracy == 100.0
    assert report.job_relevance_pass_rate == 100.0
