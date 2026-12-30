"""Deterministic unsupported-claim detector, 4-bucket skill classifier, and diff comparator."""

import re

from app.ai.improvement.schemas import (
    ComparisonResult,
    SkillClassification,
    UnsupportedClaimFinding,
)
from app.ai.services.job_matching_service import SKILL_ALIASES, canonicalize_skill

# Numbers with metric units/symbols that are commonly hallucinated in AI rewrites
_METRIC_RE = re.compile(
    r"(?:\$\s*\d[\d,\.]*[kKmMbB]?|\b\d+(?:\.\d+)?%|\b\d+(?:\.\d+)?x\b|\b\d{2,}\+?\s*(?:users|customers|clients|ms|requests|rps|engineers|teams|projects|days|hours|weeks|months|years)\b)",
    re.IGNORECASE,
)

# Conservative known technology/skill vocabulary for unsupported-skill scanning
_KNOWN_TECH_TERMS = sorted(
    set(
        list(SKILL_ALIASES.values())
        + [
            "python", "java", "javascript", "typescript", "go", "golang", "rust", "c++", "c#",
            "ruby", "php", "swift", "kotlin", "scala", "sql", "react", "next.js", "vue", "angular",
            "svelte", "node.js", "express", "fastapi", "django", "flask", "spring boot",
            "postgresql", "mysql", "mongodb", "redis", "elasticsearch", "sqlite", "oracle",
            "docker", "kubernetes", "terraform", "ansible", "jenkins", "github actions",
            "amazon web services", "aws", "azure", "google cloud platform", "gcp",
            "pytorch", "tensorflow", "scikit-learn", "langchain", "langgraph", "pgvector",
            "graphql", "grpc", "kafka", "rabbitmq", "spark", "airflow", "pandas", "numpy",
            "tailwind css", "html", "css", "git", "linux", "pytest",
        ]
    ),
    key=len,
    reverse=True,
)

_WORD_TOKEN_RE = re.compile(r"[a-zA-Z0-9+#][a-zA-Z0-9+#._-]{1,}")
_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "into", "using", "used", "built", "made", "worked",
    "your", "their", "our", "will", "would", "could", "should", "about", "across",
    "while", "where", "when", "which", "who", "over", "under", "through", "such",
}


def _contains_term(text: str, term: str) -> bool:
    escaped = re.escape(term)
    pattern = rf"(?<![a-zA-Z0-9+#]){escaped}(?![a-zA-Z0-9+#])"
    return re.search(pattern, text, re.IGNORECASE) is not None


def _extract_known_skills(text: str) -> set[str]:
    found: set[str] = set()
    low = text.lower()
    for term in _KNOWN_TECH_TERMS:
        if _contains_term(low, term):
            found.add(canonicalize_skill(term))
    return found


def _extract_keywords(text: str) -> set[str]:
    skills = _extract_known_skills(text)
    tokens = {
        tok.lower()
        for tok in _WORD_TOKEN_RE.findall(text)
        if tok.lower() not in _STOPWORDS and len(tok) >= 3
    }
    return skills.union(tokens)


def detect_unsupported_claims(
    generated_text: str,
    *,
    source_text: str,
    verified_skills: list[str] | None = None,
    candidate_disallowed_skills: list[str] | None = None,
) -> list[UnsupportedClaimFinding]:
    """Flag fabricated metrics or unsupported skills absent from verified resume data."""
    findings: list[UnsupportedClaimFinding] = []
    seen: set[tuple[str, str]] = set()
    source_low = source_text.lower()

    # 1. Detect unverified metrics (%, $, multipliers, headcounts, throughput claims)
    source_metrics = {re.sub(r"\s+", "", m.group(0).lower()) for m in _METRIC_RE.finditer(source_text)}
    for match in _METRIC_RE.finditer(generated_text):
        raw_val = match.group(0).strip()
        norm_val = re.sub(r"\s+", "", raw_val.lower())
        if norm_val not in source_metrics and norm_val not in source_low.replace(" ", ""):
            key = ("unverified_metric", norm_val)
            if key not in seen:
                seen.add(key)
                findings.append(
                    UnsupportedClaimFinding(
                        claim_type="unverified_metric",
                        value=raw_val,
                        reason="Numeric metric or impact claim was not found in the verified source resume.",
                        requires_user_confirmation=True,
                    )
                )

    # 2. Detect unsupported known tech skills introduced without source backing
    verified_canon = {canonicalize_skill(s) for s in (verified_skills or []) if s.strip()}
    source_skills = _extract_known_skills(source_text)
    allowed_canon = verified_canon.union(source_skills)
    disallowed_canon = {
        canonicalize_skill(s)
        for s in (candidate_disallowed_skills or [])
        if s.strip() and canonicalize_skill(s) not in allowed_canon
    }

    gen_skills = _extract_known_skills(generated_text)
    for skill in sorted(gen_skills):
        if skill in disallowed_canon or (verified_skills is not None and skill not in allowed_canon):
            key = ("unsupported_skill", skill)
            if key not in seen:
                seen.add(key)
                findings.append(
                    UnsupportedClaimFinding(
                        claim_type="unsupported_skill",
                        value=skill,
                        reason="Skill appears in generated text but is not supported by verified resume evidence.",
                        requires_user_confirmation=True,
                    )
                )

    return findings


def classify_job_skills(
    *,
    listed_skills: list[str],
    demonstration_text: str,
    required_skills: list[str],
    preferred_skills: list[str],
    raw_resume_text: str = "",
) -> SkillClassification:
    """Classify job-relevant skills into 4 honest, evidence-based buckets.

    - demonstrated_skills: present in resume skills AND evidenced in experience/projects text.
    - mentioned_not_demonstrated_skills: listed in skills section only (no project/work evidence).
    - missing_skills: required or preferred by job and absent from resume.
    - skills_requiring_confirmation: preferred or ambiguously referenced skills not formally listed.
    """
    listed_canon = {canonicalize_skill(s): s for s in listed_skills if s.strip()}
    demo_low = demonstration_text.lower()
    raw_low = raw_resume_text.lower()

    demonstrated: list[str] = []
    mentioned_only: list[str] = []
    missing: list[str] = []
    confirm: list[str] = []
    seen: set[str] = set()

    ordered_job_skills = [(s, "required") for s in required_skills] + [
        (s, "preferred") for s in preferred_skills
    ]

    for skill, priority in ordered_job_skills:
        key = canonicalize_skill(skill)
        if not key or key in seen:
            continue
        seen.add(key)

        in_listed = key in listed_canon
        in_demo = _contains_term(demo_low, key) or (
            in_listed and _contains_term(demo_low, listed_canon[key].lower())
        )
        in_raw = _contains_term(raw_low, key) if raw_low else False

        if in_demo:
            demonstrated.append(skill)
        elif in_listed:
            mentioned_only.append(skill)
        elif in_raw:
            confirm.append(skill)
        else:
            missing.append(skill)
            if priority == "preferred":
                confirm.append(skill)

    # Deduplicate confirm while preserving order
    confirm = list(dict.fromkeys(confirm))
    return SkillClassification(
        demonstrated_skills=demonstrated,
        mentioned_not_demonstrated_skills=mentioned_only,
        missing_skills=missing,
        skills_requiring_confirmation=confirm,
    )


def compare_resume_sections(
    *,
    original_section: str,
    improved_section: str,
    explanation_of_changes: str,
    verified_skills: list[str] | None = None,
    source_text: str | None = None,
    disallowed_skills: list[str] | None = None,
) -> ComparisonResult:
    """Return a structured before-and-after diff with keyword shifts and claim checks."""
    orig_kw = _extract_keywords(original_section)
    imp_kw = _extract_keywords(improved_section)

    added = sorted(imp_kw - orig_kw)[:25]
    removed = sorted(orig_kw - imp_kw)[:25]

    claims = detect_unsupported_claims(
        improved_section,
        source_text=source_text if source_text is not None else original_section,
        verified_skills=verified_skills,
        candidate_disallowed_skills=disallowed_skills,
    )
    confirmation_items = [
        f"Confirm or remove {f.claim_type.replace('_', ' ')}: '{f.value}' ({f.reason})"
        for f in claims
    ]
    return ComparisonResult(
        original_section=original_section,
        improved_section=improved_section,
        explanation_of_changes=explanation_of_changes,
        keywords_added=added,
        keywords_removed=removed,
        unsupported_claims_detected=claims,
        user_confirmation_required=bool(claims),
        confirmation_items=confirmation_items,
    )
