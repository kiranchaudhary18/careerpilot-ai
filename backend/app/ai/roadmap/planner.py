"""Deterministic study scheduler, resource URL validator, timeline & progress calculator."""

import math
from datetime import date, timedelta
from typing import Any
from urllib.parse import urlparse

_DISALLOWED_HOSTS = {"localhost", "127.0.0.1", "example.com", "example.org", "fake.local"}


def validate_resource_url(url: str) -> bool:
    """Validate that an external learning resource URL uses http(s) and a reputable-shaped host."""
    if not url or not isinstance(url, str):
        return False
    cleaned = url.strip()
    try:
        parsed = urlparse(cleaned)
    except ValueError:
        return False
    if parsed.scheme not in {"https", "http"}:
        return False
    host = (parsed.hostname or "").lower()
    if not host or "." not in host:
        return False
    if host in _DISALLOWED_HOSTS or host.endswith(".example") or host.endswith(".local"):
        return False
    if " " in cleaned or "javascript:" in cleaned.lower():
        return False
    return True


def estimate_realistic_timeline(total_hours: float, weekly_hours: float) -> tuple[int, list[str]]:
    """Compute realistic duration in weeks without underestimating study load."""
    assumptions: list[str] = []
    budget = weekly_hours if weekly_hours and weekly_hours > 0 else 10.0
    if not weekly_hours or weekly_hours <= 0:
        assumptions.append("Defaulted weekly study budget to 10 hours/week because none was specified.")
    # Apply a modest 10% buffer for revision/review overhead
    buffered_hours = max(total_hours, 1.0) * 1.10
    weeks = max(1, int(math.ceil(buffered_hours / budget)))
    assumptions.append(
        f"Estimated {weeks} week(s) for {total_hours:.1f} task hours at {budget:.1f} hrs/week (includes 10% revision buffer)."
    )
    return weeks, assumptions


def build_weekly_schedule(
    tasks: list[dict[str, Any]],
    *,
    weekly_hours: float,
    start_date: date,
    rest_weekdays: set[int] | None = None,
    today: date | None = None,
) -> list[dict[str, Any]]:
    """Schedule pending/in-progress tasks into daily slots NEVER exceeding `weekly_hours` per week.

    `rest_weekdays` uses Python weekday integers (0=Mon .. 6=Sun); defaults to {6} (Sunday).
    """
    if weekly_hours <= 0:
        raise ValueError("weekly_hours must be greater than zero")

    rest_days = rest_weekdays if rest_weekdays is not None else {6}
    active_days_per_week = max(1, 7 - len(rest_days))
    daily_cap = round(weekly_hours / active_days_per_week, 2)
    ref_today = today or date.today()

    entries: list[dict[str, Any]] = []
    pending_tasks = [
        t for t in tasks if t.get("status", "pending") in {"pending", "in_progress"}
    ]
    if not pending_tasks:
        return entries

    # Track remaining hours per task
    queue = [
        {
            "task_id": t["id"],
            "remaining": float(t.get("estimated_hours", 1.0)),
            "priority": "high" if t.get("phase_number", 1) <= 2 else ("medium" if t.get("phase_number", 1) <= 4 else "low"),
        }
        for t in pending_tasks
        if float(t.get("estimated_hours", 1.0)) > 0
    ]

    week_hours_used: dict[tuple[int, int], float] = {}
    current_day = start_date
    q_idx = 0
    safety_days = 0

    while q_idx < len(queue) and safety_days < 365:
        safety_days += 1
        iso_year, iso_week, _ = current_day.isocalendar()
        wk_key = (iso_year, iso_week)

        if current_day.weekday() in rest_days:
            entries.append(
                {
                    "task_id": None,
                    "scheduled_date": current_day,
                    "planned_hours": 0.0,
                    "priority": "low",
                    "is_rest_day": True,
                    "status": "scheduled",
                }
            )
            current_day += timedelta(days=1)
            continue

        used_wk = week_hours_used.get(wk_key, 0.0)
        remaining_wk = round(weekly_hours - used_wk, 2)
        if remaining_wk <= 0.01:
            current_day += timedelta(days=1)
            continue

        remaining_day = min(daily_cap, remaining_wk)
        while q_idx < len(queue) and remaining_day > 0.01:
            item = queue[q_idx]
            alloc = round(min(item["remaining"], remaining_day), 2)
            if alloc <= 0:
                q_idx += 1
                continue
            item["remaining"] = round(item["remaining"] - alloc, 2)
            remaining_day = round(remaining_day - alloc, 2)
            week_hours_used[wk_key] = round(week_hours_used.get(wk_key, 0.0) + alloc, 2)

            entries.append(
                {
                    "task_id": item["task_id"],
                    "scheduled_date": current_day,
                    "planned_hours": alloc,
                    "priority": item["priority"],
                    "is_rest_day": False,
                    "status": "overdue" if current_day < ref_today else "scheduled",
                }
            )
            if item["remaining"] <= 0.01:
                q_idx += 1

        current_day += timedelta(days=1)

    return entries


def compute_deterministic_progress(
    *,
    phases: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    weekly_hours_budget: float,
    target_completion_date: date | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    """Calculate exact roadmap completion metrics strictly from database records."""
    total_tasks = len(tasks)
    completed = sum(1 for t in tasks if t.get("status") == "completed")
    in_progress = sum(1 for t in tasks if t.get("status") == "in_progress")
    skipped = sum(1 for t in tasks if t.get("status") == "skipped")
    pending = sum(1 for t in tasks if t.get("status") == "pending")

    effective_total = max(1, total_tasks - skipped) if total_tasks > 0 else 1
    overall_pct = round((completed / effective_total) * 100.0, 2) if total_tasks > 0 else 0.0

    total_actual_hours = round(sum(float(t.get("actual_hours_spent") or 0.0) for t in tasks), 2)
    total_estimated_hours = round(sum(float(t.get("estimated_hours") or 0.0) for t in tasks), 2)
    remaining_hours = round(
        sum(
            float(t.get("estimated_hours") or 0.0)
            for t in tasks
            if t.get("status") in {"pending", "in_progress"}
        ),
        2,
    )

    phase_breakdown: list[dict[str, Any]] = []
    for ph in phases:
        ph_tasks = [t for t in tasks if t.get("phase_id") == ph["id"]]
        ph_total = len(ph_tasks)
        ph_done = sum(1 for t in ph_tasks if t.get("status") == "completed")
        ph_skip = sum(1 for t in ph_tasks if t.get("status") == "skipped")
        ph_eff = max(1, ph_total - ph_skip) if ph_total > 0 else 1
        phase_breakdown.append(
            {
                "phase_id": ph["id"],
                "phase_number": ph["phase_number"],
                "title": ph["title"],
                "total_tasks": ph_total,
                "completed_tasks": ph_done,
                "completion_percentage": round((ph_done / ph_eff) * 100.0, 2) if ph_total > 0 else 0.0,
            }
        )

    ref_today = today or date.today()
    on_track: bool | None = None
    weeks_until_target: float | None = None
    if target_completion_date is not None:
        days_left = (target_completion_date - ref_today).days
        weeks_until_target = round(max(0, days_left) / 7.0, 2)
        capacity_hours = weeks_until_target * max(0.5, weekly_hours_budget)
        on_track = remaining_hours <= capacity_hours

    return {
        "total_tasks": total_tasks,
        "completed_task_count": completed,
        "in_progress_task_count": in_progress,
        "pending_task_count": pending,
        "skipped_task_count": skipped,
        "overall_completion_percentage": overall_pct,
        "total_estimated_hours": total_estimated_hours,
        "total_actual_hours_spent": total_actual_hours,
        "remaining_estimated_hours": remaining_hours,
        "weekly_study_hours_budget": weekly_hours_budget,
        "learning_consistency_percentage": round(
            min(100.0, ((completed + in_progress) / max(1, total_tasks)) * 100.0), 2
        ),
        "weeks_until_target_date": weeks_until_target,
        "on_track_for_target_date": on_track,
        "phase_breakdown": phase_breakdown,
    }
