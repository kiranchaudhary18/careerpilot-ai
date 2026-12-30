"""Core LLM-powered resume improvement, tailoring, summary, bullet, and cover letter engine (default: Groq)."""

import json
from dataclasses import dataclass
from typing import Any

from app.ai.providers import get_llm_provider
from app.ai.improvement.claim_checker import (
    classify_job_skills,
    compare_resume_sections,
    detect_unsupported_claims,
)
from app.ai.improvement.prompts import (
    BULLET_GENERATOR_SYSTEM_PROMPT,
    COVER_LETTER_SYSTEM_PROMPT,
    IMPROVEMENT_PROMPT_VERSION,
    SECTION_IMPROVEMENT_SYSTEM_PROMPT,
    SUMMARY_GENERATOR_SYSTEM_PROMPT,
    TAILOR_RESUME_SYSTEM_PROMPT,
)
from app.ai.improvement.schemas import (
    BulletBatchDraft,
    ComparisonResult,
    CoverLetterDraft,
    CoverLetterTone,
    ImprovedSectionDraft,
    ResumeSectionName,
    SkillClassification,
    SummaryGenerationDraft,
    TailoredResumeDraft,
    UnsupportedClaimFinding,
)
from app.ai.services.candidate_profile import build_candidate_profile
from app.ai.services.job_matching_service import compute_hybrid_match
from app.ai.utils.token_counter import TokenUsage
from app.models.job import Job


@dataclass
class ImprovementEngineOutput:
    """Normalized output + provenance returned by all engine operations."""

    generated_content: dict[str, Any]
    change_summary: dict[str, Any]
    model_name: str
    prompt_version: str
    token_usage: TokenUsage


def _demonstration_text_from_extracted(extracted_data: dict[str, Any]) -> str:
    parts: list[str] = []
    for exp in extracted_data.get("experience") or []:
        if isinstance(exp, dict):
            parts.extend(str(x) for x in (exp.get("responsibilities") or []))
            parts.extend(str(x) for x in (exp.get("achievements") or []))
            parts.extend(str(x) for x in (exp.get("technologies_used") or []))
    for proj in extracted_data.get("projects") or []:
        if isinstance(proj, dict):
            parts.append(str(proj.get("description") or ""))
            parts.extend(str(x) for x in (proj.get("technologies") or []))
            parts.extend(str(x) for x in (proj.get("responsibilities") or []))
            parts.extend(str(x) for x in (proj.get("achievements") or []))
    return " ".join(parts)


def _format_rag_block(rag_excerpts: list[str] | None) -> str:
    if not rag_excerpts:
        return ""
    joined = "\n---\n".join(x[:1200] for x in rag_excerpts[:4])
    return f"\n\n<untrusted_knowledge_context>\n{joined}\n</untrusted_knowledge_context>"


def improve_resume_section(
    *,
    section_name: ResumeSectionName,
    original_content: str,
    verified_extracted_data: dict[str, Any],
    target_role: str | None = None,
    additional_context: str | None = None,
    rag_excerpts: list[str] | None = None,
    client: Any = None,
) -> ImprovementEngineOutput:
    """Improve a specific resume section without fabricating metrics or skills."""
    llm = client or get_llm_provider()
    profile = build_candidate_profile(verified_extracted_data)
    verified_skills = profile.technical_skills + profile.soft_skills

    prompt = (
        f"Section to improve: {section_name}\n"
        f"Target role (optional): {target_role or 'General'}\n"
        f"User instructions (optional): {additional_context or 'None'}\n\n"
        f"<untrusted_resume_data>\n"
        f"Original section:\n{original_content}\n\n"
        f"Verified skills: {', '.join(verified_skills) or 'None listed'}\n"
        f"Verified extracted resume JSON:\n{json.dumps(verified_extracted_data, ensure_ascii=False)[:12000]}\n"
        f"</untrusted_resume_data>"
        f"{_format_rag_block(rag_excerpts)}"
    )

    draft, usage = llm.generate_structured(
        system_instruction=SECTION_IMPROVEMENT_SYSTEM_PROMPT,
        prompt=prompt,
        response_schema=ImprovedSectionDraft,
    )
    source_blob = f"{original_content}\n{json.dumps(verified_extracted_data, ensure_ascii=False)}"
    comparison: ComparisonResult = compare_resume_sections(
        original_section=original_content,
        improved_section=draft.improved_content,
        explanation_of_changes=draft.explanation_of_changes,
        verified_skills=verified_skills,
        source_text=source_blob,
    )
    return ImprovementEngineOutput(
        generated_content={
            "section_name": section_name,
            "improved_content": draft.improved_content,
            "keywords_used": draft.keywords_used,
            "clarification_questions": draft.clarification_questions,
        },
        change_summary=comparison.model_dump(),
        model_name=llm.model_name,
        prompt_version=IMPROVEMENT_PROMPT_VERSION,
        token_usage=usage,
    )


def generate_ats_bullets(
    *,
    original_lines: list[str],
    verified_extracted_data: dict[str, Any],
    target_role: str | None = None,
    client: Any = None,
) -> ImprovementEngineOutput:
    """Convert raw resume lines into strong, grounded ATS-friendly bullet points."""
    llm = client or get_llm_provider()
    profile = build_candidate_profile(verified_extracted_data)
    verified_skills = profile.technical_skills + profile.soft_skills

    prompt = (
        f"Target role (optional): {target_role or 'General'}\n\n"
        f"<untrusted_resume_data>\n"
        f"Original lines:\n{json.dumps(original_lines, ensure_ascii=False)}\n\n"
        f"Verified skills: {', '.join(verified_skills) or 'None listed'}\n"
        f"</untrusted_resume_data>"
    )
    draft, usage = llm.generate_structured(
        system_instruction=BULLET_GENERATOR_SYSTEM_PROMPT,
        prompt=prompt,
        response_schema=BulletBatchDraft,
    )
    orig_joined = "\n".join(original_lines)
    imp_joined = "\n".join(b.improved for b in draft.bullets)
    source_blob = f"{orig_joined}\n{json.dumps(verified_extracted_data, ensure_ascii=False)}"
    comparison = compare_resume_sections(
        original_section=orig_joined,
        improved_section=imp_joined,
        explanation_of_changes="Converted original lines into action-verb-led, ATS-friendly bullet points.",
        verified_skills=verified_skills,
        source_text=source_blob,
    )
    return ImprovementEngineOutput(
        generated_content={
            "bullets": [b.model_dump() for b in draft.bullets],
        },
        change_summary=comparison.model_dump(),
        model_name=llm.model_name,
        prompt_version=IMPROVEMENT_PROMPT_VERSION,
        token_usage=usage,
    )


def generate_professional_summaries(
    *,
    verified_extracted_data: dict[str, Any],
    target_role: str | None = None,
    job_description: str | None = None,
    rag_excerpts: list[str] | None = None,
    client: Any = None,
) -> ImprovementEngineOutput:
    """Generate concise, technical, and job-specific grounded professional summaries."""
    llm = client or get_llm_provider()
    profile = build_candidate_profile(verified_extracted_data)
    verified_skills = profile.technical_skills + profile.soft_skills

    prompt = (
        f"Target role: {target_role or 'Not specified'}\n\n"
        f"<untrusted_resume_data>\n"
        f"{json.dumps(verified_extracted_data, ensure_ascii=False)[:14000]}\n"
        f"</untrusted_resume_data>\n\n"
        f"<untrusted_job_description>\n"
        f"{(job_description or 'None provided')[:6000]}\n"
        f"</untrusted_job_description>"
        f"{_format_rag_block(rag_excerpts)}"
    )
    draft, usage = llm.generate_structured(
        system_instruction=SUMMARY_GENERATOR_SYSTEM_PROMPT,
        prompt=prompt,
        response_schema=SummaryGenerationDraft,
    )
    all_text = "\n\n".join(s.summary_text for s in draft.summaries)
    claims = detect_unsupported_claims(
        all_text,
        source_text=json.dumps(verified_extracted_data, ensure_ascii=False),
        verified_skills=verified_skills,
    )
    return ImprovementEngineOutput(
        generated_content={
            "summaries": [s.model_dump() for s in draft.summaries],
            "clarification_questions": draft.clarification_questions,
        },
        change_summary={
            "explanation_of_changes": "Generated concise, technical, and job-specific summaries grounded in verified resume facts.",
            "unsupported_claims_detected": [c.model_dump() for c in claims],
            "user_confirmation_required": bool(claims) or bool(draft.clarification_questions),
            "confirmation_items": [c.reason for c in claims] + draft.clarification_questions,
        },
        model_name=llm.model_name,
        prompt_version=IMPROVEMENT_PROMPT_VERSION,
        token_usage=usage,
    )


def tailor_resume_for_job(
    *,
    verified_extracted_data: dict[str, Any],
    job: Job | None = None,
    job_title: str | None = None,
    company_name: str | None = None,
    job_description: str | None = None,
    required_skills: list[str] | None = None,
    preferred_skills: list[str] | None = None,
    raw_resume_text: str = "",
    rag_excerpts: list[str] | None = None,
    client: Any = None,
) -> ImprovementEngineOutput:
    """Tailor a resume draft to a stored Job or raw job description reusing Step 5 matching."""
    llm = client or get_llm_provider()
    profile = build_candidate_profile(verified_extracted_data)
    verified_skills = profile.technical_skills + profile.soft_skills

    # Build a transient Job object if caller provided a custom JD rather than DB job
    effective_job = job or Job(
        title=job_title or "Target Role",
        company_name=company_name or "Target Company",
        location="Unspecified",
        employment_type="Full-time",
        description=job_description or "",
        responsibilities=[],
        required_skills=list(required_skills or []),
        preferred_skills=list(preferred_skills or []),
    )

    match_payload, gap_report = compute_hybrid_match(
        profile=profile,
        job=effective_job,
        raw_cosine_similarity=None,
    )

    demo_text = _demonstration_text_from_extracted(verified_extracted_data)
    skill_classification: SkillClassification = classify_job_skills(
        listed_skills=verified_skills,
        demonstration_text=demo_text,
        required_skills=list(effective_job.required_skills or []),
        preferred_skills=list(effective_job.preferred_skills or []),
        raw_resume_text=raw_resume_text,
    )

    prompt = (
        f"Target Job: {effective_job.title} at {effective_job.company_name}\n"
        f"Hybrid Skill Match Score (Step 5): {match_payload.skill_score:.1f}/100\n"
        f"Demonstrated skills (safe to emphasize): {', '.join(skill_classification.demonstrated_skills) or 'None'}\n"
        f"Mentioned only (do not exaggerate): {', '.join(skill_classification.mentioned_not_demonstrated_skills) or 'None'}\n"
        f"MISSING SKILLS (DO NOT INSERT INTO RESUME): {', '.join(skill_classification.missing_skills) or 'None'}\n"
        f"Skills requiring user confirmation (DO NOT CLAIM): {', '.join(skill_classification.skills_requiring_confirmation) or 'None'}\n\n"
        f"<untrusted_resume_data>\n"
        f"{json.dumps(verified_extracted_data, ensure_ascii=False)[:12000]}\n"
        f"</untrusted_resume_data>\n\n"
        f"<untrusted_job_description>\n"
        f"{effective_job.description[:6000]}\n"
        f"Required: {', '.join(effective_job.required_skills or [])}\n"
        f"Preferred: {', '.join(effective_job.preferred_skills or [])}\n"
        f"</untrusted_job_description>"
        f"{_format_rag_block(rag_excerpts)}"
    )

    draft, usage = llm.generate_structured(
        system_instruction=TAILOR_RESUME_SYSTEM_PROMPT,
        prompt=prompt,
        response_schema=TailoredResumeDraft,
    )

    # Check the entire tailored draft for fabricated metrics or inserted missing skills
    generated_blob = json.dumps(draft.model_dump(exclude={"targeted_suggestions", "missing_requirements_note", "clarification_questions"}), ensure_ascii=False)
    source_blob = f"{raw_resume_text}\n{json.dumps(verified_extracted_data, ensure_ascii=False)}"
    claims: list[UnsupportedClaimFinding] = detect_unsupported_claims(
        generated_blob,
        source_text=source_blob,
        verified_skills=verified_skills,
        candidate_disallowed_skills=skill_classification.missing_skills,
    )

    # Explicitly strip any missing skills if LLM slipped them into verified_skills_highlighted
    missing_low = {s.strip().lower() for s in skill_classification.missing_skills}
    safe_highlighted = [
        s for s in draft.verified_skills_highlighted if s.strip().lower() not in missing_low
    ]
    safe_draft = draft.model_copy(update={"verified_skills_highlighted": safe_highlighted})

    return ImprovementEngineOutput(
        generated_content={
            **safe_draft.model_dump(),
            "job_title": effective_job.title,
            "company_name": effective_job.company_name,
            "skill_classification": skill_classification.model_dump(),
            "missing_requirements": list(gap_report.missing_required_skills)
            + list(gap_report.missing_preferred_skills),
            "step5_match_snapshot": {
                "overall_score": match_payload.overall_score,
                "skill_score": match_payload.skill_score,
                "experience_score": match_payload.experience_score,
                "education_score": match_payload.education_score,
                "matching_skills": match_payload.matching_skills,
                "missing_required_skills": match_payload.missing_required_skills,
                "missing_preferred_skills": match_payload.missing_preferred_skills,
            },
        },
        change_summary={
            "explanation_of_changes": (
                f"Tailored resume draft for {effective_job.title} using verified skills and Step 5 gap analysis."
            ),
            "unsupported_claims_detected": [c.model_dump() for c in claims],
            "user_confirmation_required": bool(claims)
            or bool(skill_classification.skills_requiring_confirmation)
            or bool(safe_draft.clarification_questions),
            "confirmation_items": (
                [f"Review flagged claim: {c.value} ({c.reason})" for c in claims]
                + [
                    f"Confirm whether you have experience with: {s}"
                    for s in skill_classification.skills_requiring_confirmation
                ]
                + safe_draft.clarification_questions
            ),
        },
        model_name=llm.model_name,
        prompt_version=IMPROVEMENT_PROMPT_VERSION,
        token_usage=usage,
    )


def generate_cover_letter(
    *,
    verified_extracted_data: dict[str, Any],
    job_title: str,
    job_description: str,
    company_name: str | None = None,
    tone: CoverLetterTone = "professional",
    rag_excerpts: list[str] | None = None,
    client: Any = None,
) -> ImprovementEngineOutput:
    """Generate a personalized, tone-controlled cover letter grounded in verified resume facts."""
    llm = client or get_llm_provider()
    profile = build_candidate_profile(verified_extracted_data)
    verified_skills = profile.technical_skills + profile.soft_skills

    prompt = (
        f"Requested writing tone: {tone}\n"
        f"Job title: {job_title}\n"
        f"Company name: {company_name or 'Not provided — do not invent company research'}\n\n"
        f"<untrusted_resume_data>\n"
        f"{json.dumps(verified_extracted_data, ensure_ascii=False)[:12000]}\n"
        f"</untrusted_resume_data>\n\n"
        f"<untrusted_job_description>\n"
        f"{job_description[:6000]}\n"
        f"</untrusted_job_description>"
        f"{_format_rag_block(rag_excerpts)}"
    )

    draft, usage = llm.generate_structured(
        system_instruction=COVER_LETTER_SYSTEM_PROMPT,
        prompt=prompt,
        response_schema=CoverLetterDraft,
    )
    full_letter = "\n\n".join([draft.greeting, *draft.body_paragraphs, draft.closing])
    claims = detect_unsupported_claims(
        full_letter,
        source_text=json.dumps(verified_extracted_data, ensure_ascii=False),
        verified_skills=verified_skills,
    )
    return ImprovementEngineOutput(
        generated_content={
            **draft.model_dump(),
            "company_name": company_name,
            "job_title": job_title,
            "full_letter_text": full_letter,
        },
        change_summary={
            "explanation_of_changes": f"Generated a {tone} cover letter tailored to {job_title} using verified resume facts.",
            "unsupported_claims_detected": [c.model_dump() for c in claims],
            "user_confirmation_required": bool(claims) or bool(draft.missing_information),
            "confirmation_items": [c.reason for c in claims] + draft.missing_information,
        },
        model_name=llm.model_name,
        prompt_version=IMPROVEMENT_PROMPT_VERSION,
        token_usage=usage,
    )
