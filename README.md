# CareerPilot AI – AI Resume & Job Matching Agent

CareerPilot AI is a production-oriented SaaS platform designed for AI-powered Resume Intelligence and Job Matching.

This repository contains the initial full-stack project foundation with independently runnable **Next.js** frontend and **FastAPI** backend applications.

## Technology Stack

### Frontend
- **Next.js** (App Router)
- **React** & **TypeScript** (strict mode)
- **Tailwind CSS**
- **ESLint**
- **npm**

### Backend
- **Python 3.12+**
- **FastAPI**
- **Uvicorn**
- **Pydantic Settings**
- **python-dotenv**

## Project Structure

```text
careerpilot-ai/
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── app/
│   │   │   ├── layout.tsx
│   │   │   ├── page.tsx
│   │   │   ├── globals.css
│   │   │   └── favicon.ico
│   │   ├── components/
│   │   │   ├── ui/
│   │   │   ├── layout/
│   │   │   └── shared/
│   │   ├── hooks/
│   │   ├── lib/
│   │   └── types/
│   ├── .env.local.example
│   ├── next.config.ts
│   ├── package.json
│   └── tsconfig.json
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── routes/
│   │   │       ├── __init__.py
│   │   │       └── health.py
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   └── config.py
│   │   ├── models/
│   │   │   └── __init__.py
│   │   ├── schemas/
│   │   │   └── __init__.py
│   │   ├── services/
│   │   │   └── __init__.py
│   │   └── ai/
│   │       └── __init__.py
│   ├── tests/
│   │   └── __init__.py
│   ├── .env.example
│   ├── .gitignore
│   └── requirements.txt
├── .gitignore
└── README.md
```

## Design System

| Token | Name | Hex |
| --- | --- | --- |
| `--color-lime-spark` | Lime Spark | `#B6FF2E` |
| `--color-graphite` | Graphite | `#23262F` |
| `--color-soft-canvas` | Soft Canvas | `#F5F6F2` |
| `--color-pure-white` | Pure White | `#FFFFFF` |
| `--color-muted-grey` | Muted Grey | `#858B98` |

## Environment Setup

### Frontend
Copy the example environment file and adjust values as needed:

```powershell
cd frontend
Copy-Item .env.local.example .env.local
```

### Backend
Copy the example environment file and replace placeholder values (never commit real secrets):

```powershell
cd backend
Copy-Item .env.example .env
```

Available backend environment variables:
- `APP_NAME` — Application display name (default: `CareerPilot AI`)
- `APP_ENV` — Runtime environment (e.g. `development`, `production`)
- `SECRET_KEY` — Application secret key placeholder (set a strong random value in production)
- `FRONTEND_URL` — Allowed CORS origin for the frontend (default: `http://localhost:3000`; comma-separated for multiple origins)

## Installation

### Frontend

```powershell
cd frontend
npm install
```

### Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Running Both Servers

Open two separate PowerShell terminals from the project root (`careerpilot-ai/`):

**Terminal 1 — Backend (http://localhost:8000)**
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Health check:
- `GET http://localhost:8000/api/v1/health`
- Interactive API docs: `http://localhost:8000/docs`

**Terminal 2 — Frontend (http://localhost:3000)**
```powershell
cd frontend
npm run dev
```

Open `http://localhost:3000` in your browser.

## Production Build Verification (Frontend)

```powershell
cd frontend
npm run build
```

## AI Resume Intelligence Engine (Backend — Step 4)

The backend integrates Google's official `google-genai` SDK alongside `PyMuPDF` and `python-docx` for resume text extraction, structured data extraction, weighted rubric scoring, token usage tracking, and an offline/live LLM evaluation framework.

See [backend/docs/AI_ENGINE.md](backend/docs/AI_ENGINE.md) for Gemini API setup, scoring rubric weights, prompt-injection defenses, API endpoints, and evaluation instructions.

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
pytest -v
python -m app.ai.evaluations.evaluation_runner --mode offline
```

## Intelligent Job Matching & Semantic Search (Backend — Step 5)

Step 5 adds PostgreSQL `pgvector` vector storage, configurable Gemini embeddings (`gemini-embedding-001`, 768 dims), semantic search (`GET /api/v1/jobs/semantic-search`), an explainable deterministic hybrid matching engine (`40%` semantic + `30%` skills + `15%` experience + `5%` education + `10%` preferences), prioritized skill gap detection, saved jobs, and matching history.

See [backend/docs/JOB_MATCHING.md](backend/docs/JOB_MATCHING.md) for pgvector setup, keyword vs. semantic vs. hybrid search explanations, formula weights, seeding synthetic jobs, and IR evaluation metrics (`Precision@5`, `Recall@5`, `MRR`, `NDCG@5`).

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
docker compose up -d
alembic upgrade head
python -m scripts.seed_sample_jobs
python -m app.ai.evaluations.matching_evaluation_runner --mode offline
```

## Agentic AI Career Assistant (Backend — Step 6)

Step 6 adds a production-oriented **LangGraph `StateGraph`** Career Assistant powered by Gemini native function calling, reusing Step 4 resume analysis and Step 5 hybrid job matching services. Includes 6 validated tools, PostgreSQL conversation memory with context-window management, explicit long-term `CareerContext`, SSE streaming, security/loop guardrails, and an offline evaluation suite.

```mermaid
flowchart LR
    START((START)) --> AGENT["agent_node (Gemini)"]
    AGENT -->|"tools & < max_iter"| TOOLS["tool_node (6 validated tools)"]
    TOOLS --> AGENT
    AGENT -->|"done / cap / error"| RESPOND["response_node"]
    RESPOND --> END((END))
```

See [backend/docs/AGENTIC_ASSISTANT.md](backend/docs/AGENTIC_ASSISTANT.md) for architecture, tool descriptions, memory design, endpoints, and evaluation commands.

## Advanced RAG System (Backend — Step 7)

Step 7 adds a production-oriented **Retrieval-Augmented Generation (RAG)** pipeline inside `backend/app/ai/rag/` with modular subpackages (`ingestion/`, `processing/`, `embeddings/`, `retrieval/`, `generation/`, `evaluation/`, `schemas/`), PDF/DOCX/TXT ingestion, recursive chunking (`RAG_CHUNK_SIZE=800`, `RAG_CHUNK_OVERLAP=120`, character offsets `start_position`/`end_position`), PostgreSQL `pgvector` HNSW + FTS GIN **hybrid retrieval (Reciprocal Rank Fusion)** with date/status/type filters, `RAG_SIMILARITY_THRESHOLD=0.50`, `RAG_MAX_CONTEXT_CHUNKS=8`, strict citation validation, prompt-injection defense, paginated chunks & search history endpoints, and two LangGraph tools (`query_user_knowledge` and `search_knowledge_base`).

```mermaid
flowchart LR
    DOCS["PDF / DOCX / TXT"] --> CHUNK["Recursive Chunking<br/>(800 / 120 + offsets)"] --> PG["pgvector HNSW + FTS GIN"]
    Q["Question"] --> HYB["Hybrid RRF Retrieval + Rerank"] --> CTX["Bounded Evidence Context"] --> GEM["Gemini"] --> CITE["Citation Validator"]
    PG --> HYB
```

See [backend/RAG_DOCUMENTATION.md](backend/RAG_DOCUMENTATION.md) (and [backend/AGENTIC_RAG.md](backend/AGENTIC_RAG.md)) for full architecture, security rules, endpoints, configuration, evaluation metrics (`Precision@K`, `Recall@K`, `MRR`, `NDCG@K`, `Context Precision`, `Context Recall`, `Faithfulness`, `Citation Accuracy`), and commands:

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.ai.rag.evaluation.evaluation_runner --mode offline --top-k 3
```

## AI Resume Improvement & Generation Engine (Backend — Step 8)

Step 8 adds a grounded, human-approved resume improvement subsystem in `backend/app/ai/improvement/` supporting section improvements, ATS-friendly bullet rewriting, 3 summary variations (`concise`, `technical`, `job_specific`), job-specific tailoring (reusing Step 5 matching & 4-bucket skill classification), tone-controlled cover letters, before/after comparison with unsupported-claim detection, immutable `resume_versions` with explicit approve/reject workflow, ATS-friendly DOCX/PDF export of approved versions, 5 safe LangGraph tools (13 total, no auto-approve), and a 10-case offline evaluation suite.

See [backend/RESUME_IMPROVEMENT_DOCUMENTATION.md](backend/RESUME_IMPROVEMENT_DOCUMENTATION.md) for architecture, endpoints, approval guardrails, evaluation commands, and examples.

## AI Interview Preparation & Mock Interview Agent (Backend — Step 9)

Step 9 adds personalized interview question generation (8 categories, 3 levels), stateful adaptive mock interviews (`interview_sessions`, `interview_questions`, `interview_answers`), answer evaluation with verified Step 7 RAG citations, safe static coding review (never executes user code), transparent weighted final reports, 5 new LangGraph tools (**18 total**), and a 15-case offline evaluation suite.

See [backend/INTERVIEW_AGENT_DOCUMENTATION.md](backend/INTERVIEW_AGENT_DOCUMENTATION.md) for architecture, endpoints, coding safety limitations, and commands.

## Career Roadmap, Learning Planner & Progress Engine (Backend — Step 10)

Step 10 adds career goal management, Gemini 5-phase roadmaps sized against realistic weekly study budgets, a weekly-cap daily study planner with rest days and rescheduling, verified official-documentation resources (zero fake links), deterministic progress tracking, evidence-separated skill mastery, portfolio project recommendations, 6 new LangGraph tools (**24 total**), and a 15-case offline evaluation suite.

See [backend/CAREER_ROADMAP_DOCUMENTATION.md](backend/CAREER_ROADMAP_DOCUMENTATION.md) for architecture, models, endpoints, and evaluation commands.

## Career Mentor & Growth Intelligence (Backend — Step 11)

Step 11 adds a unified live-aggregated career profile (verified vs. user-reported data), deterministic readiness assessment (35/20/15/15/10/5 weights), DB-grounded career path comparisons, 6 deduplicated proactive recommendation rules, duplicate-safe weekly career reviews, milestone tracking, 7 new LangGraph tools (**31 total**), and a 15-case offline evaluation suite.

See [backend/CAREER_INTELLIGENCE_DOCUMENTATION.md](backend/CAREER_INTELLIGENCE_DOCUMENTATION.md) for architecture, scoring methodology, endpoints, and commands.

## Production Readiness & Security Hardening (Backend — Step 12)

Step 12 hardens the backend for production with fail-fast production config validation, explicit CORS allowlists, security headers, HS-allowlisted JWT validation, configurable Redis/single-process rate limiting (`429` + `Retry-After`), DOCX zip-bomb guards, correlation IDs & structured JSON logging, `/health/live` & `/health/ready` probes, PostgreSQL pooling + composite index migration `0011_perf_indexes`, Gemini retry jitter, and production `Dockerfile` / `docker-compose.prod.yml`.

See [backend/SECURITY_AUDIT_REPORT.md](backend/SECURITY_AUDIT_REPORT.md) and [backend/PRODUCTION_READINESS_DOCUMENTATION.md](backend/PRODUCTION_READINESS_DOCUMENTATION.md) for findings, benchmarks, deployment checklist, and limitations.

## Advanced LLM Evaluation & Optimization (Backend — Step 13)

Step 13 adds the centralized `backend/app/ai/evaluation/` package unifying all Step 4–11 evaluators with 5 new synthetic datasets (**80 cases**: 20 general LLM, 15 RAG, 15 agent tool selection, 15 hallucination detection, 15 reliability safeguards), prompt versioning & A/B testing, versioned token/cost tracking, baseline regression gates, and CLI runners (`run_all`, `compare_baseline`, `generate_report`).

See [backend/ADVANCED_AI_EVALUATION_DOCUMENTATION.md](backend/ADVANCED_AI_EVALUATION_DOCUMENTATION.md) for metrics, formulas, CLI usage, and limitations.

## Production Deployment & CI/CD (Step 14)

Step 14 adds provider-neutral production deployment architecture, GitHub Actions CI ([.github/workflows/backend-ci.yml](.github/workflows/backend-ci.yml)) and safe manual-only CD template ([.github/workflows/deploy.yml](.github/workflows/deploy.yml)), structured JSON logging with error-rate & Gemini-failure-rate metrics, safe Gemini config probing on `/health/ready`, a provider-independent PII-scrubbing error-tracking interface, and offline deployment smoke tests.

See [backend/DEPLOYMENT_GUIDE.md](backend/DEPLOYMENT_GUIDE.md) and [backend/PRODUCTION_OPERATIONS.md](backend/PRODUCTION_OPERATIONS.md) for full architecture, Docker Compose commands, backup/restore, rollback, and operations runbooks.

## Final Capstone & Portfolio Guides (Step 15)

- **Complete Architecture & Status:** [backend/FINAL_PROJECT_DOCUMENTATION.md](backend/FINAL_PROJECT_DOCUMENTATION.md)
- **AI Engineer Portfolio & Interview Guide:** [backend/AI_ENGINEER_PORTFOLIO_GUIDE.md](backend/AI_ENGINEER_PORTFOLIO_GUIDE.md)
- **5–7 Minute Demo Script:** [backend/PROJECT_DEMO_SCRIPT.md](backend/PROJECT_DEMO_SCRIPT.md)
- **Safe Synthetic Demo Data:** `python -m scripts.seed_demo_portfolio` (`--clean` to remove; refuses to run in `APP_ENV=production`)
- **Full Verification:** `pytest -v` (**82 backend tests**) and `python -m app.ai.evaluation.run_all --mode offline` (**13/13 modules**)

```mermaid
flowchart LR
    FE["Next.js 16 (frontend/)"] --> BE["FastAPI (backend/)"]
    BE --> LG["LangGraph (31 tools)"]
    BE --> RAG["Hybrid RAG (pgvector + FTS)"]
    BE --> GEM["Google Gemini API"]
    BE --> PG[("PostgreSQL 16 + pgvector")]
```
#   c a r e e r p i l o t - a i  
 #   c a r e e r p i l o t - a i  
 