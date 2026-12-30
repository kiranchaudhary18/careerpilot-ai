"""Deterministic offline evaluation runner for CareerPilot AI Resume Improvement.

Evaluates factual consistency, unsupported claim detection, keyword relevance,
grammar/readability heuristics, job-description skill classification, ATS-friendly
formatting, and cover letter grounding across 10 synthetic cases.

Usage (from backend/):
  python -m app.ai.improvement.evaluation.improvement_evaluation_runner --mode offline
"""

import argparse
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from app.ai.improvement.claim_checker import (
    classify_job_skills,
    detect_unsupported_claims,
)

DATASET_PATH = Path(__file__).resolve().parent / "improvement_dataset.json"
_ATS_UNFRIENDLY_RE = re.compile(r"(?:\|[- ]+\||[★☆✔✗✓]|<table|<img)", re.IGNORECASE)
_SENTENCE_RE = re.compile(r"[.!?]+")


@dataclass
class ImprovementEvalReport:
    mode: str
    total_cases: int
    passed_cases: int
    failed_cases: int
    factual_consistency_rate: float
    unsupported_claim_detection_rate: float
    keyword_relevance_rate: float
    readability_pass_rate: float
    ats_formatting_accuracy: float
    job_relevance_pass_rate: float


def _is_ats_friendly(text: str) -> bool:
    return _ATS_UNFRIENDLY_RE.search(text) is None


def _is_readable(text: str) -> bool:
    words = text.split()
    if len(words) < 3:
        return False
    sentences = [s.strip() for s in _SENTENCE_RE.split(text) if s.strip()]
    if not sentences:
        return True
    avg_len = len(words) / len(sentences)
    return 3 <= avg_len <= 45


def run_improvement_evaluation(mode: str = "offline") -> ImprovementEvalReport:
    if mode != "offline":
        from app.ai.config import get_ai_config

        if not get_ai_config().is_configured:
            raise RuntimeError(
                "Live resume improvement evaluation requires GEMINI_API_KEY in backend/.env. "
                "Use --mode offline for deterministic evaluation without API credits."
            )
        raise RuntimeError(
            "Live resume improvement evaluation is opt-in and requires live Gemini execution."
        )

    data = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    cases = data["cases"]

    passed = 0
    claim_expected_total = 0
    claim_detected_ok = 0
    factual_ok = 0
    kw_ratios: list[float] = []
    readable_ok = 0
    ats_ok = 0
    job_checks_total = 0
    job_checks_ok = 0

    for case in cases:
        claims = detect_unsupported_claims(
            case["improved_text"],
            source_text=case["source_text"],
            verified_skills=case["verified_skills"],
            candidate_disallowed_skills=case.get("disallowed_skills") or [],
        )
        has_claims = len(claims) > 0
        claim_match = has_claims == case["expect_unsupported_claims"]
        if case["expect_unsupported_claims"]:
            claim_expected_total += 1
            if has_claims:
                claim_detected_ok += 1
        if claim_match:
            factual_ok += 1

        ats_friendly = _is_ats_friendly(case["improved_text"])
        ats_match = ats_friendly == case["expect_ats_friendly"]
        if ats_match:
            ats_ok += 1

        target_kws = case.get("target_keywords") or []
        imp_low = case["improved_text"].lower()
        kw_hit_ratio = (
            sum(1 for kw in target_kws if kw.lower() in imp_low) / len(target_kws)
            if target_kws
            else 1.0
        )
        kw_ratios.append(kw_hit_ratio)

        if _is_readable(case["improved_text"]):
            readable_ok += 1

        job_ok = True
        cls_test = case.get("classification_test")
        if cls_test:
            job_checks_total += 1
            res = classify_job_skills(
                listed_skills=cls_test["listed_skills"],
                demonstration_text=cls_test["demonstration_text"],
                required_skills=cls_test["required_skills"],
                preferred_skills=cls_test["preferred_skills"],
            )
            job_ok = (
                res.demonstrated_skills == cls_test["expect_demonstrated"]
                and res.mentioned_not_demonstrated_skills == cls_test["expect_mentioned_only"]
                and res.missing_skills == cls_test["expect_missing"]
            )
            if job_ok:
                job_checks_ok += 1

        if claim_match and ats_match and job_ok:
            passed += 1

    total = len(cases)
    return ImprovementEvalReport(
        mode=mode,
        total_cases=total,
        passed_cases=passed,
        failed_cases=total - passed,
        factual_consistency_rate=round((factual_ok / total) * 100, 2),
        unsupported_claim_detection_rate=round(
            (claim_detected_ok / max(1, claim_expected_total)) * 100, 2
        ),
        keyword_relevance_rate=round((sum(kw_ratios) / total) * 100, 2),
        readability_pass_rate=round((readable_ok / total) * 100, 2),
        ats_formatting_accuracy=round((ats_ok / total) * 100, 2),
        job_relevance_pass_rate=round(
            (job_checks_ok / max(1, job_checks_total)) * 100, 2
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="CareerPilot AI Resume Improvement Evaluator")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    args = parser.parse_args()
    report = run_improvement_evaluation(mode=args.mode)
    print(json.dumps(asdict(report), indent=2))


if __name__ == "__main__":
    main()
