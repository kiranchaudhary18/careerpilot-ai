"""Official Jobicy public REST API provider (no API key required).

Verified against live Jobicy API v2.4.1 (https://jobicy.com/api):
- GET https://jobicy.com/api/jobs?count=100&geo=...&industry=...&tag=...
- GET https://jobicy.com/api/jobs?jobId=123456
- GET https://jobicy.com/api/jobs/status?ids=123456,123457 (batches up to 100 IDs)

Features:
- Async httpx client with configurable timeout and bounded transient retry.
- Honors HTTP 429 & Retry-After header; never exposes internal provider errors.
- Separate TTL caches for list queries (10 min), details (15 min), and statuses (15 min).
- HTML entity decoding & tag stripping; conservative skill detection only from real text.
- Respects exact `jobGeo` restrictions — never assumes every listing is worldwide remote.
"""

import asyncio
from datetime import datetime, timezone
import html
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
from app.jobs.schemas import (
    JobLifecycleStatus,
    RemoteStatus,
    UnifiedJobRecord,
    make_qualified_id,
)

logger = logging.getLogger(__name__)

JOBICY_JOBS_URL = "https://jobicy.com/api/jobs"
JOBICY_STATUS_URL = "https://jobicy.com/api/jobs/status"
DEFAULT_TIMEOUT_SECONDS = 15.0
MAX_TRANSIENT_RETRIES = 1
MAX_STATUS_BATCH_SIZE = 100
MAX_LIST_COUNT = 100

LIST_CACHE_TTL_SECONDS = 600.0
LIST_STALE_TTL_SECONDS = 1800.0
DETAIL_CACHE_TTL_SECONDS = 900.0
STATUS_CACHE_TTL_SECONDS = 900.0

_HTML_BLOCK_RE = re.compile(r"</?(?:p|div|br|li|ul|ol|h[1-6]|tr)[^>]*>", re.IGNORECASE)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_MULTI_SPACE_RE = re.compile(r"[ \t]+")
_MULTI_NL_RE = re.compile(r"\n{3,}")
_WORLDWIDE_RE = re.compile(r"\b(anywhere|worldwide|global|all countries|remote worldwide)\b", re.IGNORECASE)

# Conservative canonical tech-skill vocabulary extracted ONLY when explicitly present in job text.
_KNOWN_SKILL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Python", re.compile(r"\bpython\b", re.IGNORECASE)),
    ("JavaScript", re.compile(r"\bjavascript\b", re.IGNORECASE)),
    ("TypeScript", re.compile(r"\btypescript\b", re.IGNORECASE)),
    ("React", re.compile(r"\breact(?:\.js|js)?\b", re.IGNORECASE)),
    ("Next.js", re.compile(r"\bnext\.?js\b", re.IGNORECASE)),
    ("Node.js", re.compile(r"\bnode(?:\.js|js)\b", re.IGNORECASE)),
    ("Angular", re.compile(r"\bangular(?:js)?\b", re.IGNORECASE)),
    ("Vue.js", re.compile(r"\bvue(?:\.js|js)?\b", re.IGNORECASE)),
    ("Java", re.compile(r"\bjava\b(?!script)", re.IGNORECASE)),
    ("Spring Boot", re.compile(r"\bspring\s+boot\b", re.IGNORECASE)),
    ("Go", re.compile(r"\bgolang\b|\bgo\s+(?:engineer|developer|services|backend)\b", re.IGNORECASE)),
    ("Rust", re.compile(r"\brust\b", re.IGNORECASE)),
    ("C++", re.compile(r"\bc\+\+", re.IGNORECASE)),
    ("C#", re.compile(r"\bc#|csharp", re.IGNORECASE)),
    (".NET", re.compile(r"(?:asp)?\.net\b", re.IGNORECASE)),
    ("PHP", re.compile(r"\bphp\b", re.IGNORECASE)),
    ("Ruby", re.compile(r"\bruby(?:\s+on\s+rails)?\b", re.IGNORECASE)),
    ("FastAPI", re.compile(r"\bfastapi\b", re.IGNORECASE)),
    ("Django", re.compile(r"\bdjango\b", re.IGNORECASE)),
    ("Flask", re.compile(r"\bflask\b", re.IGNORECASE)),
    ("Express", re.compile(r"\bexpress(?:\.js|js)\b", re.IGNORECASE)),
    ("GraphQL", re.compile(r"\bgraphql\b", re.IGNORECASE)),
    ("REST API", re.compile(r"\brest(?:ful)?\s+apis?\b", re.IGNORECASE)),
    ("SQL", re.compile(r"\bsql\b", re.IGNORECASE)),
    ("PostgreSQL", re.compile(r"\bpostgres(?:ql)?\b", re.IGNORECASE)),
    ("MySQL", re.compile(r"\bmysql\b", re.IGNORECASE)),
    ("MongoDB", re.compile(r"\bmongodb\b", re.IGNORECASE)),
    ("Redis", re.compile(r"\bredis\b", re.IGNORECASE)),
    ("Docker", re.compile(r"\bdocker\b", re.IGNORECASE)),
    ("Kubernetes", re.compile(r"\bkubernetes\b|\bk8s\b", re.IGNORECASE)),
    ("AWS", re.compile(r"\baws\b|\bamazon web services\b", re.IGNORECASE)),
    ("GCP", re.compile(r"\bgcp\b|\bgoogle cloud\b", re.IGNORECASE)),
    ("Azure", re.compile(r"\bazure\b", re.IGNORECASE)),
    ("Terraform", re.compile(r"\bterraform\b", re.IGNORECASE)),
    ("CI/CD", re.compile(r"\bci/cd\b", re.IGNORECASE)),
    ("Git", re.compile(r"\bgit\b", re.IGNORECASE)),
    ("HTML", re.compile(r"\bhtml5?\b", re.IGNORECASE)),
    ("CSS", re.compile(r"\bcss3?\b|\btailwind\b", re.IGNORECASE)),
    ("PyTorch", re.compile(r"\bpytorch\b", re.IGNORECASE)),
    ("TensorFlow", re.compile(r"\btensorflow\b", re.IGNORECASE)),
    ("LLM", re.compile(r"\bllms?\b|\blarge language models?\b", re.IGNORECASE)),
    ("RAG", re.compile(r"\brag\b|\bretrieval[- ]augmented\b", re.IGNORECASE)),
    ("LangChain", re.compile(r"\blangchain\b|\blanggraph\b", re.IGNORECASE)),
    ("Machine Learning", re.compile(r"\bmachine learning\b", re.IGNORECASE)),
    ("NLP", re.compile(r"\bnlp\b|\bnatural language processing\b", re.IGNORECASE)),
    ("Spark", re.compile(r"\bapache spark\b|\bpyspark\b", re.IGNORECASE)),
    ("Kafka", re.compile(r"\bkafka\b", re.IGNORECASE)),
    ("Airflow", re.compile(r"\bairflow\b", re.IGNORECASE)),
    ("Snowflake", re.compile(r"\bsnowflake\b", re.IGNORECASE)),
]


def clean_html_text(raw: str | None) -> str | None:
    """Decode HTML entities and strip markup into readable plain text."""
    if not raw or not str(raw).strip():
        return None
    text = _HTML_BLOCK_RE.sub("\n", str(raw))
    text = _HTML_TAG_RE.sub("", text)
    text = html.unescape(text)
    text = text.replace("\xa0", " ")
    text = _MULTI_SPACE_RE.sub(" ", text)
    lines = [line.strip() for line in text.splitlines()]
    joined = "\n".join(line for line in lines if line)
    joined = _MULTI_NL_RE.sub("\n\n", joined).strip()
    return joined or None


def extract_skills_from_text(*parts: str | None) -> list[str]:
    """Conservatively detect canonical technical skills strictly present in job text."""
    blob = "\n".join(p for p in parts if p)
    if not blob:
        return []
    found: list[str] = []
    for label, pattern in _KNOWN_SKILL_PATTERNS:
        if pattern.search(blob):
            found.append(label)
    return found


def _format_jobicy_salary(
    salary_min: Any,
    salary_max: Any,
    currency: str | None,
    period: str | None,
) -> tuple[str | None, int | None, int | None]:
    lo = int(salary_min) if isinstance(salary_min, (int, float)) and salary_min > 0 else None
    hi = int(salary_max) if isinstance(salary_max, (int, float)) and salary_max > 0 else None
    if lo is None and hi is None:
        return None, None, None
    cur = (currency or "").strip().upper()
    prefix = f"{cur} " if cur else ""
    if lo is not None and hi is not None and hi != lo:
        amount = f"{prefix}{lo:,} - {hi:,}"
    else:
        val = lo if lo is not None else hi
        amount = f"{prefix}{val:,}"
    suffix = f" / {period.strip().lower()}" if period and period.strip() else ""
    return f"{amount}{suffix}", lo, hi


def _classify_remote_status(job_geo: str | None) -> RemoteStatus:
    if not job_geo or not job_geo.strip():
        return "unknown"
    if _WORLDWIDE_RE.search(job_geo):
        return "remote_worldwide"
    return "remote_regional"


def _normalize_job_status(raw_status: Any) -> JobLifecycleStatus:
    text = str(raw_status or "").strip().lower()
    if text == "active":
        return "active"
    if text == "closed":
        return "closed"
    return "unknown"


def _parse_jobicy_experience_hint(job_level: str | None) -> tuple[float | None, float | None]:
    """Map explicit Jobicy jobLevel labels conservatively without fabricating exact years."""
    level = (job_level or "").strip().lower()
    if not level or level == "any":
        return None, None
    if "intern" in level:
        return 0.0, 1.0
    if "entry" in level or "junior" in level:
        return 0.0, 2.0
    if "mid" in level:
        return 2.0, 5.0
    if "senior" in level:
        return 4.0, None
    if "director" in level or "vp" in level or "exec" in level:
        return 8.0, None
    return None, None


def normalize_job(
    raw: dict[str, Any],
    *,
    job_status: JobLifecycleStatus = "unknown",
    fetched_at: datetime | None = None,
) -> UnifiedJobRecord:
    """Normalize a raw Jobicy API object into CareerPilot AI's UnifiedJobRecord."""
    ext_id = str(raw.get("id") or "").strip()
    title = clean_html_text(raw.get("jobTitle")) or "Untitled Role"
    company = clean_html_text(raw.get("companyName")) or "Unknown Company"
    job_geo_raw = str(raw.get("jobGeo") or "").strip()
    location = re.sub(r"\s{2,}", " ", job_geo_raw) or None
    country = location

    description = clean_html_text(raw.get("jobDescription"))
    summary = clean_html_text(raw.get("jobExcerpt"))

    raw_industry = raw.get("jobIndustry")
    industry = (
        [str(i).strip() for i in raw_industry if i and str(i).strip()]
        if isinstance(raw_industry, list)
        else ([str(raw_industry).strip()] if isinstance(raw_industry, str) and raw_industry.strip() else [])
    )

    raw_types = raw.get("jobTypeSlugs") or raw.get("jobType")
    job_type: str | None = None
    if isinstance(raw_types, list) and raw_types:
        job_type = str(raw_types[0]).strip().lower() or None
    elif isinstance(raw_types, str) and raw_types.strip():
        job_type = raw_types.strip().lower()

    job_level = str(raw.get("jobLevel") or "").strip() or None
    exp_min, exp_max = _parse_jobicy_experience_hint(job_level)
    sal_currency = str(raw.get("salaryCurrency") or "").strip().upper() or None
    sal_period = str(raw.get("salaryPeriod") or "").strip().lower() or None
    sal_display, sal_min, sal_max = _format_jobicy_salary(
        raw.get("salaryMin"),
        raw.get("salaryMax"),
        sal_currency,
        sal_period,
    )

    url = str(raw.get("url") or "").strip() or None
    skills = extract_skills_from_text(title, summary, description)

    # Check expiry date conservatively: only flag closed if expiry clearly passed, never assume active.
    resolved_status = job_status
    expiry_raw = str(raw.get("expiryDate") or "").strip() or None
    if resolved_status == "unknown" and expiry_raw:
        try:
            expiry_dt = datetime.fromisoformat(expiry_raw.replace("Z", "+00:00"))
            if expiry_dt.tzinfo is None:
                expiry_dt = expiry_dt.replace(tzinfo=timezone.utc)
            if expiry_dt < datetime.now(timezone.utc):
                resolved_status = "closed"
        except ValueError:
            pass

    return UnifiedJobRecord(
        qualified_id=make_qualified_id("jobicy", ext_id),
        external_job_id=ext_id,
        provider="jobicy",
        title=title,
        company=company,
        location=location,
        country=country,
        job_description=description,
        summary=summary,
        job_url=url,
        application_url=url,
        salary=sal_display,
        salary_min=sal_min,
        salary_max=sal_max,
        salary_currency=sal_currency,
        salary_period=sal_period,
        job_type=job_type,
        job_level=job_level,
        industry=industry,
        skills=skills,
        published_date=str(raw.get("pubDate") or "").strip() or None,
        expiry_date=expiry_raw,
        remote_status=_classify_remote_status(location),
        job_status=resolved_status,
        fetched_at=fetched_at or datetime.now(timezone.utc),
        company_logo=str(raw.get("companyLogo") or "").strip() or None,
        experience_years=job_level,
        experience_min=exp_min,
        experience_max=exp_max,
    )


def handle_provider_errors(response: httpx.Response, *, context: str) -> None:
    """Convert non-2xx Jobicy HTTP responses into safe CareerPilot exceptions."""
    code = response.status_code
    if code < 400:
        return
    if code == 429:
        retry_hdr = response.headers.get("retry-after")
        retry_sec = int(retry_hdr) if retry_hdr and retry_hdr.isdigit() else 60
        raise RateLimitExceededError(
            "Jobicy API rate limit reached. Please retry shortly.",
            retry_after_seconds=retry_sec,
            quota_type="rpm",
        )
    if code == 404:
        raise NotFoundError("This Jobicy job posting was not found or is no longer available.")
    if code == 400:
        raise BadRequestError("Invalid search parameters rejected by Jobicy API.")
    if code >= 500:
        logger.warning("Jobicy HTTP %s during %s", code, context)
        raise AppException(
            "Jobicy job service is temporarily unavailable.",
            status_code=503,
        )
    logger.warning("Unexpected Jobicy HTTP %s during %s", code, context)
    raise AppException(
        "Unable to retrieve listings from Jobicy right now.",
        status_code=502,
    )


class JobicyProvider:
    """Async client for Jobicy's official public REST API with TTL caching."""

    def __init__(
        self,
        *,
        jobs_url: str = JOBICY_JOBS_URL,
        status_url: str = JOBICY_STATUS_URL,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._jobs_url = jobs_url
        self._status_url = status_url
        self._timeout = timeout_seconds
        self._transport = transport
        self._lock = threading.Lock()
        self._list_cache: dict[tuple, tuple[float, float, list[UnifiedJobRecord]]] = {}
        self._detail_cache: dict[str, tuple[float, UnifiedJobRecord]] = {}
        self._status_cache: dict[str, tuple[float, JobLifecycleStatus]] = {}
        self._refreshing_keys: set[tuple] = set()
        self._shared_client: httpx.AsyncClient | None = None

    def _get_client(self) -> httpx.AsyncClient | None:
        if self._transport is not None:
            return None
        if self._shared_client is None or self._shared_client.is_closed:
            self._shared_client = httpx.AsyncClient(
                timeout=self._timeout,
                follow_redirects=True,
                headers={"Accept": "application/json", "User-Agent": "CareerPilotAI/1.0"},
                limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
            )
        return self._shared_client

    async def _get_json(self, url: str, params: dict[str, Any], *, context: str) -> dict[str, Any]:
        last_exc: Exception | None = None
        for attempt in range(MAX_TRANSIENT_RETRIES + 1):
            try:
                shared = self._get_client()
                if shared is not None:
                    response = await shared.get(url, params=params)
                else:
                    async with httpx.AsyncClient(
                        timeout=self._timeout,
                        follow_redirects=True,
                        transport=self._transport,
                        headers={"Accept": "application/json", "User-Agent": "CareerPilotAI/1.0"},
                    ) as client:
                        response = await client.get(url, params=params)
            except httpx.TimeoutException as exc:
                last_exc = exc
                if attempt < MAX_TRANSIENT_RETRIES:
                    await asyncio.sleep(0.4)
                    continue
                logger.warning("Jobicy timeout during %s", context)
                raise GatewayTimeoutError(
                    "Jobicy job service timed out. Please try again."
                ) from exc
            except httpx.RequestError as exc:
                last_exc = exc
                if attempt < MAX_TRANSIENT_RETRIES:
                    await asyncio.sleep(0.4)
                    continue
                logger.warning("Jobicy network error during %s (%s)", context, type(exc).__name__)
                raise AppException(
                    "Unable to reach Jobicy live jobs API right now.",
                    status_code=503,
                ) from exc

            if response.status_code >= 500 and attempt < MAX_TRANSIENT_RETRIES:
                await asyncio.sleep(0.4)
                continue

            handle_provider_errors(response, context=context)
            try:
                payload = response.json()
            except ValueError as exc:
                raise AppException(
                    "Jobicy API returned an invalid response format.",
                    status_code=502,
                ) from exc
            if not isinstance(payload, dict):
                raise AppException(
                    "Jobicy API returned an unexpected payload structure.",
                    status_code=502,
                )
            return payload

        raise AppException(
            "Jobicy job service is temporarily unavailable.",
            status_code=503,
        ) from last_exc

    async def _fetch_jobs_network(
        self,
        *,
        cache_key: tuple,
        safe_count: int,
        clean_geo: str | None,
        clean_industry: str | None,
        clean_tag: str | None,
    ) -> list[UnifiedJobRecord]:
        params: dict[str, Any] = {"count": safe_count}
        if clean_geo:
            params["geo"] = clean_geo
        if clean_industry:
            params["industry"] = clean_industry
        if clean_tag:
            params["tag"] = clean_tag

        payload = await self._get_json(self._jobs_url, params, context="fetch_jobs")
        raw_jobs = payload.get("jobs") or []
        fetched_at = datetime.now(timezone.utc)
        records = [
            normalize_job(raw, fetched_at=fetched_at)
            for raw in raw_jobs
            if isinstance(raw, dict) and raw.get("id") is not None
        ]
        now = time.monotonic()
        with self._lock:
            self._list_cache[cache_key] = (
                now + LIST_CACHE_TTL_SECONDS,
                now + LIST_STALE_TTL_SECONDS,
                records,
            )
            if len(self._list_cache) > 100:
                oldest = sorted(self._list_cache.items(), key=lambda kv: kv[1][0])[:25]
                for key, _ in oldest:
                    self._list_cache.pop(key, None)
        return records

    async def _bg_revalidate_jobs(
        self,
        cache_key: tuple,
        safe_count: int,
        clean_geo: str | None,
        clean_industry: str | None,
        clean_tag: str | None,
    ) -> None:
        try:
            await self._fetch_jobs_network(
                cache_key=cache_key,
                safe_count=safe_count,
                clean_geo=clean_geo,
                clean_industry=clean_industry,
                clean_tag=clean_tag,
            )
        except Exception as exc:
            logger.debug("Jobicy background revalidation skipped (%s)", type(exc).__name__)
        finally:
            with self._lock:
                self._refreshing_keys.discard(cache_key)

    async def fetch_jobs_with_meta(
        self,
        *,
        count: int = 50,
        geo: str | None = None,
        industry: str | None = None,
        tag: str | None = None,
    ) -> tuple[list[UnifiedJobRecord], bool]:
        """Fetch live jobs with stale-while-revalidate; returns (records, is_stale)."""
        safe_count = max(1, min(MAX_LIST_COUNT, int(count)))
        clean_geo = geo.strip().lower() if geo and geo.strip() else None
        clean_industry = industry.strip().lower() if industry and industry.strip() else None
        clean_tag = tag.strip().lower() if tag and tag.strip() else None

        cache_key = (safe_count, clean_geo or "", clean_industry or "", clean_tag or "")
        now = time.monotonic()
        with self._lock:
            cached = self._list_cache.get(cache_key)
            if cached and cached[0] > now:
                return [item.model_copy() for item in cached[2]], False
            if cached and cached[1] > now:
                should_refresh = cache_key not in self._refreshing_keys
                if should_refresh:
                    self._refreshing_keys.add(cache_key)
                stale_records = [item.model_copy() for item in cached[2]]
            else:
                stale_records = None
                should_refresh = False

        if stale_records is not None:
            if should_refresh:
                try:
                    asyncio.get_running_loop().create_task(
                        self._bg_revalidate_jobs(
                            cache_key,
                            safe_count,
                            clean_geo,
                            clean_industry,
                            clean_tag,
                        )
                    )
                except RuntimeError:
                    with self._lock:
                        self._refreshing_keys.discard(cache_key)
            return stale_records, True

        records = await self._fetch_jobs_network(
            cache_key=cache_key,
            safe_count=safe_count,
            clean_geo=clean_geo,
            clean_industry=clean_industry,
            clean_tag=clean_tag,
        )
        return [item.model_copy() for item in records], False

    async def fetch_jobs(
        self,
        *,
        count: int = 50,
        geo: str | None = None,
        industry: str | None = None,
        tag: str | None = None,
    ) -> list[UnifiedJobRecord]:
        """Fetch live jobs from Jobicy using documented filters (cached 10m fresh / 30m SWR)."""
        records, _is_stale = await self.fetch_jobs_with_meta(
            count=count,
            geo=geo,
            industry=industry,
            tag=tag,
        )
        return records

    async def get_job_details(self, job_id: str | int) -> UnifiedJobRecord:
        """Fetch a single live Jobicy job via GET /api/jobs?jobId=<id> (cached 15 minutes)."""
        clean_id = str(job_id).strip()
        if not clean_id or not clean_id.isdigit() or int(clean_id) <= 0:
            raise BadRequestError("Jobicy job_id must be a positive numeric ID.")

        now = time.monotonic()
        with self._lock:
            cached = self._detail_cache.get(clean_id)
            if cached and cached[0] > now:
                return cached[1].model_copy()

        payload = await self._get_json(
            self._jobs_url,
            {"jobId": clean_id},
            context="get_job_details",
        )
        raw_jobs = payload.get("jobs") or []
        matched = next(
            (j for j in raw_jobs if isinstance(j, dict) and str(j.get("id")) == clean_id),
            None,
        )
        if matched is None:
            raise NotFoundError("This Jobicy job posting was not found or may have closed.")

        # Attach cached status if we have one (never assume active if unknown).
        with self._lock:
            st_cached = self._status_cache.get(clean_id)
            current_status: JobLifecycleStatus = (
                st_cached[1] if st_cached and st_cached[0] > now else "unknown"
            )

        record = normalize_job(matched, job_status=current_status, fetched_at=datetime.now(timezone.utc))
        with self._lock:
            self._detail_cache[clean_id] = (now + DETAIL_CACHE_TTL_SECONDS, record)
            if len(self._detail_cache) > 300:
                oldest = sorted(self._detail_cache.items(), key=lambda kv: kv[1][0])[:50]
                for key, _ in oldest:
                    self._detail_cache.pop(key, None)
        return record.model_copy()

    async def get_jobs_status(self, job_ids: list[str | int]) -> dict[str, JobLifecycleStatus]:
        """Batch-check Jobicy job statuses (up to 100 IDs/request, cached 15 minutes)."""
        cleaned_ids: list[str] = []
        seen: set[str] = set()
        for jid in job_ids:
            s = str(jid).strip()
            if s.isdigit() and int(s) > 0 and s not in seen:
                seen.add(s)
                cleaned_ids.append(s)
        if not cleaned_ids:
            return {}

        now = time.monotonic()
        results: dict[str, JobLifecycleStatus] = {}
        missing: list[str] = []
        with self._lock:
            for jid in cleaned_ids:
                cached = self._status_cache.get(jid)
                if cached and cached[0] > now:
                    results[jid] = cached[1]
                else:
                    missing.append(jid)

        for i in range(0, len(missing), MAX_STATUS_BATCH_SIZE):
            batch = missing[i : i + MAX_STATUS_BATCH_SIZE]
            payload = await self._get_json(
                self._status_url,
                {"ids": ",".join(batch)},
                context="get_jobs_status",
            )
            returned_map: dict[str, JobLifecycleStatus] = {}
            for entry in payload.get("jobs") or []:
                if isinstance(entry, dict) and entry.get("id") is not None:
                    returned_map[str(entry["id"])] = _normalize_job_status(entry.get("status"))
            with self._lock:
                for jid in batch:
                    st = returned_map.get(jid, "unknown")
                    results[jid] = st
                    self._status_cache[jid] = (now + STATUS_CACHE_TTL_SECONDS, st)

        return results


_jobicy_singleton: JobicyProvider | None = None
_jobicy_lock = threading.Lock()


def get_jobicy_provider() -> JobicyProvider:
    global _jobicy_singleton
    with _jobicy_lock:
        if _jobicy_singleton is None:
            _jobicy_singleton = JobicyProvider()
        return _jobicy_singleton
