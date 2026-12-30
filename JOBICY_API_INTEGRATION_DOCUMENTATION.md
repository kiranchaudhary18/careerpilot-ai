# Jobicy Public API & Multi-Provider Integration Documentation

## Overview

CareerPilot AI integrates two official free public job APIs — **Youth4work** (India-focused) and **Jobicy** (remote & global) — through one unified normalization, deduplication, status verification, and deterministic resume-matching engine. Neither provider requires an API key, registration, or paid subscription.

## Official Jobicy Endpoints Used (API v2.4.1)

Base documentation: https://jobicy.com/api

| Purpose | Method | Endpoint | Key Parameters |
| --- | --- | --- | --- |
| Fetch live jobs | `GET` | `https://jobicy.com/api/jobs` | `count` (1–100), `geo`, `industry`, `tag` |
| Single job details | `GET` | `https://jobicy.com/api/jobs?jobId=<id>` | `jobId` (numeric Jobicy ID) |
| Batch job status | `GET` | `https://jobicy.com/api/jobs/status` | `ids` (comma-separated, up to 100 IDs/request) |

## Jobicy Response Structure (Verified Live)

`GET /api/jobs` returns:
- `apiVersion`, `jobCount`, `lastUpdate`, `nextCursor`, `hasMore`, `appliedFilters`, `jobs[]`, `statusCode`, `success`.
- Each item in `jobs[]` includes: `id`, `url`, `jobSlug`, `jobTitle`, `companyName`, `companyLogo`, `jobIndustry[]`, `jobType[]`, `jobTypeSlugs[]`, `jobLevelSlugs[]`, `jobGeo`, `jobLevel`, `jobExcerpt`, `jobDescription` (HTML), `pubDate`, `expiryDate`, `salaryMin`, `salaryMax`, `salaryCurrency`, `salaryPeriod`.

`GET /api/jobs/status?ids=...` returns:
- `jobs[]` entries of `{ "id": <int>, "status": "active" | "closed" | "unknown" }`.

## Normalization & Provider-Qualified IDs

All listings from both providers normalize into `UnifiedJobRecord` (`backend/app/jobs/schemas.py`):
- Collision-free identifier: `jobicy:<id>` or `youth4work:<id>`.
- HTML entities in titles/excerpts/descriptions are decoded and markup stripped cleanly.
- Technical skills are extracted conservatively only when explicitly present in the returned text.
- Geographic restrictions (`jobGeo`) are preserved accurately:
  - `remote_worldwide` only when `jobGeo` explicitly specifies `anywhere`/`worldwide`/`global`.
  - `remote_regional` otherwise (exact country/region shown in UI).
- Missing salary or optional fields remain `null` — never fabricated.

## Status Handling & Caching Strategy

Implemented in `backend/app/jobs/providers/jobicy_provider.py`:
- **List cache**: 10 minutes TTL (up to 100 entries).
- **Detail cache**: 15 minutes TTL (up to 300 entries).
- **Status cache**: 15 minutes TTL per job ID; batched in chunks of up to 100 IDs.
- Confirmed `closed` listings are excluded from active discovery results and marked inactive if previously cached.
- `unknown` status is surfaced honestly as **Status Unverified** and is never assumed `active`.

## Error Handling & Partial-Failure Resilience

- Configurable HTTP timeout (`15s`) with 1 bounded retry for transient network/5xx errors.
- Honors HTTP `429` and `Retry-After`.
- If Youth4work fails while Jobicy succeeds (or vice versa), the unified discovery service returns live results from the available provider with a `partial_failure: true` notice.
- If both fail, returns `HTTP 503` — never fabricates dummy jobs.

## Unified CareerPilot AI Endpoints

- `GET /api/v1/jobs/discover` — combined, deduplicated, ranked jobs (`scope=all|india|remote`, filters: `provider`, `query`, `location`, `type`, `remote_only`, `skills`, `min_match_score`, `use_resume_queries`, `page`, `page_size`).
- `GET /api/v1/jobs/discover/{qualified_id}` — full live details for `jobicy:<id>` or `youth4work:<id>`.
- `POST /api/v1/jobs/discover/{qualified_id}/save` — idempotently saves into existing `jobs` (`source`, `job_url`) and `saved_jobs`.
- `GET /api/v1/jobs/{job_id}/match-details` — deterministic 45/20/15/5/15 match breakdown for provider-qualified or stored UUID jobs.
- `GET /api/v1/jobs/providers/status` — operational status for Youth4work and Jobicy.
- `GET /api/v1/jobs/saved` — user's bookmarked jobs across all providers.

Existing `/api/v1/jobs/live/*` routes remain intact for backward compatibility.

## Attribution & Privacy

- Clicking **Apply** opens the original provider posting (`job_url` / `application_url`) in a new tab with explicit provider attribution. CareerPilot AI never submits applications automatically.
- Only concise, PII-free skill keywords/role queries are sent to external APIs — never full resume text, names, emails, or phone numbers.

## Limitations

- Jobicy listings follow Jobicy's publication delay and available listing window.
- In-memory TTL caches are process-local; multi-worker deployments should back caches with Redis if shared state is required.
- Jobicy provides remote listings with region restrictions; always confirm eligibility on the original posting.

## Testing Instructions

- Offline mocked suite: `backend\.venv\Scripts\python.exe -m pytest backend\tests\test_jobicy_discovery.py backend\tests\test_youth4work.py -v`
- No live API key variables are required in `.env` for Jobicy or Youth4work.
