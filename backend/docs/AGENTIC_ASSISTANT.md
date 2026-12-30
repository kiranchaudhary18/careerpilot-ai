# CareerPilot AI — Agentic AI Career Assistant (Step 6)

## 1. Agentic AI vs. Plain LLM

- **Plain LLM**: Single-pass prompt → text completion. Cannot verify stored resume data, search database jobs, or enforce deterministic scoring.
- **Agentic AI (`LangGraph StateGraph`)**: Stateful workflow that inspects user intent, selects validated tools, executes real backend services, feeds tool outputs back into the model, iterates safely within a strict step cap, and persists memory across turns.

## 2. LangGraph StateGraph Workflow

```mermaid
flowchart TD
    A["START"] --> B["agent_node (Gemini Function Calling)"]
    B -->|"tool_calls & iteration < max_iterations"| C["tool_node (Validate Args, Timeout, Dedup, Execute)"]
    C --> B
    B -->|"no tool_calls OR max_iterations OR error"| D["response_node (User-safe final text)"]
    D --> E["END"]
```

## 3. Registered Tools (`backend/app/ai/agents/tools/`)

| Tool Name | Reused Service | Purpose |
| --- | --- | --- |
| `get_career_profile` | DB + `CareerContext` + `resume_service` | Read-only user profile, explicit preferences, and owned resume IDs |
| `analyze_resume` | Step 4 `resume_analysis_service` | Retrieve or run resume analysis (ownership enforced) |
| `search_matching_jobs` | Step 5 `matching_service` | Rank actual stored job listings with hybrid scores |
| `analyze_skill_gaps` | Step 5 `matching_service` | Compare candidate resume against a stored job's required/preferred skills |
| `generate_career_roadmap` | Step 4 `GeminiClient` | Structured phased roadmap distinguishing existing vs. target skills |
| `generate_interview_questions` | Step 4 `GeminiClient` | Practice questions (technical/conceptual/coding/scenario) + evaluation criteria |

All tools validate inputs via strict Pydantic v2 schemas (`extra="forbid"`), enforce per-tool timeouts (`AGENT_TOOL_TIMEOUT_SECONDS`), deduplicate identical calls within a turn, and forbid arbitrary code/SQL/shell execution or destructive actions.

## 4. Conversation Memory & Context Engineering

- **`conversations` & `conversation_messages`** tables store persistent user, assistant, and tool-summary records in PostgreSQL (JSONB metadata, strict owner isolation, pagination).
- **Context-window management**: `load_recent_messages()` bounds history to `AGENT_MAX_HISTORY_MESSAGES` (default `20`) to control token growth.
- **`career_contexts`**: Stores explicit user-provided preferences (target role, interests, location, employment type, learning goals, experience level) — never unconfirmed AI guesses.
- **Security**: Untrusted inputs are separated inside `<user_context_data>` blocks; hidden chain-of-thought and system prompts are never returned or streamed.

## 5. API Endpoints (`/api/v1/assistant`)

- `POST /api/v1/assistant/chat` — Run LangGraph workflow & persist messages
- `POST /api/v1/assistant/chat/stream` — SSE streaming (`status`, `tool`, `delta`, `done`)
- `GET /api/v1/assistant/conversations` — Paginated conversation list
- `GET /api/v1/assistant/conversations/{id}` — Paginated messages (owner only)
- `DELETE /api/v1/assistant/conversations/{id}` — Delete conversation & history
- `POST /api/v1/assistant/conversations/{id}/clear` — Clear messages
- `GET /api/v1/assistant/context` / `PATCH /api/v1/assistant/context` — Read/update explicit career context
- `GET /api/v1/assistant/health` — Readiness metadata without exposing secrets

## 6. Running Tests & Evaluations

```powershell
cd d:\careerpilot-ai\backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
pytest -v
python -m app.ai.evaluations.agent_evaluation_runner --mode offline
```
