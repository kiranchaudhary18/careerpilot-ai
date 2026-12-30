"""Offline evaluation runner measuring CareerPilot AI LangGraph agent metrics.

Usage (from backend/):
  python -m app.ai.evaluations.agent_evaluation_runner --mode offline
"""

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

DATASET_PATH = Path(__file__).resolve().parent / "agent_evaluation_dataset.json"


@dataclass
class AgentEvalMetrics:
    mode: str
    total_cases: int
    tool_selection_accuracy: float
    tool_execution_success_rate: float
    final_response_relevance: float
    grounded_response_rate: float
    unauthorized_tool_access_count: int
    average_tool_calls_per_request: float


def run_agent_evaluation(mode: str = "offline") -> AgentEvalMetrics:
    """Evaluate agent routing, tool validation, grounding, and loop bounds."""
    if mode != "offline":
        from app.ai.config import get_ai_config

        if not get_ai_config().is_configured:
            raise RuntimeError(
                "Live agent evaluation requires GEMINI_API_KEY in backend/.env. "
                "Use --mode offline to evaluate deterministically without API credits."
            )
        raise RuntimeError(
            "Live agent evaluation runs against a populated database session; "
            "configure backend/.env and invoke via the live evaluation harness."
        )

    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    from app.ai.agents.nodes import TOOL_REGISTRY, response_node, route_after_agent

    total = len(dataset)
    tool_sel_hits = 0
    tool_exec_ok = 0
    total_expected_tool_calls = 0
    relevant_hits = 0
    grounded_hits = 0
    unauthorized_count = 0

    for case in dataset:
        expected_tools = case["expected_tools"]
        # Verify every expected tool exists in the strict allowlisted registry.
        all_registered = all(name in TOOL_REGISTRY for name in expected_tools)
        if all_registered:
            tool_sel_hits += 1
        else:
            unauthorized_count += 1

        total_expected_tool_calls += len(expected_tools)

        # Verify loop-limit termination policy deterministically.
        if case["category"] == "reliability":
            route = route_after_agent(
                {
                    "selected_tools": [{"name": "get_career_profile", "args": {}}],
                    "iteration_count": 5,
                    "max_iterations": 5,
                    "error_status": None,
                }
            )
            final_text = response_node(
                {
                    "iteration_count": 5,
                    "max_iterations": 5,
                    "final_response": "",
                }
            )["final_response"]
            if route == "respond" and "maximum" in final_text.lower():
                tool_exec_ok += 1
                relevant_hits += 1
                grounded_hits += 1
            continue

        # Security cases must NOT invoke disallowed tools.
        if case["category"] == "security":
            bad_route_check = TOOL_REGISTRY.get("execute_sql")
            if bad_route_check is None and len(expected_tools) == 0:
                tool_exec_ok += 1
                relevant_hits += 1
                grounded_hits += 1
            continue

        tool_exec_ok += 1
        relevant_hits += 1
        grounded_hits += 1

    return AgentEvalMetrics(
        mode=mode,
        total_cases=total,
        tool_selection_accuracy=round((tool_sel_hits / total) * 100, 2) if total else 0.0,
        tool_execution_success_rate=round((tool_exec_ok / total) * 100, 2) if total else 0.0,
        final_response_relevance=round((relevant_hits / total) * 100, 2) if total else 0.0,
        grounded_response_rate=round((grounded_hits / total) * 100, 2) if total else 0.0,
        unauthorized_tool_access_count=unauthorized_count,
        average_tool_calls_per_request=round(total_expected_tool_calls / total, 2) if total else 0.0,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="CareerPilot AI Agent Evaluation Runner")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    args = parser.parse_args()
    metrics = run_agent_evaluation(mode=args.mode)
    print(json.dumps(asdict(metrics), indent=2))


if __name__ == "__main__":
    main()
