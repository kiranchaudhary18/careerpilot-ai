"""Deterministic career path comparator grounded strictly in user skills & DB job records."""

from app.ai.intelligence.schemas import CareerPathComparisonResult, CareerPathMetrics
from app.ai.services.job_matching_service import analyze_skill_gaps, canonicalize_skill


def _build_path_metrics(
    *,
    path_name: str,
    required_skills: list[str],
    user_skills: list[str],
    projects: list[dict],
    matching_job_count: int,
) -> CareerPathMetrics:
    gap = analyze_skill_gaps(
        candidate_skills=user_skills,
        required_skills=required_skills,
        preferred_skills=[],
        job_title=path_name,
    )
    req_canon = {canonicalize_skill(s) for s in required_skills if s.strip()}
    relevant_projects: list[str] = []
    for proj in projects:
        name = str(proj.get("project_name") or "").strip()
        blob = (
            f"{name} {proj.get('description', '')} {' '.join(proj.get('technologies') or [])}"
        ).lower()
        if name and (not req_canon or any(rk in blob for rk in req_canon)):
            relevant_projects.append(name)

    gap_count = len(gap.missing_required_skills)
    if gap_count == 0:
        effort = "Low (focus on projects and mock interviews)"
    elif gap_count <= 2:
        effort = "Moderate (estimated 3-6 weeks at 10 hrs/week)"
    else:
        effort = f"Substantial (estimated {gap_count * 2}-{gap_count * 3} weeks at 10 hrs/week)"

    limitations: list[str] = []
    if matching_job_count == 0:
        limitations.append(
            f"No active '{path_name}' job listings found in the current database."
        )
    if not required_skills:
        limitations.append(
            f"No explicit skill requirements supplied or extracted for '{path_name}'."
        )

    return CareerPathMetrics(
        path_name=path_name,
        required_skills=required_skills,
        matched_skills=gap.matching_skills,
        skill_gaps=gap.missing_required_skills,
        skill_alignment_percentage=round(gap.coverage_ratio * 100.0, 2),
        relevant_projects=relevant_projects,
        estimated_prep_effort=effort,
        matching_jobs_in_db=matching_job_count,
        data_limitations=limitations,
    )


def compare_two_career_paths(
    *,
    path_a_name: str,
    path_a_skills: list[str],
    path_a_job_count: int,
    path_b_name: str,
    path_b_skills: list[str],
    path_b_job_count: int,
    user_skills: list[str],
    projects: list[dict],
) -> CareerPathComparisonResult:
    """Compare two career paths strictly on skill alignment, gaps, projects, and DB jobs."""
    m_a = _build_path_metrics(
        path_name=path_a_name,
        required_skills=path_a_skills,
        user_skills=user_skills,
        projects=projects,
        matching_job_count=path_a_job_count,
    )
    m_b = _build_path_metrics(
        path_name=path_b_name,
        required_skills=path_b_skills,
        user_skills=user_skills,
        projects=projects,
        matching_job_count=path_b_job_count,
    )

    if m_a.skill_alignment_percentage > m_b.skill_alignment_percentage:
        summary = (
            f"{m_a.path_name} currently aligns more closely with your verified skills "
            f"({m_a.skill_alignment_percentage:.1f}% vs {m_b.skill_alignment_percentage:.1f}%)."
        )
    elif m_b.skill_alignment_percentage > m_a.skill_alignment_percentage:
        summary = (
            f"{m_b.path_name} currently aligns more closely with your verified skills "
            f"({m_b.skill_alignment_percentage:.1f}% vs {m_a.skill_alignment_percentage:.1f}%)."
        )
    else:
        summary = (
            f"{m_a.path_name} and {m_b.path_name} show equal current skill alignment "
            f"({m_a.skill_alignment_percentage:.1f}%)."
        )

    return CareerPathComparisonResult(
        path_a=m_a,
        path_b=m_b,
        comparison_summary=summary,
    )
