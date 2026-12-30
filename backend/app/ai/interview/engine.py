"""LLM-powered interview question generation, adaptive mock turns, evaluation, and reports (default: Groq)."""

import json
from typing import Any

from app.ai.providers import get_llm_provider
from app.ai.interview.coding_safety import analyze_code_statically
from app.ai.interview.difficulty import compute_deterministic_report_scores
from app.ai.interview.prompts import (
    ANSWER_EVAL_SYSTEM_PROMPT,
    CODING_EVAL_SYSTEM_PROMPT,
    FINAL_REPORT_SYSTEM_PROMPT,
    NEXT_QUESTION_SYSTEM_PROMPT,
    QUESTION_GEN_SYSTEM_PROMPT,
)
from app.ai.interview.schemas import (
    AnswerEvaluationDraft,
    AnswerEvaluationOutput,
    CodingEvaluationDraft,
    CodingEvaluationOutput,
    FinalInterviewReport,
    InterviewCategory,
    InterviewLevel,
    NextQuestionDraft,
    PersonalizedQuestionsOutput,
    QuestionDifficulty,
    RAGCitationRef,
    ReportNarrativeDraft,
)
from app.ai.rag.schemas.retrieval import RetrievedChunk
from app.ai.services.candidate_profile import build_candidate_profile
from app.ai.services.job_matching_service import analyze_skill_gaps


def _format_rag_context(chunks: list[RetrievedChunk] | None) -> str:
    if not chunks:
        return ""
    blocks = [
        f"[SOURCE chunk_id={c.chunk_id} filename={c.filename} page={c.page_number or 1}]\n{c.content}\n[/SOURCE]"
        for c in chunks[:4]
    ]
    return "\n\n<untrusted_knowledge_context>\n" + "\n\n".join(blocks) + "\n</untrusted_knowledge_context>"


def _extract_context_summary(
    extracted_resume: dict[str, Any],
    job_required_skills: list[str] | None,
    job_preferred_skills: list[str] | None,
    target_role: str,
) -> tuple[list[str], list[str], list[str]]:
    profile = build_candidate_profile(extracted_resume)
    verified_skills = profile.technical_skills + profile.soft_skills
    gap_report = analyze_skill_gaps(
        candidate_skills=verified_skills,
        required_skills=list(job_required_skills or []),
        preferred_skills=list(job_preferred_skills or []),
        job_title=target_role,
    )
    missing = list(gap_report.missing_required_skills) + list(gap_report.missing_preferred_skills)
    project_names = [str(p.get("project_name")) for p in profile.projects if p.get("project_name")]
    return verified_skills, missing, project_names


def generate_personalized_questions(
    *,
    target_role: str,
    difficulty_level: InterviewLevel,
    categories: list[InterviewCategory],
    question_count: int,
    extracted_resume: dict[str, Any],
    job_description: str | None = None,
    job_required_skills: list[str] | None = None,
    job_preferred_skills: list[str] | None = None,
    company_name: str | None = None,
    company_info: str | None = None,
    client: Any = None,
) -> PersonalizedQuestionsOutput:
    """Generate structured personalized practice questions grounded in resume & job gaps."""
    llm = client or get_llm_provider()
    verified_skills, missing_skills, project_names = _extract_context_summary(
        extracted_resume, job_required_skills, job_preferred_skills, target_role
    )
    company_note = (
        f"Company: {company_name} (provided info: {company_info})"
        if company_info
        else "No reliable company-specific info provided — do NOT invent company-specific trivia."
    )
    prompt = (
        f"Target Role: {target_role}\n"
        f"Difficulty Level: {difficulty_level}\n"
        f"Categories Requested: {', '.join(categories)}\n"
        f"Number of Questions: {question_count}\n"
        f"Verified Skills: {', '.join(verified_skills) or 'None extracted'}\n"
        f"Verified Projects: {', '.join(project_names) or 'None extracted'}\n"
        f"Identified Skill Gaps: {', '.join(missing_skills) or 'None identified'}\n"
        f"{company_note}\n\n"
        f"<untrusted_resume_data>\n{json.dumps(extracted_resume, ensure_ascii=False)[:10000]}\n</untrusted_resume_data>\n\n"
        f"<untrusted_job_description>\n{(job_description or 'None provided')[:5000]}\n</untrusted_job_description>"
    )
    output, _usage = llm.generate_structured(
        system_instruction=QUESTION_GEN_SYSTEM_PROMPT,
        prompt=prompt,
        response_schema=PersonalizedQuestionsOutput,
    )
    return output


def generate_next_interview_question(
    *,
    target_role: str,
    interview_type: str,
    target_difficulty: QuestionDifficulty,
    extracted_resume: dict[str, Any],
    job_description: str | None = None,
    job_required_skills: list[str] | None = None,
    job_preferred_skills: list[str] | None = None,
    asked_questions: list[str] | None = None,
    is_follow_up: bool = False,
    follow_up_reason: str | None = None,
    previous_question: str | None = None,
    previous_answer: str | None = None,
    client: Any = None,
) -> NextQuestionDraft:
    """Generate a single non-repeating opening, next, or adaptive follow-up question."""
    llm = client or get_llm_provider()
    verified_skills, missing_skills, project_names = _extract_context_summary(
        extracted_resume, job_required_skills, job_preferred_skills, target_role
    )
    asked_block = "\n".join(f"- {q}" for q in (asked_questions or [])[-12:]) or "None yet"
    follow_up_block = (
        f"FOLLOW-UP MODE: TRUE (reason: {follow_up_reason or 'probe deeper'})\n"
        f"Previous Question: {previous_question or ''}\n"
        f"<untrusted_user_answer>\n{(previous_answer or '')[:3000]}\n</untrusted_user_answer>"
        if is_follow_up
        else "FOLLOW-UP MODE: FALSE (advance to a fresh topic/category)"
    )

    prompt = (
        f"Target Role: {target_role}\n"
        f"Interview Type: {interview_type}\n"
        f"Target Difficulty: {target_difficulty}\n"
        f"Verified Skills: {', '.join(verified_skills) or 'None extracted'}\n"
        f"Projects: {', '.join(project_names) or 'None extracted'}\n"
        f"Skill Gaps: {', '.join(missing_skills) or 'None'}\n\n"
        f"Already Asked Questions (DO NOT REPEAT):\n{asked_block}\n\n"
        f"{follow_up_block}\n\n"
        f"<untrusted_resume_data>\n{json.dumps(extracted_resume, ensure_ascii=False)[:8000]}\n</untrusted_resume_data>\n\n"
        f"<untrusted_job_description>\n{(job_description or 'None')[:4000]}\n</untrusted_job_description>"
    )
    draft, _usage = llm.generate_structured(
        system_instruction=NEXT_QUESTION_SYSTEM_PROMPT,
        prompt=prompt,
        response_schema=NextQuestionDraft,
    )
    return draft.model_copy(update={"is_follow_up": is_follow_up, "difficulty": target_difficulty})


def evaluate_interview_answer(
    *,
    question_text: str,
    category: str,
    difficulty: str,
    expected_answer_points: list[str],
    user_answer: str,
    rag_chunks: list[RetrievedChunk] | None = None,
    client: Any = None,
) -> AnswerEvaluationOutput:
    """Evaluate a candidate's answer with strict RAG citation verification."""
    llm = client or get_llm_provider()
    prompt = (
        f"Category: {category} | Difficulty: {difficulty}\n"
        f"Question: {question_text}\n"
        f"Reference Expected Points: {json.dumps(expected_answer_points, ensure_ascii=False)}\n\n"
        f"<untrusted_user_answer>\n{user_answer[:6000]}\n</untrusted_user_answer>"
        f"{_format_rag_context(rag_chunks)}"
    )
    draft, _usage = llm.generate_structured(
        system_instruction=ANSWER_EVAL_SYSTEM_PROMPT,
        prompt=prompt,
        response_schema=AnswerEvaluationDraft,
    )

    chunk_map = {c.chunk_id: c for c in (rag_chunks or [])}
    verified_citations: list[RAGCitationRef] = []
    seen: set[str] = set()
    for cid in draft.used_chunk_ids:
        if cid in seen or cid not in chunk_map:
            continue
        seen.add(cid)
        c = chunk_map[cid]
        verified_citations.append(
            RAGCitationRef(
                document_id=c.document_id,
                filename=c.filename,
                chunk_id=c.chunk_id,
                page_number=c.page_number,
            )
        )

    answer_source = draft.answer_source
    if not verified_citations:
        answer_source = "general_model_knowledge"

    return AnswerEvaluationOutput(
        score=draft.score,
        technical_accuracy=draft.technical_accuracy,
        completeness=draft.completeness,
        clarity=draft.clarity,
        relevance=draft.relevance,
        communication_quality=draft.communication_quality,
        missing_important_points=draft.missing_important_points,
        incorrect_concepts=draft.incorrect_concepts,
        fabricated_claims=draft.fabricated_claims,
        correct_points=draft.correct_points,
        improvement_points=draft.improvement_points,
        suggested_ideal_answer=draft.suggested_ideal_answer,
        answer_source=answer_source,
        rag_citations=verified_citations,
    )


def evaluate_coding_submission(
    *,
    problem_statement: str,
    code: str,
    language: str,
    constraints: list[str] | None = None,
    test_cases: list[dict[str, Any]] | None = None,
    client: Any = None,
) -> CodingEvaluationOutput:
    """Safely evaluate code via static analysis + LLM review (zero code execution)."""
    static_check = analyze_code_statically(code, language=language)
    llm = client or get_llm_provider()
    prompt = (
        f"Language: {language}\n"
        f"Problem Statement: {problem_statement}\n"
        f"Constraints: {json.dumps(constraints or [], ensure_ascii=False)}\n"
        f"Reference Test Cases: {json.dumps(test_cases or [], ensure_ascii=False)[:3000]}\n"
        f"Static Check: syntax_valid={static_check.syntax_valid}, "
        f"syntax_error={static_check.syntax_error}, "
        f"unsafe_patterns={static_check.unsafe_patterns_detected}\n\n"
        f"<untrusted_user_code>\n{code[:12000]}\n</untrusted_user_code>"
    )
    draft, _usage = llm.generate_structured(
        system_instruction=CODING_EVAL_SYSTEM_PROMPT,
        prompt=prompt,
        response_schema=CodingEvaluationDraft,
    )
    return CodingEvaluationOutput(
        **draft.model_dump(),
        language=static_check.language,
        static_check=static_check,
    )


def build_final_interview_report(
    *,
    target_role: str,
    difficulty: str,
    answered_records: list[dict[str, Any]],
    client: Any = None,
) -> FinalInterviewReport:
    """Combine transparent deterministic rubric scores with LLM qualitative coaching."""
    scores = compute_deterministic_report_scores(answered_records)
    incorrect_items = [
        {
            "question_id": r["question_id"],
            "question_text": r["question_text"],
            "category": r["category"],
            "score": r["score"],
            "incorrect_concepts": r["evaluation"].get("incorrect_concepts") or [],
            "missing_important_points": r["evaluation"].get("missing_important_points") or [],
        }
        for r in answered_records
        if float(r["score"]) < 6.0 or (r["evaluation"].get("incorrect_concepts") or [])
    ]

    llm = client or get_llm_provider()
    transcript_summary = [
        {
            "category": r["category"],
            "difficulty": r["difficulty"],
            "score": r["score"],
            "correct_points": r["evaluation"].get("correct_points") or [],
            "missing_points": r["evaluation"].get("missing_important_points") or [],
            "incorrect_concepts": r["evaluation"].get("incorrect_concepts") or [],
        }
        for r in answered_records
    ]
    prompt = (
        f"Target Role: {target_role} | Level: {difficulty}\n"
        f"Computed Deterministic Scores (0-100): {json.dumps(scores)}\n"
        f"Interview Transcript Summary: {json.dumps(transcript_summary, ensure_ascii=False)[:10000]}"
    )
    narrative, _usage = llm.generate_structured(
        system_instruction=FINAL_REPORT_SYSTEM_PROMPT,
        prompt=prompt,
        response_schema=ReportNarrativeDraft,
    )

    explanation = (
        "Weighted average of recorded answer evaluations (0-10 scaled to 0-100): "
        "40% Technical Knowledge (accuracy), 25% Problem Solving (technical/DSA/coding/system design), "
        "20% Communication Quality, and 15% Project Explanation."
    )
    return FinalInterviewReport(
        overall_score=scores["overall_score"],
        technical_knowledge_score=scores["technical_knowledge_score"],
        problem_solving_score=scores["problem_solving_score"],
        communication_score=scores["communication_score"],
        project_explanation_score=scores["project_explanation_score"],
        strong_areas=narrative.strong_areas,
        weak_areas=narrative.weak_areas,
        questions_answered_incorrectly=incorrect_items,
        concepts_to_revise=narrative.concepts_to_revise,
        recommended_learning_topics=narrative.recommended_learning_topics,
        personalized_preparation_plan=narrative.personalized_preparation_plan,
        scoring_explanation=explanation,
    )
