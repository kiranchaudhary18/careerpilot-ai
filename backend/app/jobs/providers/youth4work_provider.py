"""Official Youth4work public REST API provider (no API key required).

Base URL: https://mcp.youth4work.com/api/v1/public/tools/
Endpoints:
- POST /search_jobs (query, city, type, page) — 20 results/page, 60 req/min/IP
- POST /get_job (job_id) — full description, company metadata, applyUrl

Features:
- Async httpx client with timeout and safe HTTP/network error mapping.
- Deduplicated skill & field normalization preserving original source fields.
- Lightweight in-process sliding-window rate guard (<= 55 req/min) + TTL cache.
- Never fabricates fallback jobs on error or empty response.
"""

import asyncio
from collections import deque
from dataclasses import dataclass, field
import logging
import re
import threading
import time
from typing import Any

import httpx

from app.core.exceptions import (
    AppException,
    BadRequestError,
    GatewayTimeoutError,
    NotFoundError,
    RateLimitExceededError,
)

logger = logging.getLogger(__name__)

YOUTH4WORK_BASE_URL = "https://mcp.youth4work.com/api/v1/public/tools/"
ALLOWED_JOB_TYPES = frozenset({"full-time", "part-time", "internship", "work-from-home"})
MAX_REQUESTS_PER_MINUTE = 55  # Safety buffer under Youth4work's 60 req/min/IP limit
SEARCH_CACHE_TTL_SECONDS = 300.0
SEARCH_STALE_TTL_SECONDS = 1800.0
DETAIL_CACHE_TTL_SECONDS = 600.0
DEFAULT_TIMEOUT_SECONDS = 15.0

_EXP_RANGE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:-|to|–)\s*(\d+(?:\.\d+)?)", re.IGNORECASE)
_EXP_SINGLE_RE = re.compile(r"(\d+(?:\.\d+)?)")


def dedupe_skills(raw_skills: Any) -> list[str]:
    """Normalize comma-separated string or list into deduplicated, order-preserved skills."""
    items: list[str] = []
    if isinstance(raw_skills, str):
        items = [part.strip() for part in raw_skills.split(",")]
    elif isinstance(raw_skills, list):
        items = [str(part).strip() for part in raw_skills if part is not None]

    seen: set[str] = set()
    cleaned: list[str] = []
    for skill in items:
        if not skill:
            continue
        key = skill.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(skill)
    return cleaned


def parse_experience_range(raw: str | None) -> tuple[float | None, float | None]:
    """Parse Youth4work experienceYears strings like '0 - 1' or '10 - 13'."""
    if not raw or not str(raw).strip():
        return None, None
    text = str(raw).strip()
    match = _EXP_RANGE_RE.search(text)
    if match:
        low, high = float(match.group(1)), float(match.group(2))
        if high < low:
            low, high = high, low
        return low, high
    single = _EXP_SINGLE_RE.search(text)
    if single:
        val = float(single.group(1))
        return val, val
    return None, None


def format_salary_lpa(raw_salary: Any) -> tuple[str | None, int | None, int | None]:
    """Return honest display string + optional numeric range only when supplied by API."""
    if raw_salary is None:
        return None, None, None
    text = str(raw_salary).strip()
    if not text:
        return None, None, None
    display = f"₹{text} LPA" if "lpa" not in text.lower() and "₹" not in text else text
    nums = _EXP_SINGLE_RE.findall(text)
    if len(nums) >= 2:
        low, high = float(nums[0]), float(nums[1])
        if high < low:
            low, high = high, low
        return display, int(low * 100000), int(high * 100000)
    if len(nums) == 1:
        val = int(float(nums[0]) * 100000)
        return display, val, val
    return display, None, None


@dataclass(frozen=True)
class NormalizedJobSummary:
    """Normalized Youth4work search result item (zero invented fields)."""

    job_id: int
    title: str
    company: str
    city: str | None
    job_type: str | None
    experience_years: str | None
    experience_min: float | None
    experience_max: float | None
    salary_display: str | None
    salary_min: int | None
    salary_max: int | None
    skills: list[str]
    government: bool
    posted: str | None
    url: str | None
    source: str = "youth4work"


@dataclass(frozen=True)
class NormalizedJobSearchPage:
    """Normalized paginated response from Youth4work search_jobs."""

    query: str
    city: str | None
    job_type: str | None
    page: int
    page_size: int
    has_more: bool
    results: list[NormalizedJobSummary] = field(default_factory=list)
    browse_all_url: str | None = None


@dataclass(frozen=True)
class NormalizedJobDetail(NormalizedJobSummary):
    """Normalized full job details from Youth4work get_job."""

    state: str | None = None
    company_url: str | None = None
    company_about: str | None = None
    company_website: str | None = None
    courses: list[str] = field(default_factory=list)
    summary: str | None = None
    description: str | None = None
    apply_url: str | None = None
    how_to_apply: str | None = None


def normalize_job_summary(raw: dict[str, Any]) -> NormalizedJobSummary:
    exp_raw = str(raw["experienceYears"]).strip() if raw.get("experienceYears") else None
    exp_min, exp_max = parse_experience_range(exp_raw)
    sal_display, sal_min, sal_max = format_salary_lpa(raw.get("salaryLakhsPerYear"))
    return NormalizedJobSummary(
        job_id=int(raw["id"]),
        title=str(raw.get("title") or "").strip(),
        company=str(raw.get("company") or "").strip(),
        city=str(raw["city"]).strip() if raw.get("city") else None,
        job_type=str(raw["type"]).strip() if raw.get("type") else None,
        experience_years=exp_raw,
        experience_min=exp_min,
        experience_max=exp_max,
        salary_display=sal_display,
        salary_min=sal_min,
        salary_max=sal_max,
        skills=dedupe_skills(raw.get("skills")),
        government=bool(raw.get("government", False)),
        posted=str(raw["posted"]).strip() if raw.get("posted") else None,
        url=str(raw["url"]).strip() if raw.get("url") else None,
    )


def normalize_job_detail(raw: dict[str, Any]) -> NormalizedJobDetail:
    summary = normalize_job_summary(raw)
    raw_courses = raw.get("courses")
    courses = (
        [str(c).strip() for c in raw_courses if c and str(c).strip()]
        if isinstance(raw_courses, list)
        else []
    )
    apply_url = str(raw["applyUrl"]).strip() if raw.get("applyUrl") else summary.url
    return NormalizedJobDetail(
        job_id=summary.job_id,
        title=summary.title,
        company=summary.company,
        city=summary.city,
        job_type=summary.job_type,
        experience_years=summary.experience_years,
        experience_min=summary.experience_min,
        experience_max=summary.experience_max,
        salary_display=summary.salary_display,
        salary_min=summary.salary_min,
        salary_max=summary.salary_max,
        skills=summary.skills,
        government=summary.government,
        posted=summary.posted,
        url=summary.url,
        state=str(raw["state"]).strip() if raw.get("state") else None,
        company_url=str(raw["companyUrl"]).strip() if raw.get("companyUrl") else None,
        company_about=str(raw["companyAbout"]).strip() if raw.get("companyAbout") else None,
        company_website=str(raw["companyWebsite"]).strip() if raw.get("companyWebsite") else None,
        courses=courses,
        summary=str(raw["summary"]).strip() if raw.get("summary") else None,
        description=str(raw["description"]).strip() if raw.get("description") else None,
        apply_url=apply_url,
        how_to_apply=str(raw["howToApply"]).strip() if raw.get("howToApply") else None,
    )


class Youth4workProvider:
    """Async client for Youth4work's official public REST API with caching & rate guard."""

    def __init__(
        self,
        *,
        base_url: str = YOUTH4WORK_BASE_URL,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/") + "/"
        self._timeout = timeout_seconds
        self._transport = transport
        self._lock = threading.Lock()
        self._req_timestamps: deque[float] = deque()
        self._search_cache: dict[tuple, tuple[float, float, NormalizedJobSearchPage]] = {}
        self._detail_cache: dict[int, tuple[float, NormalizedJobDetail]] = {}
        self._refreshing_keys: set[tuple] = set()
        self._shared_client: httpx.AsyncClient | None = None

    def _get_client(self) -> httpx.AsyncClient | None:
        if self._transport is not None:
            return None
        if self._shared_client is None or self._shared_client.is_closed:
            self._shared_client = httpx.AsyncClient(
                timeout=self._timeout,
                headers={"Accept": "application/json", "Content-Type": "application/json"},
                limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
            )
        return self._shared_client

    def _check_rate_limit(self) -> None:
        now = time.monotonic()
        cutoff = now - 60.0
        with self._lock:
            while self._req_timestamps and self._req_timestamps[0] < cutoff:
                self._req_timestamps.popleft()
            if len(self._req_timestamps) >= MAX_REQUESTS_PER_MINUTE:
                wait_sec = max(1, int(60.0 - (now - self._req_timestamps[0])) + 1)
                raise RateLimitExceededError(
                    f"Youth4work public API request limit reached. Please retry in {wait_sec} seconds.",
                    retry_after_seconds=wait_sec,
                    quota_type="rpm",
                )
            self._req_timestamps.append(now)

    async def _post_json(self, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
        self._check_rate_limit()
        url = f"{self._base_url}{endpoint.lstrip('/')}"
        try:
            shared = self._get_client()
            if shared is not None:
                response = await shared.post(url, json=payload)
            else:
                async with httpx.AsyncClient(
                    timeout=self._timeout,
                    transport=self._transport,
                ) as client:
                    response = await client.post(
                        url,
                        json=payload,
                        headers={"Accept": "application/json", "Content-Type": "application/json"},
                    )
        except httpx.TimeoutException as exc:
            logger.warning("Youth4work timeout on %s", endpoint)
            raise GatewayTimeoutError(
                "Youth4work job service timed out. Please try again."
            ) from exc
        except httpx.RequestError as exc:
            logger.warning("Youth4work network error on %s (%s)", endpoint, type(exc).__name__)
            raise AppException(
                "Unable to reach Youth4work live jobs API right now.",
                status_code=503,
            ) from exc

        if response.status_code == 429:
            retry_header = response.headers.get("retry-after")
            retry_sec = int(retry_header) if retry_header and retry_header.isdigit() else 60
            raise RateLimitExceededError(
                "Youth4work API rate limit reached (60 requests/min). Please retry shortly.",
                retry_after_seconds=retry_sec,
                quota_type="rpm",
            )
        if response.status_code == 404:
            raise NotFoundError("This Youth4work job posting was not found or may have expired.")
        if response.status_code == 400:
            raise BadRequestError("Invalid search parameters rejected by Youth4work API.")
        if response.status_code >= 500:
            raise AppException(
                "Youth4work job service is temporarily unavailable.",
                status_code=503,
            )
        if response.status_code >= 400:
            raise AppException(
                f"Youth4work API returned HTTP {response.status_code}.",
                status_code=502,
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise AppException(
                "Youth4work API returned an invalid response format.",
                status_code=502,
            ) from exc
        if not isinstance(data, dict):
            raise AppException(
                "Youth4work API returned an unexpected payload structure.",
                status_code=502,
            )
        return data

    async def _search_jobs_network(
        self,
        *,
        cache_key: tuple,
        clean_query: str,
        clean_city: str | None,
        clean_type: str | None,
        safe_page: int,
    ) -> NormalizedJobSearchPage:
        payload: dict[str, Any] = {"query": clean_query, "page": safe_page}
        if clean_city:
            payload["city"] = clean_city
        if clean_type:
            payload["type"] = clean_type

        data = await self._post_json("search_jobs", payload)
        raw_results = data.get("results") or []
        results = [
            normalize_job_summary(item)
            for item in raw_results
            if isinstance(item, dict) and item.get("id") is not None
        ]
        page_obj = NormalizedJobSearchPage(
            query=clean_query,
            city=clean_city,
            job_type=clean_type,
            page=int(data.get("page") or safe_page),
            page_size=int(data.get("pageSize") or 20),
            has_more=bool(data.get("hasMore", False)),
            results=results,
            browse_all_url=str(data["browseAll"]).strip() if data.get("browseAll") else None,
        )
        now = time.monotonic()
        with self._lock:
            self._search_cache[cache_key] = (
                now + SEARCH_CACHE_TTL_SECONDS,
                now + SEARCH_STALE_TTL_SECONDS,
                page_obj,
            )
            if len(self._search_cache) > 200:
                oldest = sorted(self._search_cache.items(), key=lambda kv: kv[1][0])[:50]
                for k, _ in oldest:
                    self._search_cache.pop(k, None)
        return page_obj

    async def _bg_revalidate_search(
        self,
        cache_key: tuple,
        clean_query: str,
        clean_city: str | None,
        clean_type: str | None,
        safe_page: int,
    ) -> None:
        try:
            await self._search_jobs_network(
                cache_key=cache_key,
                clean_query=clean_query,
                clean_city=clean_city,
                clean_type=clean_type,
                safe_page=safe_page,
            )
        except Exception as exc:
            logger.debug("Youth4work background revalidation skipped (%s)", type(exc).__name__)
        finally:
            with self._lock:
                self._refreshing_keys.discard(cache_key)

    async def search_jobs_with_meta(
        self,
        *,
        query: str,
        city: str | None = None,
        job_type: str | None = None,
        page: int = 1,
    ) -> tuple[NormalizedJobSearchPage, bool]:
        """Search live jobs with stale-while-revalidate; returns (page, is_stale)."""
        clean_query = (query or "").strip()
        if not clean_query:
            raise BadRequestError("Search query is required.")
        clean_city = city.strip() if city and city.strip() else None
        clean_type = job_type.strip().lower() if job_type and job_type.strip() else None
        if clean_type and clean_type not in ALLOWED_JOB_TYPES:
            raise BadRequestError(
                f"Unsupported job type '{clean_type}'. Allowed: {', '.join(sorted(ALLOWED_JOB_TYPES))}."
            )
        safe_page = max(1, int(page))

        cache_key = (clean_query.lower(), (clean_city or "").lower(), clean_type or "", safe_page)
        now = time.monotonic()
        with self._lock:
            cached = self._search_cache.get(cache_key)
            if cached and cached[0] > now:
                return cached[2], False
            if cached and cached[1] > now:
                should_refresh = cache_key not in self._refreshing_keys
                if should_refresh:
                    self._refreshing_keys.add(cache_key)
                stale_page = cached[2]
            else:
                stale_page = None
                should_refresh = False

        if stale_page is not None:
            if should_refresh:
                try:
                    asyncio.get_running_loop().create_task(
                        self._bg_revalidate_search(
                            cache_key,
                            clean_query,
                            clean_city,
                            clean_type,
                            safe_page,
                        )
                    )
                except RuntimeError:
                    with self._lock:
                        self._refreshing_keys.discard(cache_key)
            return stale_page, True

        page_obj = await self._search_jobs_network(
            cache_key=cache_key,
            clean_query=clean_query,
            clean_city=clean_city,
            clean_type=clean_type,
            safe_page=safe_page,
        )
        return page_obj, False

    async def search_jobs(
        self,
        *,
        query: str,
        city: str | None = None,
        job_type: str | None = None,
        page: int = 1,
    ) -> NormalizedJobSearchPage:
        """Search live jobs on Youth4work (20 results/page, cached 5m fresh / 30m SWR)."""
        page_obj, _is_stale = await self.search_jobs_with_meta(
            query=query,
            city=city,
            job_type=job_type,
            page=page,
        )
        return page_obj

    async def get_job(self, job_id: int) -> NormalizedJobDetail:
        """Fetch full live Youth4work job details and application URL (cached 10 minutes)."""
        if job_id <= 0:
            raise BadRequestError("job_id must be a positive integer.")

        now = time.monotonic()
        with self._lock:
            cached = self._detail_cache.get(job_id)
            if cached and cached[0] > now:
                return cached[1]

        data = await self._post_json("get_job", {"job_id": int(job_id)})
        if not data or not data.get("id"):
            raise NotFoundError("This Youth4work job posting was not found or may have expired.")

        detail = normalize_job_detail(data)
        with self._lock:
            self._detail_cache[job_id] = (now + DETAIL_CACHE_TTL_SECONDS, detail)
            if len(self._detail_cache) > 300:
                oldest = sorted(self._detail_cache.items(), key=lambda kv: kv[1][0])[:50]
                for k, _ in oldest:
                    self._detail_cache.pop(k, None)
        return detail


_provider_singleton: Youth4workProvider | None = None
_provider_lock = threading.Lock()


def get_youth4work_provider() -> Youth4workProvider:
    global _provider_singleton
    with _provider_lock:
        if _provider_singleton is None:
            _provider_singleton = Youth4workProvider()
        return _provider_singleton
