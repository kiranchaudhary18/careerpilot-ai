"""Deterministic weighted career readiness scorer (never lets Gemini invent scores)."""

from app.ai.intelligence.schemas import ReadinessAssessmentResult
from app.ai.services.job_matching_service import analyze_skill_gaps, canonicalize_skill


def compute_career_readiness(
    *,
    target_role: str,
    required_skills: list[str],
    preferred_skills: list[str],
    demonstrated_skills: list[str],
    resume_score: int | None,
    projects: list[dict],
    interview_avg_score: float | None,
    experience_years: float | None = None,
    required_experience_min: float | None = None,
    has_education: bool = False,
    education_required: bool = False,
) -> ReadinessAssessmentResult:
    """Compute transparent 0-100 readiness using fixed application weights.

    Weights:
      - 35% Technical skill readiness
      - 20% Resume readiness (Step 4 overall_score; neutral 50 if missing)
      - 15% Project readiness (project count + required-skill relevance)
      - 15% Interview readiness (Step 9 avg total_score; neutral 50 if missing)
      - 10% Experience readiness
      -  5% Education alignment
    """
    notes: list[str] = []
    gap_report = analyze_skill_gaps(
        candidate_skills=demonstrated_skills,
        required_skills=required_skills,
        preferred_skills=preferred_skills,
        job_title=target_role,
    )
    tech_score = round(gap_report.coverage_ratio * 100.0, 2)
    if not required_skills and not preferred_skills:
        notes.append("No explicit job skill requirements provided; neutral skill baseline applied.")

    if resume_score is not None:
        res_score = float(max(0, min(100, resume_score)))
    else:
        res_score = 50.0
        notes.append("No completed resume analysis found; neutral 50/100 baseline applied.")

    # Project readiness: up to 3 relevant projects -> 100%
    if not projects:
        proj_score = 20.0
        notes.append("No verified projects extracted from resume.")
    else:
        req_canon = {canonicalize_skill(s) for s in required_skills if s.strip()}
        relevant_count = 0
        for proj in projects:
            proj_blob = (
                f"{proj.get('project_name', '')} {proj.get('description', '')} "
                f"{' '.join(proj.get('technologies') or [])}"
            ).lower()
            if not req_canon or any(rk in proj_blob for rk in req_canon):
                relevant_count += 1
        proj_score = round(min(100.0, (relevant_count * 35.0) + (len(projects) * 10.0)), 2)

    if interview_avg_score is not None:
        int_score = round(max(0.0, min(100.0, interview_avg_score)), 2)
    else:
        int_score = 50.0
        notes.append("No completed mock interviews recorded; neutral 50/100 baseline applied.")

    req_exp = required_experience_min or 0.0
    if experience_years is None:
        exp_score = 65.0 if req_exp <= 1.0 else 35.0
        if req_exp > 1.0:
            notes.append(f"Role expects {req_exp:g}+ yrs; no professional employment history extracted.")
    elif experience_years >= req_exp:
        exp_score = 100.0
    else:
        exp_score = round(max(25.0, (experience_years / max(req_exp, 0.5)) * 100.0), 2)

    if not education_required:
        edu_score = 100.0
    elif has_education:
        edu_score = 100.0
    else:
        edu_score = 60.0
        notes.append("Education requirement listed; education section missing in resume.")

    overall = round(
        (0.35 * tech_score)
        + (0.20 * res_score)
        + (0.15 * proj_score)
        + (0.15 * int_score)
        + (0.10 * exp_score)
        + (0.05 * edu_score),
        2,
    )

    actions: list[str] = []
    if gap_report.missing_required_skills:
        actions.append(
            f"Close required skill gaps first: {', '.join(gap_report.missing_required_skills[:4])}."
        )
    if resume_score is None:
        actions.append("Run Step 4 resume analysis to obtain verified resume scoring and feedback.")
    elif resume_score < 75:
        actions.append("Improve your resume using Step 8 tailoring and ATS bullet rewriting.")
    if not projects:
        actions.append("Build at least one portfolio project demonstrating target-role technologies.")
    if interview_avg_score is None:
        actions.append("Complete at least one Step 9 mock interview to establish interview readiness.")
    elif interview_avg_score < 70:
        actions.append("Revise weak interview topics highlighted in your mock interview report.")
    if not actions:
        actions.append("Continue applying to matching roles and maintain steady interview practice.")

    return ReadinessAssessmentResult(
        target_role=target_role,
        overall_readiness_score=max(0.0, min(100.0, overall)),
        technical_skill_readiness=tech_score,
        project_readiness=proj_score,
        resume_readiness=res_score,
        interview_readiness=int_score,
        experience_readiness=exp_score,
        education_readiness=edu_score,
        demonstrated_skills=gap_report.matching_skills,
        missing_requirements=list(gap_report.missing_required_skills)
        + list(gap_report.missing_preferred_skills),
        recommended_next_actions=actions,
        scoring_explanation=(
            "Deterministic weighted formula: 35% Technical Skills, 20% Resume Quality, "
            "15% Projects, 15% Interview Performance, 10% Experience, 5% Education."
        ),
        evidence_notes=notes,
    )
