"""Modular AI Resume Improvement, Tailoring, Cover Letter, and Export Engine."""

from app.ai.improvement.claim_checker import (
    classify_job_skills,
    compare_resume_sections,
    detect_unsupported_claims,
)
from app.ai.improvement.engine import (
    generate_ats_bullets,
    generate_cover_letter,
    generate_professional_summaries,
    improve_resume_section,
    tailor_resume_for_job,
)
from app.ai.improvement.exporter import export_version_to_docx, export_version_to_pdf

__all__ = [
    "improve_resume_section",
    "generate_ats_bullets",
    "generate_professional_summaries",
    "tailor_resume_for_job",
    "generate_cover_letter",
    "compare_resume_sections",
    "detect_unsupported_claims",
    "classify_job_skills",
    "export_version_to_docx",
    "export_version_to_pdf",
]
