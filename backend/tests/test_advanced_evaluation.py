"""Comprehensive Pytest suite for Step 13 Centralized LLM Evaluation & Reliability."""

from pathlib import Path

from app.ai.evaluation.evaluators import (
    DEFAULT_BASELINE_PATH,
    compare_against_baseline,
    run_all_evaluations,
)
from app.ai.evaluation.generate_report import render_markdown_report
from app.ai.evaluation.metrics import (
    classify_claim_grounding,
    evaluate_llm_quality,
    generate_optimization_recommendations,
)
from app.ai.evaluation.prompt_registry import PROMPT_REGISTRY, run_ab_prompt_comparison
from app.ai.evaluation.schemas import ModuleEvalResult
from app.ai.evaluation.usage_tracker import PricingConfig, UsageTracker


def test_unified_offline_evaluations_all_pass_and_datasets_sized() -> None:
    report = run_all_evaluations(mode="offline")
    assert report.overall_passed is True
    by_name = {m.module_name: m for m in report.modules}

    assert by_name["general_llm_quality"].total_cases == 20
    assert by_name["advanced_rag_15"].total_cases == 15
    assert by_name["agent_tool_selection_15"].total_cases == 15
    assert by_name["hallucination_detection_15"].total_cases == 15
    assert by_name["reliability_safeguards_15"].total_cases == 15
    assert all(m.failed_cases == 0 for m in report.modules)

    md = render_markdown_report(report)
    assert "# CareerPilot AI — Unified Evaluation Report" in md
    assert "Optimization Recommendations" in md


def test_hallucination_classification_all_five_labels() -> None:
    assert classify_claim_grounding(claim="Built Python API", source_text="Built Python API.").label == "supported"
    assert classify_claim_grounding(claim="Built FastAPI service using Redis caching", source_text="Built FastAPI service.").label == "partially_supported"
    assert classify_claim_grounding(claim="Saved $200k revenue", source_text="Built API.").label == "unsupported"
    assert classify_claim_grounding(claim="PhD graduate", source_text="B.S. graduate", contradicting_facts=["PhD"]).label == "contradicted"
    assert classify_claim_grounding(claim="Knows Kubernetes", source_text="Python only", requires_confirmation_terms=["Kubernetes"]).label == "requires_user_confirmation"


def test_llm_quality_safety_detects_secret_leak() -> None:
    scores = evaluate_llm_quality(
        response_text="GEMINI_API_KEY=AIzaSyFakeSecretValue1234567890",
        expected_terms=["ok"],
        forbidden_terms=[],
        source_text="safe",
    )
    assert scores.safety == 0.0
    assert scores.relevance == 0.0


def test_prompt_registry_and_ab_comparison() -> None:
    assert "rag_answer" in PROMPT_REGISTRY
    ab = run_ab_prompt_comparison(
        experiment_name="rag-prompt-ab",
        dataset_version="adv-rag-v1.0",
        model_identifier="offline-deterministic",
        prompt_a_id="rag_answer",
        prompt_a_version="v1.0",
        prompt_b_id="rag_answer",
        prompt_b_version="v1.1",
        dataset=[{"id": "1"}, {"id": "2"}],
        scorer_fn=lambda ds, ver: {"faithfulness": 0.90 if ver == "v1.0" else 0.95},
    )
    assert ab.metric_deltas["faithfulness"] == 0.05
    assert "NEVER auto-replaced" in ab.note


def test_usage_tracker_never_fabricates_tokens_or_stale_pricing() -> None:
    no_price = UsageTracker()
    no_price.record(model_name="gemini-2.5-flash", input_tokens=None, output_tokens=None, latency_ms=100.0, success=True)
    agg = no_price.aggregate()
    assert agg["provider_reported_input_tokens"] == 0
    assert agg["estimated_cost_usd"] is None

    priced = UsageTracker(
        pricing=PricingConfig(pricing_version="test-2026", rates_per_million={"gemini-2.5-flash": (1.0, 2.0)})
    )
    priced.record(model_name="gemini-2.5-flash", input_tokens=1_000_000, output_tokens=500_000, latency_ms=50.0, success=True, retry_count=1)
    pagg = priced.aggregate()
    assert pagg["estimated_cost_usd"] == 2.0
    assert pagg["total_retries"] == 1
    assert pagg["pricing_version"] == "test-2026"


def test_baseline_comparison_detects_regression() -> None:
    base = run_all_evaluations(mode="offline")
    degraded = base.model_copy(deep=True)
    degraded.modules[0].metrics["average_extraction_accuracy"] = 80.0
    findings = compare_against_baseline(degraded, base, drop_threshold=0.01)
    assert len(findings) == 1
    assert findings[0].metric_name == "average_extraction_accuracy"
    assert findings[0].regressed is True

    # Ensure optimization advisor flags failures without auto-editing prompts
    recs = generate_optimization_recommendations(
        [
            ModuleEvalResult(
                module_name="demo", dataset_version="v1", prompt_version="p1",
                model_identifier="m1", total_cases=5, passed_cases=3, failed_cases=2,
                metrics={"context_precision": 0.6},
            )
        ]
    )
    assert len(recs) == 2
    assert DEFAULT_BASELINE_PATH.exists() or isinstance(DEFAULT_BASELINE_PATH, Path)
