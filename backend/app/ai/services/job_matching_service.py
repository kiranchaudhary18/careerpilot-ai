"""Deterministic, explainable hybrid job matching and skill gap detection engine."""

import logging
import re
from dataclasses import dataclass

from app.ai.schemas.job_matching import (
    CandidateProfile,
    MatchExplanationPayload,
    SkillGapItem,
    SkillGapReport,
)
from app.core.config import get_settings
from app.models.job import Job

logger = logging.getLogger(__name__)

# Conservative canonical alias map — never treats unrelated skills as equivalent.
SKILL_ALIASES: dict[str, str] = {
    "js": "javascript",
    "es6": "javascript",
    "ts": "typescript",
    "py": "python",
    "python3": "python",
    "reactjs": "react",
    "react.js": "react",
    "nextjs": "next.js",
    "next": "next.js",
    "nodejs": "node.js",
    "node": "node.js",
    "postgres": "postgresql",
    "psql": "postgresql",
    "mongo": "mongodb",
    "k8s": "kubernetes",
    "aws": "amazon web services",
    "gcp": "google cloud platform",
    "google cloud": "google cloud platform",
    "tailwind": "tailwind css",
    "tailwindcss": "tailwind css",
    "rest api": "rest apis",
    "restful apis": "rest apis",
    "ml": "machine learning",
    "scikit learn": "scikit-learn",
    "sklearn": "scikit-learn",
    "fastapi framework": "fastapi",
}

_DEGREE_LEVELS = {
    "phd": 4,
    "doctorate": 4,
    "master": 3,
    "m.s": 3,
    "ms ": 3,
    "m.tech": 3,
    "mba": 3,
    "bachelor": 2,
    "b.s": 2,
    "bs ": 2,
    "b.tech": 2,
    "b.e": 2,
    "associate": 1,
    "diploma": 1,
}


@dataclass(frozen=True)
class MatchingWeights:
    """Configurable weights summing to 1.0."""

    semantic: float
    skills: float
    experience: float
    education: float
    preferences: float


@dataclass(frozen=True)
class CandidatePreferences:
    """Optional candidate job search preferences."""

    preferred_location: str | None = None
    preferred_employment_type: str | None = None
    min_salary_expectation: int | None = None


def get_matching_weights() -> MatchingWeights:
    settings = get_settings()
    return MatchingWeights(
        semantic=settings.match_weight_semantic,
        skills=settings.match_weight_skills,
        experience=settings.match_weight_experience,
        education=settings.match_weight_education,
        preferences=settings.match_weight_preferences,
    )


def canonicalize_skill(skill: str) -> str:
    """Normalize a skill token using conservative aliases."""
    cleaned = re.sub(r"\s+", " ", skill.strip().lower())
    return SKILL_ALIASES.get(cleaned, cleaned)


def calibrate_cosine_similarity(raw_cosine: float | None) -> float:
    """Map raw cosine similarity [-1, 1] into a calibrated [0, 100] score.

    Note: Embedding cosine similarity is typically concentrated in [0.0, 1.0]
    for related texts; values <= 0.0 map to 0.0.
    """
    if raw_cosine is None:
        return 50.0  # Neutral placeholder when embeddings are unavailable
    clamped = max(0.0, min(1.0, raw_cosine))
    return round(clamped * 100.0, 2)


def analyze_skill_gaps(
    candidate_skills: list[str],
    required_skills: list[str],
    preferred_skills: list[str],
    job_title: str = "this role",
) -> SkillGapReport:
    """Compare candidate skills against job requirements and prioritize gaps."""
    candidate_map = {canonicalize_skill(s): s for s in candidate_skills if s.strip()}
    limited_evidence = len(candidate_map) == 0

    matching: list[str] = []
    missing_required: list[str] = []
    missing_preferred: list[str] = []
    seen_match: set[str] = set()

    for skill in required_skills:
        key = canonicalize_skill(skill)
        if not key:
            continue
        if key in candidate_map:
            if key not in seen_match:
                seen_match.add(key)
                matching.append(skill)
        else:
            missing_required.append(skill)

    for skill in preferred_skills:
        key = canonicalize_skill(skill)
        if not key:
            continue
        if key in candidate_map:
            if key not in seen_match:
                seen_match.add(key)
                matching.append(skill)
        elif key not in {canonicalize_skill(s) for s in missing_required}:
            missing_preferred.append(skill)

    # Weighted coverage ratio: required skills carry 80%, preferred 20%.
    total_req = len(required_skills)
    total_pref = len(preferred_skills)
    if total_req == 0 and total_pref == 0:
        coverage = 0.5
    else:
        req_matched = total_req - len(missing_required)
        pref_matched = total_pref - len(missing_preferred)
        if total_req > 0 and total_pref > 0:
            coverage = 0.8 * (req_matched / total_req) + 0.2 * (pref_matched / total_pref)
        elif total_req > 0:
            coverage = req_matched / total_req
        else:
            coverage = pref_matched / total_pref

    gaps: list[SkillGapItem] = []
    rank = 1
    for skill in missing_required:
        gaps.append(
            SkillGapItem(
                skill=skill,
                priority="required",
                importance_rank=rank,
                reason=f"{skill} is listed as a required qualification for {job_title}.",
                recommended_action=(
                    f"Build a small hands-on project or add documented experience demonstrating {skill}."
                ),
            )
        )
        rank += 1
    for skill in missing_preferred:
        gaps.append(
            SkillGapItem(
                skill=skill,
                priority="preferred",
                importance_rank=rank,
                reason=f"{skill} is a preferred differentiator listed for {job_title}.",
                recommended_action=(
                    f"Review fundamentals of {skill} to strengthen competitiveness after closing required gaps."
                ),
            )
        )
        rank += 1

    return SkillGapReport(
        matching_skills=matching,
        missing_required_skills=missing_required,
        missing_preferred_skills=missing_preferred,
        skill_gaps=gaps,
        coverage_ratio=round(max(0.0, min(1.0, coverage)), 4),
        limited_evidence=limited_evidence,
    )


def _score_experience(profile: CandidateProfile, job: Job) -> tuple[float, list[str]]:
    """Score experience compatibility separating full-time work from internships/projects."""
    notes: list[str] = []
    req_min = job.experience_min or 0.0
    req_max = job.experience_max

    prof_years = profile.estimated_professional_years
    if prof_years is None:
        # Never count academic projects as full-time professional employment.
        if req_min <= 1.0:
            if profile.has_internship_experience:
                notes.append("Internship experience aligns with entry-level requirement.")
                return 85.0, notes
            if profile.has_project_experience:
                notes.append(
                    "No full-time employment listed; hands-on projects noted separately from professional years."
                )
                return 65.0, notes
            notes.append("Limited experience evidence in resume.")
            return 50.0, notes
        if profile.has_internship_experience:
            notes.append(
                f"Role requests {req_min:g}+ years; resume lists internship experience only."
            )
            return 40.0, notes
        notes.append(
            f"Role requests {req_min:g}+ years; no professional employment history extracted."
        )
        return 25.0, notes

    if prof_years >= req_min:
        if req_max is not None and prof_years > req_max + 3:
            notes.append(
                f"Candidate (~{prof_years:g} yrs) exceeds stated upper range ({req_max:g} yrs)."
            )
            return 82.0, notes
        return 100.0, notes

    gap = req_min - prof_years
    if gap <= 1.0:
        notes.append(f"Close match (~{prof_years:g} yrs vs {req_min:g}+ yrs requested).")
        return 75.0, notes
    if gap <= 2.0:
        notes.append(f"Stretch role (~{prof_years:g} yrs vs {req_min:g}+ yrs requested).")
        return 55.0, notes
    notes.append(
        f"Significant experience gap (~{prof_years:g} yrs vs {req_min:g}+ yrs requested)."
    )
    return 30.0, notes


def _detect_education_rank(text: str) -> int:
    lowered = text.lower()
    best = 0
    for keyword, rank in _DEGREE_LEVELS.items():
        if keyword in lowered:
            best = max(best, rank)
    return best


def _score_education(profile: CandidateProfile, job: Job) -> tuple[float, list[str]]:
    """Fairly evaluate education requirements without penalizing missing fields harshly."""
    if not job.education_requirements:
        return 100.0, []

    if not profile.education:
        return 60.0, ["Education details not found in resume; scored neutrally."]

    req_rank = _detect_education_rank(job.education_requirements)
    cand_text = " ".join(
        f"{e.get('degree') or ''} {e.get('field_of_study') or ''}"
        for e in profile.education
    )
    cand_rank = _detect_education_rank(cand_text)

    if req_rank == 0:
        return 85.0, []
    if cand_rank >= req_rank:
        return 100.0, []
    if cand_rank == 0:
        return 65.0, ["Education level could not be matched conclusively."]
    return 50.0, ["Listed degree is below the stated education preference."]


def _score_preferences(
    job: Job,
    preferences: CandidatePreferences | None,
) -> tuple[float, list[str]]:
    """Score optional location, employment type, and salary expectations."""
    if preferences is None or (
        not preferences.preferred_location
        and not preferences.preferred_employment_type
        and preferences.min_salary_expectation is None
    ):
        return 75.0, ["Job preferences not specified; neutral baseline applied."]

    checks: list[float] = []
    notes: list[str] = []

    if preferences.preferred_location:
        pref_loc = preferences.preferred_location.strip().lower()
        job_loc = job.location.lower()
        if pref_loc in job_loc or ("remote" in pref_loc and "remote" in job_loc):
            checks.append(100.0)
        elif "remote" in job_loc:
            checks.append(85.0)
        else:
            checks.append(35.0)
            notes.append(f"Location '{job.location}' differs from preferred '{preferences.preferred_location}'.")

    if preferences.preferred_employment_type:
        if preferences.preferred_employment_type.strip().lower() == job.employment_type.strip().lower():
            checks.append(100.0)
        else:
            checks.append(30.0)
            notes.append(
                f"Employment type '{job.employment_type}' differs from preferred '{preferences.preferred_employment_type}'."
            )

    if preferences.min_salary_expectation is not None:
        if job.salary_max is None:
            checks.append(70.0)
            notes.append("Salary range not disclosed on job listing.")
        elif job.salary_max >= preferences.min_salary_expectation:
            checks.append(100.0)
        else:
            checks.append(35.0)
            notes.append("Job salary ceiling is below your stated expectation.")

    return round(sum(checks) / len(checks), 2) if checks else 75.0, notes


def compute_hybrid_match(
    *,
    profile: CandidateProfile,
    job: Job,
    raw_cosine_similarity: float | None,
    preferences: CandidatePreferences | None = None,
    weights: MatchingWeights | None = None,
) -> tuple[MatchExplanationPayload, SkillGapReport]:
    """Compute a deterministic, fully explainable hybrid job match score."""
    w = weights or get_matching_weights()
    evidence_notes: list[str] = []
    evidence_limited = False

    semantic_score = calibrate_cosine_similarity(raw_cosine_similarity)
    if raw_cosine_similarity is None:
        evidence_limited = True
        evidence_notes.append(
            "Vector similarity unavailable; neutral baseline applied for semantic component."
        )

    all_candidate_skills = profile.technical_skills + profile.soft_skills
    gap_report = analyze_skill_gaps(
        candidate_skills=all_candidate_skills,
        required_skills=list(job.required_skills or []),
        preferred_skills=list(job.preferred_skills or []),
        job_title=job.title,
    )
    skill_score = round(gap_report.coverage_ratio * 100.0, 2)
    if gap_report.limited_evidence:
        evidence_limited = True
        evidence_notes.append("No candidate skills extracted from resume.")

    exp_score, exp_notes = _score_experience(profile, job)
    edu_score, edu_notes = _score_education(profile, job)
    pref_score, pref_notes = _score_preferences(job, preferences)
    evidence_notes.extend(exp_notes + edu_notes + pref_notes)

    overall_score = round(
        (semantic_score * w.semantic)
        + (skill_score * w.skills)
        + (exp_score * w.experience)
        + (edu_score * w.education)
        + (pref_score * w.preferences),
        2,
    )
    overall_score = max(0.0, min(100.0, overall_score))

    strengths: list[str] = []
    if gap_report.matching_skills:
        strengths.append(
            f"Matches {len(gap_report.matching_skills)} listed skill(s): "
            f"{', '.join(gap_report.matching_skills[:6])}."
        )
    if exp_score >= 80:
        strengths.append("Experience profile aligns strongly with stated requirements.")
    if raw_cosine_similarity is not None and raw_cosine_similarity >= 0.72:
        strengths.append("Strong semantic alignment between resume profile and role description.")

    concerns: list[str] = []
    if gap_report.missing_required_skills:
        concerns.append(
            f"Missing required skill(s): {', '.join(gap_report.missing_required_skills)}."
        )
    if exp_score < 60:
        concerns.append("Experience level appears below the role's stated requirement.")
    if evidence_limited:
        concerns.append("Match confidence is limited due to incomplete resume or embedding data.")

    explanation_text = (
        f"Hybrid score {overall_score:.1f}/100 for {job.title} at {job.company_name} "
        f"(semantic {semantic_score:.1f}, skills {skill_score:.1f}, "
        f"experience {exp_score:.1f}, education {edu_score:.1f}, "
        f"preferences {pref_score:.1f})."
    )
    if gap_report.missing_required_skills:
        explanation_text += (
            f" Key gaps to address: {', '.join(gap_report.missing_required_skills[:4])}."
        )

    payload = MatchExplanationPayload(
        overall_score=overall_score,
        semantic_score=semantic_score,
        skill_score=skill_score,
        experience_score=exp_score,
        education_score=edu_score,
        preference_score=pref_score,
        matching_skills=gap_report.matching_skills,
        missing_required_skills=gap_report.missing_required_skills,
        missing_preferred_skills=gap_report.missing_preferred_skills,
        strengths=strengths,
        concerns=concerns,
        recommendation_explanation=explanation_text,
        evidence_limited=evidence_limited,
        evidence_notes=evidence_notes,
        raw_cosine_similarity=(
            round(raw_cosine_similarity, 4)
            if raw_cosine_similarity is not None
            else None
        ),
        ai_explanation_generated=False,
    )
    return payload, gap_report
