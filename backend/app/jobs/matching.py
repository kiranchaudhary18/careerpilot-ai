"""Privacy-safe skill query generation and deterministic Youth4work job matching.

Scoring weights (total = 100%):
- Required & preferred skill match: 45%
- Role relevance:                   20%
- Experience compatibility:         15%
- Education compatibility:           5%
- Location & preferences:           15%

Never sends personal contact details or full resume text to Youth4work.
Never invents skills, degrees, salaries, or job requirements.
"""

from dataclasses import dataclass
import re
from typing import Any

from app.ai.services.candidate_profile import CandidateProfile, build_candidate_profile
from app.jobs.providers.youth4work_provider import NormalizedJobDetail, NormalizedJobSummary
from app.jobs.schemas import UnifiedJobMatchBreakdown, UnifiedJobRecord

WEIGHT_SKILLS = 0.45
WEIGHT_ROLE = 0.20
WEIGHT_EXPERIENCE = 0.15
WEIGHT_EDUCATION = 0.05
WEIGHT_PREFERENCES = 0.15

_SKILL_ALIASES: dict[str, str] = {
    "reactjs": "react",
    "react.js": "react",
    "react js": "react",
    "node dot js": "nodejs",
    "node.js": "nodejs",
    "node js": "nodejs",
    "nextjs": "next.js",
    "next dot js": "next.js",
    "asp dot net": "asp.net",
    "dotnet": ".net",
    "javascript": "javascript",
    "js": "javascript",
    "typescript": "typescript",
    "ts": "typescript",
    "postgresql": "postgres",
    "mysql": "mysql",
    "sql server": "sql",
    "rest api": "rest",
    "restful api": "rest",
    "python3": "python",
    "html5": "html",
    "css3": "css",
    "mongodb": "mongodb",
    "angularjs": "angular",
}

_STOP_WORDS = {"and", "or", "the", "for", "with", "in", "of", "to", "a", "an", "dot", "skills"}


def canonical_skill(name: str) -> str:
    cleaned = re.sub(r"\s+", " ", (name or "").strip().lower())
    return _SKILL_ALIASES.get(cleaned, cleaned)


def _skill_matches(candidate_canon: set[str], job_skill: str) -> bool:
    j_canon = canonical_skill(job_skill)
    if not j_canon:
        return False
    if j_canon in candidate_canon:
        return True
    j_tokens = {t for t in re.split(r"[^a-z0-9+#.]+", j_canon) if t and t not in _STOP_WORDS}
    if not j_tokens:
        return False
    return any(
        j_canon == c or (len(j_canon) >= 3 and j_canon in c) or (len(c) >= 3 and c in j_canon)
        for c in candidate_canon
    )


def generate_queries_from_profile(
    profile: CandidateProfile,
    *,
    max_queries: int = 3,
) -> list[str]:
    """Generate concise, PII-free Youth4work search queries from verified resume skills."""
    candidates: list[str] = []
    tech_low = [canonical_skill(s) for s in profile.technical_skills]

    def _has(*names: str) -> bool:
        return any(n in tech_low for n in names)

    years = profile.estimated_professional_years or 0.0
    if _has("react") and _has("nodejs", "express", "mongodb"):
        candidates.append("Full Stack Developer")
    if _has("react"):
        candidates.append("React Developer")
    if _has("python"):
        candidates.append("Python Developer")
    if _has("nodejs"):
        candidates.append("Node.js Developer")
    if _has("java", "spring", "spring boot"):
        candidates.append("Java Developer")
    if _has("javascript", "typescript"):
        candidates.append("Frontend Developer")
    if _has("sql", "postgres", "mysql"):
        candidates.append("Backend Developer")
    if years < 1.0:
        candidates.append("Software Engineer Intern")

    if not candidates and profile.technical_skills:
        candidates.append(f"{profile.technical_skills[0]} Developer")
    if not candidates:
        candidates.append("Software Developer")

    deduped: list[str] = []
    seen: set[str] = set()
    for q in candidates:
        low = q.lower()
        if low not in seen:
            seen.add(low)
            deduped.append(q)
    return deduped[: max(1, max_queries)]


@dataclass(frozen=True)
class LiveJobMatchResult:
    """Deterministic compatibility breakdown for a real Youth4work job."""

    match_percentage: float
    matched_skills: list[str]
    missing_skills: list[str]
    experience_compatibility: str
    score_breakdown: dict[str, float]
    match_explanation: str


def compute_live_job_match(
    profile: CandidateProfile,
    job: NormalizedJobSummary | NormalizedJobDetail,
    *,
    preferred_city: str | None = None,
    preferred_type: str | None = None,
) -> LiveJobMatchResult:
    """Deterministically score a real Youth4work job using 45/20/15/5/15 weights."""
    candidate_all = list(dict.fromkeys(profile.technical_skills + profile.soft_skills))
    candidate_canon = {canonical_skill(s) for s in candidate_all if s}

    # 1. Skills match (45%)
    matched: list[str] = []
    missing: list[str] = []
    for js in job.skills:
        if _skill_matches(candidate_canon, js):
            matched.append(js)
        else:
            missing.append(js)
    if job.skills:
        skills_pct = round((len(matched) / len(job.skills)) * 100.0, 1)
    else:
        skills_pct = 50.0  # Neutral when posting omits structured skills

    # 2. Role relevance (20%)
    title_tokens = {
        t
        for t in re.split(r"[^a-z0-9+#]+", (job.title or "").lower())
        if len(t) >= 2 and t not in _STOP_WORDS
    }
    role_evidence_tokens: set[str] = set()
    for s in profile.technical_skills:
        role_evidence_tokens.update(re.split(r"[^a-z0-9+#]+", canonical_skill(s)))
    for exp in (*profile.experience_entries, *profile.internship_entries):
        if isinstance(exp, dict) and exp.get("job_title"):
            role_evidence_tokens.update(re.split(r"[^a-z0-9+#]+", str(exp["job_title"]).lower()))
    for proj in profile.projects:
        if isinstance(proj, dict) and proj.get("project_name"):
            role_evidence_tokens.update(re.split(r"[^a-z0-9+#]+", str(proj["project_name"]).lower()))

    role_overlap = title_tokens & role_evidence_tokens
    if role_overlap:
        role_pct = min(100.0, round((len(role_overlap) / max(1, min(3, len(title_tokens)))) * 100.0, 1))
    else:
        role_pct = 45.0 if matched else 25.0

    # 3. Experience compatibility (15%)
    cand_exp = profile.estimated_professional_years
    exp_min, exp_max = job.experience_min, job.experience_max
    if exp_min is None and exp_max is None:
        exp_pct = 75.0
        exp_status = "Not specified in posting"
    elif cand_exp is None:
        exp_pct = 60.0 if (exp_min or 0) <= 1.0 else 40.0
        exp_status = f"Requires {job.experience_years} yrs (resume years unclear)"
    elif exp_min is not None and cand_exp < exp_min:
        gap = exp_min - cand_exp
        exp_pct = max(10.0, round(100.0 - gap * 20.0, 1))
        exp_status = f"Below range ({cand_exp:.1f} vs {job.experience_years} yrs)"
    elif exp_max is not None and cand_exp > exp_max + 2:
        exp_pct = 75.0
        exp_status = f"Above range ({cand_exp:.1f} vs {job.experience_years} yrs)"
    else:
        exp_pct = 100.0
        exp_status = f"Strong fit ({cand_exp:.1f} vs {job.experience_years} yrs)"

    # 4. Education compatibility (5%)
    courses = getattr(job, "courses", None) or []
    if not courses:
        edu_pct = 100.0 if profile.education else 65.0
    elif profile.education:
        edu_blob = " ".join(
            f"{e.get('degree', '')} {e.get('field_of_study', '')}"
            for e in profile.education
            if isinstance(e, dict)
        ).lower()
        edu_pct = 100.0 if any(c.lower() in edu_blob for c in courses) else 65.0
    else:
        edu_pct = 40.0

    # 5. Location & preferences (15%)
    pref_hits = 0.0
    pref_checks = 0.0
    if preferred_city:
        pref_checks += 1.0
        if job.city and preferred_city.strip().lower() in job.city.lower():
            pref_hits += 1.0
        elif job.job_type and job.job_type.lower() == "work-from-home":
            pref_hits += 0.9
    if preferred_type:
        pref_checks += 1.0
        if job.job_type and preferred_type.strip().lower() == job.job_type.lower():
            pref_hits += 1.0
    pref_pct = round((pref_hits / pref_checks) * 100.0, 1) if pref_checks > 0 else 80.0

    total = round(
        skills_pct * WEIGHT_SKILLS
        + role_pct * WEIGHT_ROLE
        + exp_pct * WEIGHT_EXPERIENCE
        + edu_pct * WEIGHT_EDUCATION
        + pref_pct * WEIGHT_PREFERENCES,
        1,
    )

    explanation_parts = [
        f"Matched {len(matched)}/{len(job.skills)} listed skills" if job.skills else "No skill list specified",
        exp_status,
    ]
    if missing:
        explanation_parts.append(f"Missing: {', '.join(missing[:4])}")

    return LiveJobMatchResult(
        match_percentage=max(0.0, min(100.0, total)),
        matched_skills=matched,
        missing_skills=missing,
        experience_compatibility=exp_status,
        score_breakdown={
            "skills": skills_pct,
            "role": role_pct,
            "experience": exp_pct,
            "education": edu_pct,
            "preferences": pref_pct,
        },
        match_explanation=" · ".join(explanation_parts),
    )


def generate_jobicy_tags_from_profile(
    profile: CandidateProfile,
    *,
    max_tags: int = 2,
) -> list[str]:
    """Generate concise, PII-free Jobicy `tag` keywords from verified resume skills."""
    preferred_order = [
        "python", "react", "nodejs", "typescript", "javascript",
        "java", "golang", "rust", "fastapi", "django", "nextjs",
        "aws", "docker", "kubernetes", "sql", "machine learning", "llm",
    ]
    tech_canon = [canonical_skill(s) for s in profile.technical_skills if s]
    tags: list[str] = []
    for candidate in preferred_order:
        if candidate in tech_canon:
            tag = "node" if candidate == "nodejs" else candidate
            if tag not in tags:
                tags.append(tag)
        if len(tags) >= max(1, max_tags):
            break
    if not tags and tech_canon:
        for raw in tech_canon[:max_tags]:
            if len(raw) >= 2 and "@" not in raw:
                tags.append(raw)
    return tags[: max(1, max_tags)]


@dataclass(frozen=True)
class PreparedCandidateProfile:
    """Precomputed canonical skill and role token sets reused across many jobs."""

    candidate_canon: frozenset[str]
    role_evidence_tokens: frozenset[str]
    edu_blob: str
    cand_exp: float | None
    has_education: bool


def prepare_candidate_profile(profile: CandidateProfile) -> PreparedCandidateProfile:
    """Normalize candidate skills, role evidence, and education once per request."""
    candidate_all = list(dict.fromkeys(profile.technical_skills + profile.soft_skills))
    candidate_canon = frozenset(canonical_skill(s) for s in candidate_all if s)

    role_evidence_tokens: set[str] = set()
    for s in profile.technical_skills:
        role_evidence_tokens.update(re.split(r"[^a-z0-9+#]+", canonical_skill(s)))
    for exp in (*profile.experience_entries, *profile.internship_entries):
        if isinstance(exp, dict) and exp.get("job_title"):
            role_evidence_tokens.update(re.split(r"[^a-z0-9+#]+", str(exp["job_title"]).lower()))
    for proj in profile.projects:
        if isinstance(proj, dict) and proj.get("project_name"):
            role_evidence_tokens.update(re.split(r"[^a-z0-9+#]+", str(proj["project_name"]).lower()))

    edu_blob = " ".join(
        f"{e.get('degree', '')} {e.get('field_of_study', '')}"
        for e in profile.education
        if isinstance(e, dict)
    ).lower()

    return PreparedCandidateProfile(
        candidate_canon=candidate_canon,
        role_evidence_tokens=frozenset(role_evidence_tokens),
        edu_blob=edu_blob,
        cand_exp=profile.estimated_professional_years,
        has_education=bool(profile.education),
    )


def compute_unified_job_match(
    profile: CandidateProfile,
    job: UnifiedJobRecord,
    *,
    preferred_city: str | None = None,
    preferred_type: str | None = None,
    prefer_remote: bool = False,
    prepared: PreparedCandidateProfile | None = None,
) -> UnifiedJobMatchBreakdown:
    """Reuse the exact 45/20/15/5/15 deterministic engine for any unified provider job."""
    prep = prepared if prepared is not None else prepare_candidate_profile(profile)
    candidate_canon = prep.candidate_canon
    role_evidence_tokens = prep.role_evidence_tokens

    # 1. Skills match (45%)
    matched: list[str] = []
    missing: list[str] = []
    for js in job.skills:
        if _skill_matches(candidate_canon, js):
            matched.append(js)
        else:
            missing.append(js)
    if job.skills:
        skills_pct = round((len(matched) / len(job.skills)) * 100.0, 1)
    else:
        skills_pct = 50.0  # Neutral when posting omits structured/detectable skills

    # 2. Role relevance (20%)
    title_tokens = {
        t
        for t in re.split(r"[^a-z0-9+#]+", (job.title or "").lower())
        if len(t) >= 2 and t not in _STOP_WORDS
    }
    role_overlap = title_tokens & role_evidence_tokens
    if role_overlap:
        role_pct = min(100.0, round((len(role_overlap) / max(1, min(3, len(title_tokens)))) * 100.0, 1))
    else:
        role_pct = 45.0 if matched else 25.0

    # 3. Experience compatibility (15%) — never awards full points without resume evidence.
    cand_exp = prep.cand_exp
    exp_min, exp_max = job.experience_min, job.experience_max
    if exp_min is None and exp_max is None:
        exp_pct = 75.0 if cand_exp is not None else 55.0
        exp_status = "Experience level not specified in posting"
    elif cand_exp is None:
        exp_pct = 50.0 if (exp_min or 0) <= 1.0 else 30.0
        exp_label = job.experience_years or f"{exp_min}+ yrs"
        exp_status = f"Requires {exp_label} (no verified full-time years in resume)"
    elif exp_min is not None and cand_exp < exp_min:
        gap = exp_min - cand_exp
        exp_pct = max(10.0, round(100.0 - gap * 20.0, 1))
        exp_status = f"Below range ({cand_exp:.1f} vs {job.experience_years or f'{exp_min}+'} yrs)"
    elif exp_max is not None and cand_exp > exp_max + 2:
        exp_pct = 75.0
        exp_status = f"Above range ({cand_exp:.1f} vs {job.experience_years or f'{exp_min}-{exp_max}'} yrs)"
    else:
        exp_pct = 100.0
        exp_status = f"Strong fit ({cand_exp:.1f} vs {job.experience_years or f'{exp_min}+'} yrs)"

    # 4. Education compatibility (5%)
    courses = job.courses or []
    if not courses:
        edu_pct = 100.0 if prep.has_education else 55.0
    elif prep.has_education:
        edu_pct = 100.0 if any(c.lower() in prep.edu_blob for c in courses) else 65.0
    else:
        edu_pct = 40.0

    # 5. Location & preferences (15%) — respects actual Jobicy geographic restrictions.
    pref_hits = 0.0
    pref_checks = 0.0
    loc_notes: list[str] = []
    loc_low = (job.location or "").lower()
    if preferred_city:
        pref_checks += 1.0
        city_low = preferred_city.strip().lower()
        if city_low in loc_low:
            pref_hits += 1.0
            loc_notes.append(f"Matches location '{preferred_city}'")
        elif job.remote_status == "remote_worldwide":
            pref_hits += 0.95
            loc_notes.append("Worldwide remote eligible")
        elif job.remote_status == "remote_regional":
            loc_notes.append(f"Remote restricted to {job.location}")
        else:
            loc_notes.append(f"Located in {job.location or 'unspecified'}")
    elif job.remote_status == "remote_worldwide":
        loc_notes.append("Remote (Worldwide)")
    elif job.remote_status == "remote_regional":
        loc_notes.append(f"Remote ({job.location})")
    elif job.location:
        loc_notes.append(job.location)

    if prefer_remote:
        pref_checks += 1.0
        if job.remote_status in {"remote_worldwide", "remote_regional"} or (
            job.job_type and "work-from-home" in job.job_type.lower()
        ):
            pref_hits += 1.0
        else:
            loc_notes.append("Not marked remote")

    if preferred_type:
        pref_checks += 1.0
        if job.job_type and preferred_type.strip().lower() in job.job_type.lower():
            pref_hits += 1.0

    pref_pct = round((pref_hits / pref_checks) * 100.0, 1) if pref_checks > 0 else 80.0
    loc_compat = " · ".join(loc_notes) if loc_notes else "Location not specified"

    total = round(
        skills_pct * WEIGHT_SKILLS
        + role_pct * WEIGHT_ROLE
        + exp_pct * WEIGHT_EXPERIENCE
        + edu_pct * WEIGHT_EDUCATION
        + pref_pct * WEIGHT_PREFERENCES,
        1,
    )

    explanation_parts = [
        f"Matched {len(matched)}/{len(job.skills)} listed/detected skills"
        if job.skills
        else "No structured skills listed",
        exp_status,
    ]
    if missing:
        explanation_parts.append(f"Missing: {', '.join(missing[:4])}")

    return UnifiedJobMatchBreakdown(
        match_percentage=max(0.0, min(100.0, total)),
        matched_skills=matched,
        missing_skills=missing,
        preferred_skills=[],
        experience_compatibility=exp_status,
        location_compatibility=loc_compat,
        score_breakdown={
            "skills": skills_pct,
            "role": role_pct,
            "experience": exp_pct,
            "education": edu_pct,
            "preferences": pref_pct,
        },
        match_explanation=" · ".join(explanation_parts),
    )


def profile_from_extracted(extracted_data: dict[str, Any] | None) -> CandidateProfile:
    return build_candidate_profile(extracted_data or {})
