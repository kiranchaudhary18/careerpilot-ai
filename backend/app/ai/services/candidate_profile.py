"""Builders for normalized CandidateProfile and canonical embedding text."""

import re
from datetime import datetime, timezone

from app.ai.schemas.job_matching import CandidateProfile
from app.models.job import Job

_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")
_INTERN_WORDS_RE = re.compile(r"\b(intern|internship|trainee|apprentice)\b", re.IGNORECASE)


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        cleaned = (item or "").strip()
        key = cleaned.lower()
        if cleaned and key not in seen:
            seen.add(key)
            result.append(cleaned)
    return result


def _estimate_duration_years(duration: str | None) -> float:
    """Conservatively parse year spans from a duration string like '2021 - 2024'."""
    if not duration:
        return 0.0
    years = [int(y) for y in _YEAR_RE.findall(duration)]
    if not years:
        return 0.0
    start = years[0]
    if "present" in duration.lower() or "current" in duration.lower():
        end = datetime.now(timezone.utc).year
    elif len(years) >= 2:
        end = years[-1]
    else:
        return 0.5
    if end < start:
        return 0.0
    return float(max(0.5 if end == start else end - start, 0.0))


def build_candidate_profile(
    extracted_resume_data: dict,
    *,
    career_interests: list[str] | None = None,
) -> CandidateProfile:
    """Construct a grounded CandidateProfile strictly from extracted resume JSON."""
    skills_block = extracted_resume_data.get("skills") or {}
    technical = _dedupe_preserve_order(
        list(skills_block.get("programming_languages") or [])
        + list(skills_block.get("frameworks") or [])
        + list(skills_block.get("libraries") or [])
        + list(skills_block.get("databases") or [])
        + list(skills_block.get("developer_tools") or [])
        + list(skills_block.get("cloud_technologies") or [])
        + list(skills_block.get("other_technical_skills") or [])
    )
    soft = _dedupe_preserve_order(list(skills_block.get("soft_skills") or []))

    all_experience = list(extracted_resume_data.get("experience") or [])
    full_time_entries: list[dict] = []
    internship_entries: list[dict] = []

    professional_years = 0.0
    for exp in all_experience:
        if not isinstance(exp, dict):
            continue
        title = str(exp.get("job_title") or "")
        if _INTERN_WORDS_RE.search(title):
            internship_entries.append(exp)
        else:
            full_time_entries.append(exp)
            professional_years += _estimate_duration_years(exp.get("duration"))
        for tech in exp.get("technologies_used") or []:
            if isinstance(tech, str):
                technical.append(tech)

    projects = [p for p in (extracted_resume_data.get("projects") or []) if isinstance(p, dict)]
    for proj in projects:
        for tech in proj.get("technologies") or []:
            if isinstance(tech, str):
                technical.append(tech)

    technical = _dedupe_preserve_order(technical)
    education = [e for e in (extracted_resume_data.get("education") or []) if isinstance(e, dict)]
    certifications = [
        c for c in (extracted_resume_data.get("certifications") or []) if isinstance(c, dict)
    ]

    estimated_years: float | None = None
    if full_time_entries:
        estimated_years = round(professional_years, 1)

    return CandidateProfile(
        technical_skills=technical,
        soft_skills=soft,
        experience_entries=full_time_entries,
        internship_entries=internship_entries,
        education=education,
        projects=projects,
        certifications=certifications,
        career_interests=_dedupe_preserve_order(career_interests or []),
        estimated_professional_years=estimated_years,
        has_internship_experience=bool(internship_entries),
        has_project_experience=bool(projects),
    )


def build_resume_embedding_text(profile: CandidateProfile) -> str:
    """Serialize a CandidateProfile into deterministic, privacy-conscious embedding text.

    Deliberately excludes personal identifiers (email, phone) from vector text.
    """
    sections: list[str] = []
    if profile.technical_skills:
        sections.append(f"Technical Skills: {', '.join(profile.technical_skills)}")
    if profile.soft_skills:
        sections.append(f"Soft Skills: {', '.join(profile.soft_skills)}")
    if profile.experience_entries:
        exp_lines = []
        for exp in profile.experience_entries:
            role = exp.get("job_title") or ""
            dur = exp.get("duration") or ""
            resp = "; ".join(exp.get("responsibilities") or [])
            ach = "; ".join(exp.get("achievements") or [])
            tech = ", ".join(exp.get("technologies_used") or [])
            exp_lines.append(
                f"{role} ({dur}). Responsibilities: {resp}. Achievements: {ach}. Tech: {tech}"
            )
        sections.append("Professional Experience:\n" + "\n".join(exp_lines))
    if profile.internship_entries:
        int_lines = [
            f"{i.get('job_title') or ''} ({i.get('duration') or ''}): "
            f"{'; '.join(i.get('responsibilities') or [])}"
            for i in profile.internship_entries
        ]
        sections.append("Internships:\n" + "\n".join(int_lines))
    if profile.projects:
        proj_lines = [
            f"{p.get('project_name') or ''}: {p.get('description') or ''} "
            f"Tech: {', '.join(p.get('technologies') or [])}"
            for p in profile.projects
        ]
        sections.append("Projects:\n" + "\n".join(proj_lines))
    if profile.education:
        edu_lines = [
            f"{e.get('degree') or ''} {e.get('field_of_study') or ''} - {e.get('institution') or ''}"
            for e in profile.education
        ]
        sections.append("Education:\n" + "\n".join(edu_lines))
    if profile.certifications:
        cert_lines = [c.get("certificate_name") or "" for c in profile.certifications if c.get("certificate_name")]
        if cert_lines:
            sections.append(f"Certifications: {', '.join(cert_lines)}")
    if profile.career_interests:
        sections.append(f"Career Interests: {', '.join(profile.career_interests)}")

    return "\n\n".join(sections).strip()


def build_job_embedding_text(job: Job) -> str:
    """Serialize relevant Job fields into canonical text for embedding generation."""
    sections = [
        f"Job Title: {job.title}",
        f"Employment Type: {job.employment_type}",
        f"Location: {job.location}",
        f"Description: {job.description}",
    ]
    if job.responsibilities:
        sections.append("Responsibilities:\n- " + "\n- ".join(job.responsibilities))
    if job.required_skills:
        sections.append(f"Required Skills: {', '.join(job.required_skills)}")
    if job.preferred_skills:
        sections.append(f"Preferred Skills: {', '.join(job.preferred_skills)}")
    if job.experience_min is not None or job.experience_max is not None:
        exp_min = job.experience_min if job.experience_min is not None else 0
        exp_max = f"{job.experience_max}" if job.experience_max is not None else "+"
        sections.append(f"Experience Requirements: {exp_min} to {exp_max} years")
    if job.education_requirements:
        sections.append(f"Education Requirements: {job.education_requirements}")
    return "\n\n".join(sections).strip()
