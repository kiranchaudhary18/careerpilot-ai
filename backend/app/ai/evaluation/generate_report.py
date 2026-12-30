"""CLI Markdown report generator: `python -m app.ai.evaluation.generate_report`."""

import argparse
from pathlib import Path

from app.ai.evaluation.evaluators import run_all_evaluations


def render_markdown_report(report) -> str:
    lines = [
        "# CareerPilot AI — Unified Evaluation Report",
        "",
        f"- **Generated:** `{report.generated_at}`",
        f"- **Mode:** `{report.mode}`",
        f"- **Overall Passed:** `{report.overall_passed}`",
        "",
        "| Module | Dataset | Prompt | Passed | Failed | Key Metrics |",
        "| --- | --- | --- | ---: | ---: | --- |",
    ]
    for m in report.modules:
        metrics_str = ", ".join(f"`{k}={v}`" for k, v in m.metrics.items())
        lines.append(
            f"| {m.module_name} | {m.dataset_version} | {m.prompt_version} | {m.passed_cases} | {m.failed_cases} | {metrics_str} |"
        )
    lines.append("")
    lines.append("## Optimization Recommendations")
    lines.append("")
    for rec in report.optimizations:
        lines.append(f"- **{rec.problem}** — {rec.proposed_change} _(Validation: {rec.validation_test})_")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate unified Markdown evaluation report")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    parser.add_argument("--output", type=str, default="")
    args = parser.parse_args()

    report = run_all_evaluations(mode=args.mode)
    md = render_markdown_report(report)
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
