# CareerPilot AI — Groq LLM Integration & Migration Guide

This document describes the Step 16 migration of all CareerPilot AI **LLM generation and tool-calling** workloads from Google Gemini to **Groq** via the official `groq` Python SDK (`>=0.30.0,<2.0.0`, tested with `1.7.0`).

> **Important architectural boundary:** Semantic search and RAG **embeddings** continue to use Google Gemini (`gemini-embedding-001`, 768 dimensions) so existing `pgvector` indexes and stored vectors remain intact and compatible. **Do not claim all Gemini dependencies have been removed.**

---

## 1. Setup & API Key Configuration

1. Create or copy `backend/.env` from `backend/.env.example` (never commit `.env` or overwrite an existing `.env`).
2. Obtain a Groq API key from the Groq Console: `https://console.groq.com/keys`.
3. Configure these variables in `backend/.env`:

```env
LLM_PROVIDER=groq
GROQ_API_KEY=gsk_your_real_key_here
GROQ_MODEL=openai/gpt-oss-120b
GROQ_TEMPERATURE=0.2
GROQ_MAX_TOKENS=4096
GROQ_TIMEOUT=60
GROQ_MAX_RETRIES=3
RUN_LIVE_GROQ_TESTS=false
```

- Keys are **strictly backend-only**, never logged, never returned by API endpoints, and scrubbed (`groq_api_key` and `gsk_*` patterns) inside `app/core/error_tracking.py`.
- Model IDs are centralized in `app/core/config.py` and `app/ai/providers/provider_factory.py` — never hardcoded across services.

---

## 2. Model Selection

- **Default model:** `openai/gpt-oss-120b` (configurable via `GROQ_MODEL`).
- **Why chosen:** Currently active Groq production model supporting local tool calling (`tools` / `tool_calls`), JSON mode (`response_format={"type": "json_object"}`), and strict JSON schemas. (Note: `llama-3.3-70b-versatile` was deprecated on free/developer tiers in favor of the GPT-OSS series.)
- Any compatible Groq chat model supporting JSON mode and tool calling can be substituted via `GROQ_MODEL` without code changes.

---

## 3. Centralized Provider Architecture

```text
backend/app/ai/providers/
  __init__.py           # Public exports
  base.py               # BaseLLMProvider ABC + normalized DTOs
  exceptions.py         # ProviderConfigurationError, ProviderAuthenticationError,
                        # MalformedStructuredOutputError, RateLimitExceededError, GatewayTimeoutError
  groq_provider.py      # Official Groq SDK wrapper (retries, backoff, schema conversion, tool calling)
  provider_factory.py   # Thread-safe singleton factory get_llm_provider()
  usage_tracker.py      # Thread-safe token, latency, retry, and last-status tracker
```

- Services call `get_llm_provider()` rather than instantiating separate SDK clients per request.
- `GroqProvider` sets `max_retries=0` on the underlying SDK client so CareerPilot AI's retry loop owns exponential backoff, jitter, `Retry-After` honoring, retry counts, and usage metrics.
- Permanent errors (`400`, `401`, `403`, `404`) fail fast with safe messages and **zero** retries.
- Transient errors (`429`, `5xx`, timeouts, connection failures) retry up to `GROQ_MAX_RETRIES`.

---

## 4. Migrated LLM Workloads

All default generation and agent paths now route through `GroqProvider`:

- **Resume extraction & weighted rubric analysis:** `app/ai/services/resume_analyzer.py`, `app/services/resume_analysis_service.py`
- **LangGraph agent & native tool calling (31 allowlisted tools):** `app/ai/agents/nodes.py` (`GroqAgentLLMClient`), `app/ai/agents/career_agent.py`, `app/services/assistant_service.py`, `app/ai/agents/tools/interview_tool.py`, `app/ai/agents/tools/roadmap_tool.py`
- **RAG answer generation & citations:** `app/ai/rag/services/generation_service.py`, `app/ai/rag/rag_pipeline.py`, `app/ai/rag/generation/rag_generator.py`
- **Resume improvement, bullets, summaries, tailoring, cover letters:** `app/ai/improvement/engine.py`, `app/services/resume_improvement_service.py`
- **Mock interviews, adaptive follow-ups, answer/coding review, final reports:** `app/ai/interview/engine.py`, `app/services/interview_service.py`
- **Career roadmaps, progress coaching, project recommendations:** `app/ai/roadmap/engine.py`, `app/services/career_roadmap_service.py`
- **Weekly AI career reviews:** `app/ai/intelligence/engine.py`, `app/services/career_intelligence_service.py`

All deterministic scoring rules, rubric weights, claim checkers, URL validators, static-only coding safety checks, ownership checks, and database schemas remain unchanged.

---

## 5. Structured Output & Tool Calling

- **Structured outputs (`generate_structured`):**
  - Embeds the target Pydantic model's JSON Schema in the system instruction and requests `response_format={"type": "json_object"}`.
  - Strips any `<think>...</think>` reasoning blocks and markdown code fences before calling `parse_and_validate_json()`.
  - If JSON parsing or Pydantic validation fails, performs bounded repair retries (at most 2, capped by `GROQ_MAX_RETRIES`) before raising `MalformedStructuredOutputError`.
  - Never trusts raw LLM output directly.
- **Tool calling (`invoke_with_tools`):**
  - Recursively converts legacy Gemini uppercase schema types (`OBJECT`, `STRING`, `ARRAY`, etc.) to standard lowercase JSON Schema types expected by Groq.
  - Preserves `tool_call_id` round-tripping across `HumanMessage`, `AIMessage`, and `ToolMessage`.
  - Handles single and multiple tool calls returned in a turn; strips `<think>...</think>` tags so internal reasoning is never exposed.
  - Safe argument parsing ensures malformed JSON tool arguments are caught cleanly by Pydantic validation in `tool_node`.

---

## 6. RAG & Embedding Provider Distinction

- **RAG generation:** Uses **Groq** (`get_llm_provider()`) for grounded synthesis with strict citation checks and insufficient-context refusals.
- **Embeddings (Job Matching & RAG Retrieval):** **Still use Google Gemini** (`app/ai/services/embedding_service.py`, `gemini-embedding-001`, `768` dimensions).
- No existing vectors or `pgvector` indexes are deleted or rebuilt.
- **Remaining Gemini dependencies:**
  - `google-genai` package in `backend/requirements.txt` (required by `GeminiEmbeddingService`).
  - `app/ai/services/embedding_service.py` and `app/ai/rag/services/embedding_service.py`.
  - Legacy `app/ai/client.py` (`GeminiClient`) and `GeminiAgentLLMClient` in `app/ai/agents/nodes.py` (retained only for optional backward compatibility; unused by default).
  - `GEMINI_API_KEY` / `GEMINI_EMBEDDING_*` variables in `backend/.env.example`.

### Future Embedding Migration Plan (separate phase)
If removing Gemini entirely later:
1. Choose a compatible embedding provider/model and verify output dimensions.
2. Add a new Alembic migration introducing versioned embedding columns or tables (without dropping existing vectors first).
3. Batch re-embed active jobs, resumes, and RAG chunks in a backfill script with dimension/cosine checks.
4. Cut over semantic retrieval only after offline recall/precision validation meets baseline thresholds.

---

## 7. Token Usage Tracking & Health Checks

- **Usage tracker:** `app/ai/providers/usage_tracker.py` records `provider_name`, `model_name`, `input_tokens`, `output_tokens`, `total_tokens`, `usage_source` (`provider_reported` | `estimated` | `unavailable`), `duration_ms`, `retry_count`, `success`, and `error_type`.
  - Uses actual `response.usage.prompt_tokens` / `completion_tokens` / `total_tokens` whenever Groq returns them.
  - Never invents token counts or hardcodes stale pricing.
  - Never stores prompt text or resume contents.
- **Observability metrics:** `GET /api/v1/metrics` now includes `llm_calls`, `llm_failures`, `llm_failure_rate_percentage`, `llm_input_tokens`, `llm_output_tokens`, and `llm_providers` (plus backward-compatible `gemini_*` counters).
- **Provider health endpoint:** `GET /api/v1/ai/provider-health` returns safe metadata without making an expensive LLM API call:
  - `provider_name`, `configured`, `model_name`, `connection_status` (`not_configured` | `configured_not_checked` | `ok` | `error`), `last_success_at`, `last_request_status`, `usage_summary`, and separate `embedding_provider` status.
- **Readiness probe:** `GET /health/ready` reports `checks.llm_provider`, `checks.groq`, `checks.gemini_embeddings`, and backward-compatible `checks.gemini`.

---

## 8. Testing Instructions

Run all offline tests (no Groq API key required):

```powershell
Set-Location "d:\careerpilot-ai\backend"
.\.venv\Scripts\python.exe -m pytest -v
```

Run Groq-specific offline tests only:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_groq_provider.py -v
```

Run gated live Groq integration tests (consumes minimal API quota; requires valid `GROQ_API_KEY`):

```powershell
$env:RUN_LIVE_GROQ_TESTS = "true"
.\.venv\Scripts\python.exe -m pytest tests/test_groq_provider.py -k live_groq -v
```

---

## 9. Troubleshooting

- **`503 Groq API key is not configured`**: Ensure `GROQ_API_KEY` is set in `backend/.env` and is not a placeholder (`your_groq_api_key`).
- **`502 Groq API authentication failed`**: Verify the key starts with `gsk_` and has not been revoked in the Groq Console.
- **`429 Groq API rate limit exceeded`**: Lower concurrency or switch `GROQ_MODEL` to a higher-quota tier; check `Retry-After` headers.
- **`502 malformed or invalid structured output`**: Inspect server logs for `schema=...` validation counts (prompts are never logged). Consider testing a stronger model via `GROQ_MODEL`.
- **Semantic search / RAG upload embeddings failing**: Remember embeddings still require `GEMINI_API_KEY` and `pgvector`; check `GET /api/v1/ai/provider-health`.
