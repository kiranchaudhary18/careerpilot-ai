"""Offline/live IR & hybrid job matching evaluation runner.

Calculates deterministic Precision@5, Recall@5, MRR, NDCG@5, and skill-matching accuracy.

Usage (from backend/):
  python -m app.ai.evaluations.matching_evaluation_runner --mode offline
"""

import argparse
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from types import SimpleNamespace

from app.ai.schemas.job_matching import CandidateProfile
from app.ai.services.embedding_service import cosine_similarity
from app.ai.services.job_matching_service import (
    analyze_skill_gaps,
    compute_hybrid_match,
)

DATASET_PATH = Path(__file__).resolve().parent / "matching_evaluation_dataset.json"


@dataclass
class CandidateEvalMetrics:
    candidate_id: str
    ranked_job_ids: list[str]
    precision_at_5: float
    recall_at_5: float
    mrr: float
    ndcg_at_5: float
    skill_accuracy: float


@dataclass
class MatchingEvaluationReport:
    mode: str
    total_candidates: int
    mean_precision_at_5: float
    mean_recall_at_5: float
    mrr: float
    mean_ndcg_at_5: float
    mean_skill_accuracy: float
    candidates: list[CandidateEvalMetrics]


def _dcg_at_k(ranked_ids: list[str], grades: dict[str, int], k: int = 5) -> float:
    score = 0.0
    for idx, jid in enumerate(ranked_ids[:k], start=1):
        rel = grades.get(jid, 0)
        score += (2**rel - 1) / math.log2(idx + 1)
    return score


def _make_job_obj(raw: dict):
    return SimpleNamespace(
        id=raw["id"],
        title=raw["title"],
        company_name=raw["company_name"],
        location=raw["location"],
        employment_type=raw["employment_type"],
        experience_min=raw.get("experience_min"),
        experience_max=raw.get("experience_max"),
        salary_min=raw.get("salary_min"),
        salary_max=raw.get("salary_max"),
        required_skills=raw.get("required_skills", []),
        preferred_skills=raw.get("preferred_skills", []),
        education_requirements=raw.get("education_requirements"),
    )


def run_matching_evaluation(
    mode: str = "offline",
    dataset_path: Path = DATASET_PATH,
) -> MatchingEvaluationReport:
    if mode != "offline":
        from app.ai.services.embedding_service import (
            GeminiEmbeddingService,
            get_embedding_config,
        )

        if not get_embedding_config("query").is_configured:
            raise RuntimeError(
                "Live matching evaluation requires GEMINI_API_KEY in backend/.env. "
                "Use --mode offline to evaluate deterministically without API credits."
            )
        embed_svc = GeminiEmbeddingService(config=get_embedding_config("job"))
    else:
        embed_svc = None

    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    jobs_raw = dataset["jobs"]
    job_objs = {j["id"]: _make_job_obj(j) for j in jobs_raw}

    job_vecs: dict[str, list[float]] = {}
    if mode == "offline":
        for j in jobs_raw:
            job_vecs[j["id"]] = j["offline_vector"]
    else:
        texts = [
            f"{j['title']} {j['location']} Skills: {', '.join(j['required_skills'])}"
            for j in jobs_raw
        ]
        results = embed_svc.embed_batch(texts)
        for j, res in zip(jobs_raw, results):
            job_vecs[j["id"]] = res.vector

    candidate_metrics: list[CandidateEvalMetrics] = []
    for cand in dataset["candidates"]:
        profile = CandidateProfile.model_validate(cand["profile"])
        if mode == "offline":
            cand_vec = cand["offline_vector"]
        else:
            cand_text = f"Skills: {', '.join(profile.technical_skills)} Interests: {', '.join(profile.career_interests)}"
            cand_vec = embed_svc.embed_text(cand_text).vector

        scored: list[tuple[str, float]] = []
        for jid, job_obj in job_objs.items():
            sim = cosine_similarity(cand_vec, job_vecs[jid])
            payload, _ = compute_hybrid_match(
                profile=profile,
                job=job_obj,
                raw_cosine_similarity=sim,
            )
            scored.append((jid, payload.overall_score))

        scored.sort(key=lambda pair: pair[1], reverse=True)
        ranked_ids = [jid for jid, _ in scored]
        grades: dict[str, int] = cand["relevant_grades"]
        relevant_set = {jid for jid, g in grades.items() if g > 0}

        top5 = ranked_ids[:5]
        hits_at_5 = sum(1 for jid in top5 if jid in relevant_set)
        precision_at_5 = round(hits_at_5 / min(5, len(ranked_ids)), 4) if ranked_ids else 0.0
        recall_at_5 = round(hits_at_5 / len(relevant_set), 4) if relevant_set else 0.0

        rr = 0.0
        for rank, jid in enumerate(ranked_ids, start=1):
            if jid in relevant_set:
                rr = round(1.0 / rank, 4)
                break

        dcg = _dcg_at_k(ranked_ids, grades, k=5)
        ideal_ids = sorted(grades.keys(), key=lambda j: grades[j], reverse=True)
        idcg = _dcg_at_k(ideal_ids, grades, k=5)
        ndcg_at_5 = round(dcg / idcg, 4) if idcg > 0 else 0.0

        # Skill matching accuracy check
        checks = 0
        correct = 0
        for jid, exp in cand.get("expected_skill_checks", {}).items():
            j_obj = job_objs[jid]
            gap = analyze_skill_gaps(
                candidate_skills=profile.technical_skills + profile.soft_skills,
                required_skills=j_obj.required_skills,
                preferred_skills=j_obj.preferred_skills,
                job_title=j_obj.title,
            )
            checks += 2
            if sorted(gap.matching_skills) == sorted(exp["matching"]):
                correct += 1
            if sorted(gap.missing_required_skills) == sorted(exp["missing_required"]):
                correct += 1
        skill_acc = round((correct / checks) * 100.0, 2) if checks else 100.0

        candidate_metrics.append(
            CandidateEvalMetrics(
                candidate_id=cand["id"],
                ranked_job_ids=top5,
                precision_at_5=precision_at_5,
                recall_at_5=recall_at_5,
                mrr=rr,
                ndcg_at_5=ndcg_at_5,
                skill_accuracy=skill_acc,
            )
        )

    n = len(candidate_metrics)
    return MatchingEvaluationReport(
        mode=mode,
        total_candidates=n,
        mean_precision_at_5=round(sum(m.precision_at_5 for m in candidate_metrics) / n, 4),
        mean_recall_at_5=round(sum(m.recall_at_5 for m in candidate_metrics) / n, 4),
        mrr=round(sum(m.mrr for m in candidate_metrics) / n, 4),
        mean_ndcg_at_5=round(sum(m.ndcg_at_5 for m in candidate_metrics) / n, 4),
        mean_skill_accuracy=round(sum(m.skill_accuracy for m in candidate_metrics) / n, 2),
        candidates=candidate_metrics,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="CareerPilot AI Job Matching Evaluation")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    args = parser.parse_args()
    report = run_matching_evaluation(mode=args.mode)
    print(json.dumps(asdict(report), indent=2))


if __name__ == "__main__":
    main()
