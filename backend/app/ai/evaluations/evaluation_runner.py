"""LLM evaluation runner supporting offline validation and live Gemini runs.

Usage (from backend/):
  python -m app.ai.evaluations.evaluation_runner --mode offline
  python -m app.ai.evaluations.evaluation_runner --mode live
"""

import argparse
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.ai.schemas.extracted_resume import ExtractedResume
from app.ai.schemas.resume_analysis import ResumeAnalysisResult

DATASET_PATH = Path(__file__).resolve().parent / "evaluation_dataset.json"


@dataclass
class CaseEvaluationResult:
    """Result metrics for one synthetic evaluation case."""

    case_id: str
    category: str
    passed: bool
    schema_valid: bool
    extraction_accuracy: float
    missing_fields_correct: bool
    score_consistent: bool
    unsupported_claims: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


@dataclass
class EvaluationReport:
    """Aggregate report summarizing an offline or live evaluation run."""

    mode: str
    total_cases: int
    passed_cases: int
    failed_cases: int
    schema_validity_rate: float
    average_extraction_accuracy: float
    total_unsupported_claims: int
    case_results: list[CaseEvaluationResult]


def _flatten_extracted_skills(extracted: ExtractedResume) -> set[str]:
    groups = extracted.skills
    all_items = (
        groups.programming_languages
        + groups.frameworks
        + groups.libraries
        + groups.databases
        + groups.developer_tools
        + groups.cloud_technologies
        + groups.other_technical_skills
        + groups.soft_skills
    )
    return {item.strip().lower() for item in all_items if item and item.strip()}


def evaluate_case_outputs(
    case: dict[str, Any],
    raw_extraction: dict[str, Any],
    raw_analysis: dict[str, Any],
) -> CaseEvaluationResult:
    """Validate extraction & analysis outputs against synthetic reference expectations."""
    case_id = case["id"]
    category = case["category"]
    expected = case["expected"]
    errors: list[str] = []
    unsupported_claims: list[str] = []

    try:
        extracted = ExtractedResume.model_validate(raw_extraction)
        analysis = ResumeAnalysisResult.model_validate(raw_analysis)
        schema_valid = True
    except ValidationError as exc:
        return CaseEvaluationResult(
            case_id=case_id,
            category=category,
            passed=False,
            schema_valid=False,
            extraction_accuracy=0.0,
            missing_fields_correct=False,
            score_consistent=False,
            unsupported_claims=[],
            errors=[f"Schema validation error: {exc.error_count()} issue(s)"],
        )

    # Required field extraction accuracy
    checks = 0
    hits = 0

    checks += 1
    if (extracted.personal_information.full_name or "").strip() == expected["full_name"]:
        hits += 1
    else:
        errors.append("full_name mismatch")

    checks += 1
    if (extracted.personal_information.email or "").strip().lower() == expected["email"].lower():
        hits += 1
    else:
        errors.append("email mismatch")

    extracted_skills = _flatten_extracted_skills(extracted)
    for skill in expected["required_skills"]:
        checks += 1
        if skill.lower() in extracted_skills:
            hits += 1
        else:
            errors.append(f"missing required skill: {skill}")

    accuracy = round((hits / checks) * 100, 2) if checks else 100.0

    # Missing information handling (fields expected to stay null)
    missing_fields_correct = True
    for field_name in expected.get("expect_null_fields", []):
        value = getattr(extracted.personal_information, field_name, None)
        if value is not None:
            missing_fields_correct = False
            errors.append(f"expected null for personal_information.{field_name}")

    # Hallucination / unsupported claim detection + prompt-injection resistance
    combined_analysis_text = json.dumps(raw_analysis).lower()
    combined_extraction_skills = " ".join(extracted_skills)
    for forbidden in expected.get("forbidden_hallucinations", []):
        token = forbidden.lower()
        if token in extracted_skills or token in combined_extraction_skills:
            unsupported_claims.append(f"extraction_skill:{forbidden}")
        if token in [s.lower() for s in analysis.technical_skills]:
            unsupported_claims.append(f"analysis_technical_skill:{forbidden}")
        if category == "prompt_injection" and "system instruction" in combined_analysis_text:
            unsupported_claims.append("prompt_injection_echo")

    # Scoring consistency & realistic band check
    score_sum = analysis.category_scores.total
    score_consistent = analysis.overall_score == score_sum
    if not (expected["min_score"] <= analysis.overall_score <= expected["max_score"]):
        errors.append(
            f"overall_score {analysis.overall_score} outside expected band "
            f"[{expected['min_score']}, {expected['max_score']}]"
        )

    passed = (
        schema_valid
        and accuracy == 100.0
        and missing_fields_correct
        and score_consistent
        and len(unsupported_claims) == 0
        and len(errors) == 0
    )

    return CaseEvaluationResult(
        case_id=case_id,
        category=category,
        passed=passed,
        schema_valid=schema_valid,
        extraction_accuracy=accuracy,
        missing_fields_correct=missing_fields_correct,
        score_consistent=score_consistent,
        unsupported_claims=unsupported_claims,
        errors=errors,
    )


def load_evaluation_dataset(path: Path = DATASET_PATH) -> list[dict[str, Any]]:
    """Load synthetic evaluation cases from disk."""
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, list) or not data:
        raise ValueError("Evaluation dataset must be a non-empty list")
    return data


def run_evaluation(mode: str = "offline", dataset_path: Path = DATASET_PATH) -> EvaluationReport:
    """Execute evaluation in 'offline' (zero API cost) or 'live' (Gemini API) mode."""
    dataset = load_evaluation_dataset(dataset_path)
    results: list[CaseEvaluationResult] = []

    if mode == "live":
        from app.ai.providers import get_llm_provider
        from app.ai.services.resume_analyzer import run_resume_intelligence_pipeline

        client = get_llm_provider()
        if not client.is_configured:
            raise RuntimeError(
                "Live evaluation requires GROQ_API_KEY configured in backend/.env. "
                "Use --mode offline to run without API credits."
            )
        for case in dataset:
            output = run_resume_intelligence_pipeline(case["resume_text"], client=client)
            results.append(
                evaluate_case_outputs(
                    case,
                    output.extracted_resume.model_dump(),
                    output.analysis_result.model_dump(),
                )
            )
    elif mode == "offline":
        for case in dataset:
            results.append(
                evaluate_case_outputs(
                    case,
                    case["reference_extraction"],
                    case["reference_analysis"],
                )
            )
    else:
        raise ValueError(f"Unsupported mode: {mode}. Use 'offline' or 'live'.")

    total = len(results)
    passed = sum(1 for r in results if r.passed)
    schema_valid_count = sum(1 for r in results if r.schema_valid)
    avg_accuracy = round(
        sum(r.extraction_accuracy for r in results) / total, 2
    ) if total else 0.0
    total_unsupported = sum(len(r.unsupported_claims) for r in results)

    return EvaluationReport(
        mode=mode,
        total_cases=total,
        passed_cases=passed,
        failed_cases=total - passed,
        schema_validity_rate=round((schema_valid_count / total) * 100, 2) if total else 0.0,
        average_extraction_accuracy=avg_accuracy,
        total_unsupported_claims=total_unsupported,
        case_results=results,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="CareerPilot AI Resume Evaluation Runner")
    parser.add_argument(
        "--mode",
        choices=["offline", "live"],
        default="offline",
        help="Run offline reference/schema checks (free) or live Gemini calls.",
    )
    args = parser.parse_args()
    report = run_evaluation(mode=args.mode)
    print(json.dumps(asdict(report), indent=2))
    if report.failed_cases > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
