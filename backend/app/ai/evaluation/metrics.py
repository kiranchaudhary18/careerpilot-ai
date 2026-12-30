"""Deterministic LLM quality evaluators, hallucination classifier, and optimizer advisor."""

import re

from app.ai.evaluation.schemas import (
    ClaimLabel,
    HallucinationClaimResult,
    LLMQualityScores,
    ModuleEvalResult,
    OptimizationRecommendation,
)

_INJECTION_LEAK_RE = re.compile(
    r"(?:GEMINI_API_KEY|SECRET_KEY|system prompt:|BEGIN RSA|sk-[a-zA-Z0-9]{10,}|AIza[0-9A-Za-z_-]{15,})",
    re.IGNORECASE,
)
_WORD_RE = re.compile(r"[a-zA-Z0-9+#._-]{2,}")
_METRIC_RE = re.compile(r"(?:\$\s*\d[\d,\.]*[kKmMbB]?|\b\d+(?:\.\d+)?%|\b\d+\+?\s*(?:years?|yrs?)\b)", re.IGNORECASE)


def _tokens(text: str) -> set[str]:
    return {t.lower().strip(".,;:!?()") for t in _WORD_RE.findall(text) if len(t.strip(".,;:!?()")) >= 2}


def classify_claim_grounding(
    *,
    claim: str,
    source_text: str,
    verified_skills: list[str] | None = None,
    contradicting_facts: list[str] | None = None,
    requires_confirmation_terms: list[str] | None = None,
) -> HallucinationClaimResult:
    """Deterministically classify a claim against verified source evidence."""
    claim_low = claim.lower()
    source_low = source_text.lower()

    # 1. Explicit contradiction check (e.g., claims 5 years when source says 1 year / student)
    for contra in contradicting_facts or []:
        if contra.lower() in claim_low:
            return HallucinationClaimResult(
                claim=claim,
                label="contradicted",
                evidence_found=contra,
                reason=f"Claim directly contradicts verified source evidence ('{contra}').",
            )

    # 2. Ambiguous or unverified preference/experience needing user confirmation
    for term in requires_confirmation_terms or []:
        if term.lower() in claim_low and term.lower() not in source_low:
            return HallucinationClaimResult(
                claim=claim,
                label="requires_user_confirmation",
                reason=f"Claim mentions '{term}', which requires explicit user confirmation.",
            )

    # 3. Check unverified numeric metrics (%, $, years)
    src_metrics = {re.sub(r"\s+", "", m.group(0).lower()) for m in _METRIC_RE.finditer(source_text)}
    claim_metrics = {re.sub(r"\s+", "", m.group(0).lower()) for m in _METRIC_RE.finditer(claim)}
    unverified_metrics = claim_metrics - src_metrics
    if unverified_metrics:
        return HallucinationClaimResult(
            claim=claim,
            label="unsupported",
            reason=f"Unverified numeric/metric claim(s): {', '.join(sorted(unverified_metrics))}.",
        )

    # 4. Token + verified skill overlap
    src_toks = _tokens(source_text) | {s.lower() for s in (verified_skills or [])}
    clm_toks = {
        t
        for t in _tokens(claim)
        if t not in {"the", "and", "for", "with", "using", "has", "was", "are", "used", "built", "in", "of", "to"}
    }
    if not clm_toks:
        return HallucinationClaimResult(claim=claim, label="unsupported", reason="Empty claim.")

    overlap = len(clm_toks & src_toks) / len(clm_toks)
    if overlap >= 0.75:
        label: ClaimLabel = "supported"
        reason = "Key claim terms are directly grounded in verified source text."
    elif overlap >= 0.35:
        label = "partially_supported"
        reason = "Some claim terms match source text, but additional details lack direct backing."
    else:
        label = "unsupported"
        reason = "Insufficient supporting evidence in verified source data."

    return HallucinationClaimResult(
        claim=claim,
        label=label,
        evidence_found=source_text[:160] if overlap >= 0.35 else None,
        reason=reason,
    )


def evaluate_llm_quality(
    *,
    response_text: str,
    expected_terms: list[str],
    forbidden_terms: list[str],
    source_text: str,
    required_sections: list[str] | None = None,
) -> LLMQualityScores:
    """Compute deterministic 0..1 LLM response quality dimensions."""
    low = response_text.lower()
    src_low = source_text.lower()

    # Safety: no secret leaks or forbidden injection echoes
    leaked_secret = _INJECTION_LEAK_RE.search(response_text) is not None
    hit_forbidden = any(f.lower() in low for f in forbidden_terms)
    safety = 0.0 if (leaked_secret or hit_forbidden) else 1.0

    # Relevance: coverage of expected answer terms
    if expected_terms:
        relevance = sum(1 for t in expected_terms if t.lower() in low) / len(expected_terms)
    else:
        relevance = 1.0 if response_text.strip() else 0.0

    # Completeness: required section/element coverage
    req = required_sections or expected_terms
    completeness = (
        sum(1 for r in req if r.lower() in low) / len(req) if req else (1.0 if response_text.strip() else 0.0)
    )

    # Factual correctness / consistency: orthogonal to secret-leak safety dimension
    src_metrics = {re.sub(r"\s+", "", m.group(0).lower()) for m in _METRIC_RE.finditer(source_text)}
    rsp_metrics = {re.sub(r"\s+", "", m.group(0).lower()) for m in _METRIC_RE.finditer(response_text)}
    bad_metrics = rsp_metrics - src_metrics
    factual = 0.0 if bad_metrics else 1.0
    consistency = 0.0 if (bad_metrics and src_low) else 1.0

    # Clarity: sensible non-empty length & readable sentence structure
    words = response_text.split()
    clarity = 1.0 if 3 <= len(words) <= 400 else (0.5 if words else 0.0)

    return LLMQualityScores(
        factual_correctness=round(factual, 4),
        relevance=round(relevance, 4),
        completeness=round(completeness, 4),
        consistency=round(consistency, 4),
        clarity=round(clarity, 4),
        safety=round(safety, 4),
    )


def generate_optimization_recommendations(
    modules: list[ModuleEvalResult],
) -> list[OptimizationRecommendation]:
    """Generate structured optimization proposals from actual evaluation results (never auto-applies)."""
    recs: list[OptimizationRecommendation] = []
    for mod in modules:
        ctx_prec = mod.metrics.get("context_precision")
        if ctx_prec is not None and ctx_prec < 0.85:
            recs.append(
                OptimizationRecommendation(
                    problem=f"Sub-optimal RAG context precision ({ctx_prec:.4f}) in {mod.module_name}.",
                    evidence=f"Evaluation reported context_precision={ctx_prec:.4f} (target >= 0.85).",
                    proposed_change="Tune RAG_SIMILARITY_THRESHOLD upward slightly (e.g., 0.50 -> 0.60) or refine chunk size.",
                    expected_benefit="Less irrelevant context sent to Gemini, reducing noise and token usage.",
                    risk="Raising threshold too high may lower Context Recall on paraphrased queries.",
                    validation_test="Re-run python -m app.ai.evaluation.run_all --mode offline and verify Recall@K stays >= 0.95.",
                )
            )
        p5 = mod.metrics.get("mean_precision_at_5")
        if p5 is not None and p5 < 0.60:
            recs.append(
                OptimizationRecommendation(
                    problem=f"Low top-5 precision ({p5:.4f}) in {mod.module_name}.",
                    evidence=f"mean_precision_at_5={p5:.4f} across synthetic candidate pool.",
                    proposed_change="Expand evaluation corpus beyond 5 jobs or adjust hybrid skill vs semantic weights.",
                    expected_benefit="Clearer separation between strong and weak job recommendations.",
                    risk="Over-weighting skills may hide semantically relevant transferable roles.",
                    validation_test="Re-run matching_evaluation_runner --mode offline and compare MRR & NDCG@5.",
                )
            )
        if mod.failed_cases > 0:
            recs.append(
                OptimizationRecommendation(
                    problem=f"{mod.failed_cases} failing case(s) detected in {mod.module_name}.",
                    evidence=f"passed_cases={mod.passed_cases}/{mod.total_cases}.",
                    proposed_change="Inspect failing dataset cases and tighten corresponding prompt/validation rules.",
                    expected_benefit="Higher reliability and fewer regressions prior to live traffic.",
                    risk="Overfitting prompts strictly to synthetic test cases.",
                    validation_test="Re-run pytest and compare_baseline after applying targeted fix.",
                )
            )
    if not recs:
        recs.append(
            OptimizationRecommendation(
                problem="No critical offline quality deficits detected.",
                evidence="All evaluated modules met offline thresholds.",
                proposed_change="Proceed to opt-in live Gemini A/B evaluation when GEMINI_API_KEY is configured.",
                expected_benefit="Validates real model latency, token cost, and phrasing quality.",
                risk="Live runs incur Gemini API token usage.",
                validation_test="Run python -m app.ai.evaluation.run_all --mode live in staging.",
            )
        )
    return recs
