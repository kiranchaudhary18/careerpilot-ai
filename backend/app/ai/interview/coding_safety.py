"""Read-only static safety analyzer for submitted interview code.

SECURITY GUARANTEE: Never calls eval(), exec(), compile()-to-run, subprocess, or shell.
"""

import ast
import re

from app.ai.interview.schemas import StaticCodeCheckResult

_UNSAFE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("subprocess/shell execution", re.compile(r"\b(?:subprocess|os\.system|os\.popen|Runtime\.getRuntime|child_process)\b")),
    ("dynamic eval/exec", re.compile(r"\b(?:eval|exec|Function)\s*\(")),
    ("filesystem deletion/write", re.compile(r"\b(?:shutil\.rmtree|os\.remove|rm\s+-rf|fs\.unlink)\b")),
    ("destructive SQL statement", re.compile(r"\b(?:DROP\s+TABLE|TRUNCATE\s+TABLE|DELETE\s+FROM\s+\w+\s*;)", re.IGNORECASE)),
]


def analyze_code_statically(code: str, language: str = "python") -> StaticCodeCheckResult:
    """Safely inspect code syntax (Python AST) and flag unsafe patterns without executing it."""
    lang = (language or "other").strip().lower()
    lines = code.splitlines()
    unsafe_hits = [
        label for label, pattern in _UNSAFE_PATTERNS if pattern.search(code) is not None
    ]

    syntax_valid: bool | None = None
    syntax_error: str | None = None
    if lang == "python":
        try:
            ast.parse(code)
            syntax_valid = True
        except SyntaxError as exc:
            syntax_valid = False
            syntax_error = f"Line {exc.lineno}: {exc.msg}"

    return StaticCodeCheckResult(
        language=lang,
        syntax_valid=syntax_valid,
        syntax_error=syntax_error,
        unsafe_patterns_detected=unsafe_hits,
        line_count=len(lines),
        executed=False,
    )
