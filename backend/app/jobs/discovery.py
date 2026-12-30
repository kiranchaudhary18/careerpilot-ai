"""Unified multi-provider job discovery orchestrating Youth4work + Jobicy.

Features:
- Queries Youth4work and Jobicy independently in parallel.
- Partial-failure resilience: if one provider fails, returns the other provider's real jobs
  with an honest provider status notice; if both fail, raises HTTP 503. Never invents dummy jobs.
- Cross-provider deduplication by canonical URL and normalized (title, company).
- Batched Jobicy status checking (cached 15 min): hides 'closed' jobs and never treats
  'unknown' status as 'active'.
- Deterministic resume-based ranking reusing the single 45/20/15/5/15 matching engine.
- Collision-free provider-qualified IDs ('youth4work:<id>', 'jobicy:<id>').
"""

import asyncio
from datetime import datetime, timezone
import logging
import re
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException, BadRequestError, NotFoundError
from app.jobs.matching import (
    compute_unified_job_match,
    generate_jobicy_tags_from_profile,
    generate_queries_from_profile,
    prepare_candidate_profile,
)
from app.jobs.providers.jobicy_provider import get_jobicy_provider
from app.jobs.providers.youth4work_provider import (
    NormalizedJobDetail,
    NormalizedJobSummary,
    get_youth4work_provider,
)
from app.jobs.schemas import (
    ProviderStatusItem,
    UnifiedDiscoveryResponse,
    UnifiedJobRecord,
    make_qualified_id,
    parse_qualified_id,
)
from app.models.job import Job, SavedJob
from app.models.user import User

logger = logging.getLogger(__name__)

_INDIA_MARKERS_RE = re.compile(
    r"\b(india|bengaluru|bangalore|mumbai|delhi|noida|gurgaon|gurugram|hyderabad|pune|chennai|kolkata|ahmedabad|jaipur|apac|anywhere|worldwide|global)\b",
    re.IGNORECASE,
)


def _norm_key(text: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def youth4work_to_unified(
    job: NormalizedJobSummary | NormalizedJobDetail,
    *,
    fetched_at: datetime | None = None,
) -> UnifiedJobRecord:
    """Adapt a Youth4work normalized summary/detail into UnifiedJobRecord."""
    is_detail = isinstance(job, NormalizedJobDetail)
    remote_status: Literal["remote_worldwide", "remote_regional", "onsite", "unknown"] = "onsite"
    if job.job_type and "work-from-home" in job.job_type.lower():
        remote_status = "remote_regional"
    elif not job.city:
        remote_status = "unknown"

    location_parts = [job.city] if job.city else []
    if is_detail and job.state and job.state.lower() not in (job.city or "").lower():
        location_parts.append(job.state)
    location = ", ".join(location_parts) or None

    return UnifiedJobRecord(
        qualified_id=make_qualified_id("youth4work", job.job_id),
        external_job_id=str(job.job_id),
        provider="youth4work",
        title=job.title,
        company=job.company,
        location=location,
        country="India",
        job_description=job.description if is_detail else None,
        summary=job.summary if is_detail else None,
        job_url=job.url,
        application_url=(job.apply_url if is_detail else job.url) or job.url,
        salary=job.salary_display,
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        salary_currency="INR" if job.salary_display else None,
        salary_period="yearly" if job.salary_display else None,
        job_type=job.job_type,
        industry=[],
        skills=list(job.skills),
        published_date=job.posted,
        remote_status=remote_status,
        job_status="active",  # Returned live by Youth4work search/get_job
        fetched_at=fetched_at or datetime.now(timezone.utc),
        company_about=job.company_about if is_detail else None,
        company_website=job.company_website if is_detail else None,
        courses=list(job.courses) if is_detail else [],
        experience_years=job.experience_years,
        experience_min=job.experience_min,
        experience_max=job.experience_max,
        how_to_apply=job.how_to_apply if is_detail else None,
    )


def deduplicate_unified_jobs(jobs: list[UnifiedJobRecord]) -> tuple[list[UnifiedJobRecord], int]:
    """Remove duplicate listings by qualified ID, canonical URL, or normalized (title, company)."""
    seen_qids: set[str] = set()
    seen_urls: set[str] = set()
    seen_sig: set[tuple[str, str]] = set()
    unique: list[UnifiedJobRecord] = []
    removed = 0

    for item in jobs:
        url_key = (item.job_url or "").rstrip("/").lower()
        sig = (_norm_key(item.title), _norm_key(item.company))
        if (
            item.qualified_id in seen_qids
            or (url_key and url_key in seen_urls)
            or (sig[0] and sig[1] and sig in seen_sig)
        ):
            removed += 1
            continue
        seen_qids.add(item.qualified_id)
        if url_key:
            seen_urls.add(url_key)
        if sig[0] and sig[1]:
            seen_sig.add(sig)
        unique.append(item)
    return unique, removed


def saved_provider_urls_for_user(db: Session, user: User | None) -> set[tuple[str, str]]:
    if user is None:
        return set()
    rows = db.execute(
        select(Job.source, Job.job_url)
        .join(SavedJob, SavedJob.job_id == Job.id)
        .where(SavedJob.user_id == user.id, Job.source.in_(["youth4work", "jobicy"]))
    ).all()
    return {(src, url) for src, url in rows if src and url}


async def discover_jobs(
    *,
    db: Session,
    current_user: User | None,
    profile: Any | None,
    resume_id_used: str | None,
    query: str | None = None,
    location: str | None = None,
    job_type: str | None = None,
    provider_filter: str | None = None,
    skills: str | None = None,
    remote_only: bool = False,
    min_match_score: float = 0.0,
    scope: Literal["all", "india", "remote"] = "all",
    use_resume_queries: bool = False,
    page: int = 1,
    page_size: int = 20,
) -> UnifiedDiscoveryResponse:
    """Fetch, verify status, deduplicate, score, filter, and paginate Youth4work + Jobicy."""
    clean_prov = (provider_filter or "").strip().lower()
    include_y4w = clean_prov in {"", "all", "youth4work"}
    include_jobicy = clean_prov in {"", "all", "jobicy"}
    if clean_prov and clean_prov not in {"all", "youth4work", "jobicy"}:
        raise BadRequestError("Unsupported provider filter. Allowed: all, youth4work, jobicy.")

    # Generate PII-free queries per provider
    y4w_queries: list[str] = []
    jobicy_tags: list[str] = []
    if use_resume_queries and profile is not None:
        y4w_queries = generate_queries_from_profile(profile, max_queries=2)
        jobicy_tags = generate_jobicy_tags_from_profile(profile, max_tags=1)
    elif query and query.strip():
        y4w_queries = [query.strip()]
        # Extract first meaningful token as Jobicy tag when concise
        first_token = query.strip().split()[0].lower()
        if len(first_token) >= 2 and "@" not in first_token:
            jobicy_tags = [first_token]
    else:
        y4w_queries = ["Software Developer"]
        jobicy_tags = []

    y4w_provider = get_youth4work_provider()
    jobicy_provider = get_jobicy_provider()
    checked_at = datetime.now(timezone.utc)

    # Map job_type filter cleanly to Youth4work supported types only
    y4w_allowed_types = {"full-time", "part-time", "internship", "work-from-home"}
    y4w_type = job_type.strip().lower() if job_type and job_type.strip().lower() in y4w_allowed_types else None
    if remote_only and not y4w_type:
        y4w_type = "work-from-home"

    async def _fetch_y4w() -> tuple[list[UnifiedJobRecord], bool, bool]:
        all_rows: list[UnifiedJobRecord] = []
        any_more = False
        any_stale = False
        now = datetime.now(timezone.utc)
        city_arg = (
            location
            if (location and location.strip().lower() not in {"remote", "anywhere", "worldwide"})
            else None
        )
        # Parallelize independent Youth4work role queries instead of sequential awaits
        query_results = await asyncio.gather(
            *(
                y4w_provider.search_jobs_with_meta(
                    query=q,
                    city=city_arg,
                    job_type=y4w_type,
                    page=max(1, page),
                )
                for q in y4w_queries
            ),
            return_exceptions=True,
        )
        success_count = 0
        last_exc: Exception | None = None
        for q_out in query_results:
            if isinstance(q_out, BaseException):
                last_exc = q_out if isinstance(q_out, Exception) else Exception(str(q_out))
                continue
            success_count += 1
            res, is_stale = q_out
            if res.has_more:
                any_more = True
            if is_stale:
                any_stale = True
            for s in res.results:
                all_rows.append(youth4work_to_unified(s, fetched_at=now))
        if success_count == 0 and last_exc is not None:
            raise last_exc
        return all_rows, any_more, any_stale

    async def _fetch_jobicy() -> tuple[list[UnifiedJobRecord], bool, bool]:
        tag = jobicy_tags[0] if jobicy_tags else None
        geo = None
        if scope == "india":
            # Fetch broader list and filter conservatively for India/worldwide eligibility
            geo = None
        elif location and location.strip().lower() in {"usa", "uk", "europe", "canada", "australia", "india", "anywhere", "latam", "germany", "france", "apac"}:
            geo = location.strip().lower()

        rows, is_stale = await jobicy_provider.fetch_jobs_with_meta(
            count=60,
            geo=geo,
            tag=tag,
        )
        # Fallback once without tag if narrow tag returns zero jobs (still real live Jobicy data)
        if not rows and tag:
            rows, is_stale = await jobicy_provider.fetch_jobs_with_meta(count=60, geo=geo)

        # Batched Jobicy status verification (15 min cached — does NOT hit API every refresh)
        ext_ids = [r.external_job_id for r in rows[:100]]
        if ext_ids:
            try:
                status_map = await jobicy_provider.get_jobs_status(ext_ids)
                rows = [
                    r.model_copy(update={"job_status": status_map.get(r.external_job_id, "unknown")})
                    for r in rows
                ]
            except AppException as exc:
                logger.warning("Jobicy status check skipped: %s", exc.message)
        return rows, False, is_stale

    tasks: list[tuple[str, Any]] = []
    if include_y4w:
        tasks.append(("youth4work", _fetch_y4w()))
    if include_jobicy:
        tasks.append(("jobicy", _fetch_jobicy()))

    results = await asyncio.gather(*(coro for _, coro in tasks), return_exceptions=True)

    provider_statuses: list[ProviderStatusItem] = []
    raw_items: list[UnifiedJobRecord] = []
    y4w_has_more = False
    stale_providers: list[str] = []
    failures = 0
    failure_messages: list[str] = []

    for (name, _), outcome in zip(tasks, results, strict=True):
        display = "Youth4work" if name == "youth4work" else "Jobicy"
        attr_url = "https://www.cos.youth4work.com/jobs" if name == "youth4work" else "https://jobicy.com"
        if isinstance(outcome, BaseException):
            failures += 1
            msg = outcome.message if isinstance(outcome, AppException) else f"{display} is temporarily unavailable."
            failure_messages.append(f"{display}: {msg}")
            provider_statuses.append(
                ProviderStatusItem(
                    provider=name,  # type: ignore[arg-type]
                    display_name=display,
                    status="unavailable",
                    auth_required=False,
                    count_returned=0,
                    error_message=msg,
                    checked_at=checked_at,
                    attribution_url=attr_url,
                )
            )
            continue

        prov_rows, more_flag, prov_stale = outcome
        if name == "youth4work":
            y4w_has_more = more_flag
        if prov_stale:
            stale_providers.append(name)
        raw_items.extend(prov_rows)
        provider_statuses.append(
            ProviderStatusItem(
                provider=name,  # type: ignore[arg-type]
                display_name=display,
                status="degraded" if prov_stale else "operational",
                auth_required=False,
                count_returned=len(prov_rows),
                checked_at=checked_at,
                attribution_url=attr_url,
            )
        )

    if tasks and failures == len(tasks):
        raise AppException(
            "Unable to retrieve live jobs from configured providers right now. "
            + " ".join(failure_messages),
            status_code=503,
        )

    # Filter out confirmed closed Jobicy listings (never drop unknown silently? keep unknown flagged honestly!)
    closed_filtered = 0
    open_items: list[UnifiedJobRecord] = []
    for item in raw_items:
        if item.job_status == "closed":
            closed_filtered += 1
            continue
        open_items.append(item)

    deduped, duplicates_removed = deduplicate_unified_jobs(open_items)

    # Apply scope, query, location, type, remote, skills filters
    skill_filters = [s.strip().lower() for s in (skills or "").split(",") if s.strip()]
    loc_filter = (location or "").strip().lower()
    type_filter = (job_type or "").strip().lower()
    q_filter = (query or "").strip().lower() if (query and not use_resume_queries) else ""
    saved_pairs = saved_provider_urls_for_user(db, current_user)

    # Precompute canonical candidate tokens ONCE instead of inside every job iteration
    prepared_profile = prepare_candidate_profile(profile) if profile is not None else None

    filtered: list[UnifiedJobRecord] = []
    for item in deduped:
        if scope == "india" and item.provider == "jobicy":
            if not _INDIA_MARKERS_RE.search(item.location or ""):
                continue
        if scope == "remote" and item.provider == "youth4work":
            if item.remote_status not in {"remote_worldwide", "remote_regional"}:
                continue
        if remote_only and item.remote_status not in {"remote_worldwide", "remote_regional"}:
            continue
        if loc_filter and loc_filter not in {"remote", "all"}:
            loc_hay = f"{item.location or ''} {item.country or ''}".lower()
            if loc_filter not in loc_hay and item.remote_status != "remote_worldwide":
                continue
        if type_filter:
            jt = (item.job_type or "").lower()
            if type_filter not in jt:
                continue
        if skill_filters:
            skill_hay = f"{' '.join(item.skills)} {item.title} {item.job_description or ''}".lower()
            if not all(sf in skill_hay for sf in skill_filters):
                continue
        if q_filter and item.provider == "jobicy":
            # Only apply keyword text match on Jobicy if tag fallback ran
            text_hay = f"{item.title} {item.company} {' '.join(item.skills)} {item.summary or ''}".lower()
            q_words = [w for w in re.split(r"\s+", q_filter) if len(w) >= 2 and w not in {"developer", "engineer"}]
            if q_words and not any(w in text_hay for w in q_words):
                continue

        is_saved = bool(item.job_url and (item.provider, item.job_url) in saved_pairs)
        match_obj = None
        if profile is not None:
            match_obj = compute_unified_job_match(
                profile,
                item,
                preferred_city=location,
                preferred_type=job_type,
                prefer_remote=(remote_only or scope == "remote"),
                prepared=prepared_profile,
            )
            if min_match_score > 0 and match_obj.match_percentage < min_match_score:
                continue
        elif min_match_score > 0:
            continue

        # Trim heavy full description from list responses (full text stays on /discover/{qualified_id})
        filtered.append(
            item.model_copy(
                update={
                    "saved": is_saved,
                    "match": match_obj,
                    "job_description": None,
                }
            )
        )

    # Scope-aware priority + match percentage sorting
    def _sort_key(item: UnifiedJobRecord) -> tuple[int, float]:
        scope_boost = 0
        if scope == "india" and item.provider == "youth4work":
            scope_boost = 1
        elif scope == "remote" and item.provider == "jobicy":
            scope_boost = 1
        score = item.match.match_percentage if item.match else -1.0
        return (scope_boost, score)

    filtered.sort(key=_sort_key, reverse=True)

    safe_size = max(1, min(50, int(page_size)))
    total = len(filtered)
    start = 0 if (include_y4w and page > 1 and not include_jobicy) else (max(1, page) - 1) * safe_size
    if start >= total and page > 1 and y4w_has_more:
        paged_items = filtered[:safe_size]
    else:
        paged_items = filtered[start : start + safe_size]

    has_more = (start + safe_size < total) or y4w_has_more
    notice = " · ".join(failure_messages) if failure_messages else None

    return UnifiedDiscoveryResponse(
        scope=scope,
        query=query,
        page=page,
        page_size=safe_size,
        total=total,
        has_more=has_more,
        duplicates_removed=duplicates_removed,
        closed_filtered=closed_filtered,
        queries_used={
            "youth4work": y4w_queries if include_y4w else [],
            "jobicy": jobicy_tags if include_jobicy else [],
        },
        resume_id_used=resume_id_used,
        providers=provider_statuses,
        items=paged_items,
        partial_failure=bool(failures > 0 and failures < len(tasks)),
        is_stale=bool(stale_providers),
        stale_providers=stale_providers,
        notice=notice,
    )


async def get_unified_job_detail(
    qualified_id: str,
    *,
    db: Session,
    current_user: User | None,
) -> UnifiedJobRecord:
    """Fetch live full job details for 'youth4work:<id>' or 'jobicy:<id>'."""
    provider, ext_id = parse_qualified_id(qualified_id)
    if provider is None:
        raise BadRequestError(
            "Invalid provider-qualified job ID. Expected 'jobicy:<id>' or 'youth4work:<id>'."
        )

    if provider == "jobicy":
        jobicy_provider = get_jobicy_provider()
        record = await jobicy_provider.get_job_details(ext_id)
        try:
            st_map = await jobicy_provider.get_jobs_status([ext_id])
            record = record.model_copy(update={"job_status": st_map.get(ext_id, "unknown")})
        except AppException:
            pass
    else:
        if not ext_id.isdigit():
            raise BadRequestError("Youth4work job ID must be numeric.")
        detail = await get_youth4work_provider().get_job(int(ext_id))
        record = youth4work_to_unified(detail)

    saved_pairs = saved_provider_urls_for_user(db, current_user)
    is_saved = bool(record.job_url and (record.provider, record.job_url) in saved_pairs)
    return record.model_copy(update={"saved": is_saved})


async def save_unified_job(
    qualified_id: str,
    *,
    db: Session,
    current_user: User,
) -> tuple[SavedJob, Job]:
    """Idempotently cache a real provider job into `jobs` and bookmark in `saved_jobs`."""
    record = await get_unified_job_detail(qualified_id, db=db, current_user=current_user)
    canonical_url = (
        record.job_url
        or record.application_url
        or (
            f"https://jobicy.com/jobs/{record.external_job_id}"
            if record.provider == "jobicy"
            else f"https://www.cos.youth4work.com/jobs/{record.external_job_id}"
        )
    )[:500]

    job_row = db.execute(
        select(Job).where(Job.job_url == canonical_url, Job.source == record.provider)
    ).scalar_one_or_none()

    if job_row is None:
        job_row = Job(
            title=record.title[:200] or f"{record.provider} Job {record.external_job_id}",
            company_name=record.company[:200] or "Unknown Company",
            company_description=record.company_about,
            location=(record.location or record.country or "Remote / Unspecified")[:200],
            employment_type=(record.job_type or "full-time")[:60],
            experience_min=record.experience_min,
            experience_max=record.experience_max,
            salary_min=record.salary_min,
            salary_max=record.salary_max,
            description=record.job_description or record.summary or f"See original {record.provider} posting.",
            responsibilities=[],
            required_skills=record.skills,
            preferred_skills=[],
            education_requirements=", ".join(record.courses) if record.courses else None,
            job_url=canonical_url,
            source=record.provider,
            is_active=(record.job_status != "closed"),
        )
        db.add(job_row)
        db.flush()
    elif record.job_status == "closed" and job_row.is_active:
        job_row.is_active = False

    saved = db.execute(
        select(SavedJob).where(SavedJob.user_id == current_user.id, SavedJob.job_id == job_row.id)
    ).scalar_one_or_none()
    if saved is None:
        saved = SavedJob(user_id=current_user.id, job_id=job_row.id)
        db.add(saved)
    db.commit()
    db.refresh(saved)
    db.refresh(job_row)
    return saved, job_row


def internal_job_to_unified(job_row: Job) -> UnifiedJobRecord:
    """Convert a stored SQLAlchemy Job row into UnifiedJobRecord for match-details reuse."""
    return UnifiedJobRecord(
        qualified_id=make_qualified_id(job_row.source if job_row.source in {"jobicy", "youth4work"} else "youth4work", job_row.id)
        if job_row.source in {"jobicy", "youth4work"}
        else f"internal:{job_row.id}",
        external_job_id=job_row.id,
        provider="jobicy" if job_row.source == "jobicy" else "youth4work",
        title=job_row.title,
        company=job_row.company_name,
        location=job_row.location,
        job_description=job_row.description,
        job_url=job_row.job_url,
        application_url=job_row.job_url,
        salary=f"{job_row.salary_min:,} - {job_row.salary_max:,}" if (job_row.salary_min and job_row.salary_max) else None,
        salary_min=job_row.salary_min,
        salary_max=job_row.salary_max,
        job_type=job_row.employment_type,
        skills=list(job_row.required_skills or []),
        remote_status="remote_regional" if "remote" in (job_row.location or "").lower() else "unknown",
        job_status="active" if job_row.is_active else "closed",
        fetched_at=job_row.updated_at or datetime.now(timezone.utc),
        experience_min=job_row.experience_min,
        experience_max=job_row.experience_max,
    )


def require_existing_job(db: Session, job_id: str) -> Job:
    job = db.execute(select(Job).where(Job.id == job_id)).scalar_one_or_none()
    if job is None:
        raise NotFoundError("Job not found")
    return job
