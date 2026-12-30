# CareerPilot AI — Performance Optimization Report (Step 18.4)

## Summary

Targeted backend and frontend optimizations were implemented after profiling the real hot paths across resume extraction, Groq LLM analysis, multi-provider job discovery (Youth4work + Jobicy), deterministic matching, and Next.js dashboard/jobs rendering.

## Actual Bottlenecks Discovered

1. **Repeated PDF/DOCX parsing (`backend/app/ai/services/resume_parser.py`)**: Every call to `extract_resume_text()` re-opened and re-parsed the file on disk (also used deprecated `import fitz`).
2. **Duplicate LLM analysis on identical resume content (`backend/app/services/resume_analysis_service.py`)**: Uploading identical resume bytes for the same user triggered a redundant Groq API call (~3,022 tokens, ~1.9s). No background task endpoint existed for non-blocking analysis.
3. **Oversized discovery list payloads & sequential Youth4work queries (`backend/app/jobs/discovery.py`)**: List responses included full HTML-stripped `job_description` text for every job (`100.1 KB` for 20 jobs), and multiple Youth4work role queries executed sequentially.
4. **No Stale-While-Revalidate (SWR) or shared HTTP connection pooling (`jobicy_provider.py`, `youth4work_provider.py`)**: Expired TTL entries blocked callers on full outbound HTTPS requests, and a new `httpx.AsyncClient` was created per request.
5. **Repeated regex/set construction in matching loop (`backend/app/jobs/matching.py`)**: `compute_unified_job_match()` rebuilt canonical skill sets and role tokens on every single job in a batch.
6. **Frontend waterfall/blocking & missing cancellation (`api-client.ts`, `dashboard/page.tsx`, `JobsDirectoryClient.tsx`)**: No per-token GET in-flight deduplication or short TTL cache, dashboard blocked behind a single `Promise.all`, and rapid job searches lacked `AbortController`.

## Optimizations Implemented

- **Resume parser (`resume_parser.py`)**: Switched to `import pymupdf` and added a bounded LRU extracted-text cache (128 entries) keyed by `(resolved_path, file_size, mtime_ns)`.
- **Resume analysis service & routes (`resume_analysis_service.py`, `resume_analysis.py`)**:
  - Added user-scoped content-hash cache (128 entries) keyed by `(user_id, sha256(resume_text), model_name, prompt_version)` — zero cross-user leakage.
  - Added `POST /api/v1/resumes/{resume_id}/analyze-async` (`202 Accepted` with real DB `processing` row + FastAPI `BackgroundTasks`) and `GET /api/v1/resumes/{resume_id}/analysis-status/{analysis_id}` (owner-verified).
  - `/re-analyze` (`force_new=True`) continues to bypass the content-hash cache and preserve history.
- **Job providers (`jobicy_provider.py`, `youth4work_provider.py`)**:
  - Reused persistent shared `httpx.AsyncClient` connection pools (`max_connections=20`, `max_keepalive_connections=10`).
  - Added Stale-While-Revalidate (SWR): Youth4work (`5m` fresh / `30m` stale) and Jobicy (`10m` fresh / `30m` stale) serve cached results immediately with single deduplicated background refresh and honest `is_stale` / `stale_providers` flags.
- **Unified discovery (`discovery.py`, `schemas.py`)**:
  - Parallelized multiple Youth4work role queries via `asyncio.gather(..., return_exceptions=True)`.
  - Trimmed full `job_description` from list responses (`summary` excerpt remains on `/discover`; full description stays on `/discover/{qualified_id}`).
- **Matching engine (`matching.py`)**:
  - Added `PreparedCandidateProfile` + `prepare_candidate_profile()` precomputing canonical skill sets, role tokens, and education text once per request while preserving exact `45 / 20 / 15 / 5 / 15` weights.
- **Frontend (`api-client.ts`, `dashboard/page.tsx`, `JobsDirectoryClient.tsx`, `types/api.ts`)**:
  - Added per-token GET in-flight deduplication, opt-in short TTL cache (`cacheTtlMs`), automatic cache invalidation on mutations/logout/`401`, and proper `AbortError` handling.
  - Converted dashboard loading to independent progressive requests (`cacheTtlMs: 20s–30s`) with `AbortController` cleanup.
  - Added `AbortController` cancellation for overlapping job discovery requests and honest stale-cache notice banner.

## Measured Before / After Benchmarks

Isolated benchmark harness (`perf_benchmark.py`, SQLite + deterministic 20ms mocked provider latency, 0 live quota consumed):

| Benchmark | Baseline Avg | Optimized Avg | Baseline P50 | Optimized P50 | Baseline P95 | Optimized P95 | Delta |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `resume_pdf_extraction` (20 runs) | 2.610 ms | 1.464 ms | 2.359 ms | 0.987 ms | 3.044 ms | 1.565 ms | **-43.9% avg / -58.2% p50** |
| `match_80_jobs` (15 runs) | 3.630 ms | 1.669 ms | 3.401 ms | 1.589 ms | 4.310 ms | 1.876 ms | **-54.0% avg / -56.5% p95** |
| `discovery_cold` payload (20 jobs) | 100.1 KB | 29.1 KB | — | — | — | — | **-70.9% payload size** |
| `discovery_cold` latency | 237.346 ms | 253.762 ms | — | — | — | — | Network-bound (3 mock calls) |
| `discovery_warm_cache` (10 runs) | 4.889 ms | 5.421 ms | 4.769 ms | 4.794 ms | 5.268 ms | 9.250 ms | **0 external calls across 10 runs** |

- **LLM request reduction on duplicate resume content (same user, model & prompt version)**: `1 → 0` calls (`1,500` input / `700` output tokens saved in mocked test; ~3,022 tokens saved per real Groq hit). Cross-user requests ALWAYS miss another user's cache.
- **External API calls on warm discovery cache**: `3 → 0` requests per search across 10 repeated queries.

## Cache Strategy & TTL

| Cache Layer | Scope | Fresh TTL | Stale TTL (SWR) | Max Size |
| --- | --- | --- | --- | --- |
| Extracted resume text | `(path, size, mtime_ns)` | Until file changes | — | 128 entries |
| Resume AI analysis | `(user_id, sha256, model, prompt_ver)` | Until content/model/prompt changes | — | 128 entries |
| Youth4work search | `(query, city, type, page)` | 5 min | 30 min | 200 entries |
| Youth4work detail | `job_id` | 10 min | — | 300 entries |
| Jobicy list | `(count, geo, industry, tag)` | 10 min | 30 min | 100 entries |
| Jobicy detail | `job_id` | 15 min | — | 300 entries |
| Jobicy status | `job_id` (batched ≤100) | 15 min | — | Unbounded map |
| Frontend GET cache | `(token_suffix, url)` | Opt-in 20–30s | — | Cleared on mutation/logout/`401` |

## Remaining Limitations

- All backend caches and FastAPI `BackgroundTasks` are process-local. Multi-worker production deployments should back caches with Redis and move async tasks to a durable worker queue (e.g., Celery/ARQ/Redis).
- Live Groq analysis latency and live Neon PostgreSQL round-trip times were not re-benchmarked in this run to avoid consuming Groq daily/TPM quota; existing Step 16.2 live measurements remain the reference (~1.9s, ~3,022 tokens per resume).
- Existing database indexes from migration `0011_perf_indexes` remain unchanged; no destructive or unnecessary migrations were added.
