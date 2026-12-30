# CareerPilot AI — AI Resume Intelligence, Job Matching & Voice Interview Platform

CareerPilot AI is a full-stack SaaS career platform built with **Next.js 16 (App Router + TypeScript + Tailwind CSS)** and **FastAPI (Python 3.12 + SQLAlchemy 2.0 + Neon PostgreSQL + pgvector)**. It analyzes resumes with **Groq AI**, matches candidates deterministically against real live jobs from **Youth4work** and **Jobicy**, provides a grounded **RAG Knowledge Base** and **LangGraph AI Career Assistant**, and includes a real-time **AI Voice Interviewer** with camera preview, optional screen sharing, adaptive follow-up questions, and 10-second silence handling.

---

## Key Features

- **Authentication & User Profiles**: JWT authentication, Argon2 password hashing, token revocation table, strict per-user ownership isolation across all resources.
- **Resume Analysis & Optimization**: Secure PDF/DOCX upload (magic-byte + archive checks), cached PyMuPDF/python-docx extraction, single-call Groq structured intelligence (`openai/gpt-oss-120b`), deterministic weighted scoring, user-scoped content-hash caching, async background analysis (`POST /analyze-async`), resume versioning, cover letter generation, and report export.
- **Multi-Provider Live Job Discovery (No API Keys Required)**:
  - **Youth4work** (`POST /search_jobs`, `POST /get_job`) — India-focused listings.
  - **Jobicy** (`GET /api/jobs`, `GET /api/jobs?jobId=...`, `GET /api/jobs/status`) — remote/global listings with batch active/closed/unknown status checking.
  - Combined parallel fetching, stale-while-revalidate (SWR) caching, partial-failure resilience, cross-provider deduplication (`youth4work:<id>`, `jobicy:<id>`), and direct external Apply links with provider attribution.
  - Deterministic resume-to-job matching (**45%** skills, **20%** role relevance, **15%** experience, **5%** education, **15%** location/preferences) using PII-free role/skill queries.
- **Real-Time AI Voice Interviewer**:
  - Setup flow (interview type, experience level, 10/20/30 min duration, female **Aisha Mehta** / male **Arjun Verma** interviewers, optional screen sharing for technical roles).
  - Mandatory camera & microphone permission gate (strictly local browser preview — zero secret recording or upload).
  - Articulated 16:9 studio interviewer with blinking, eyebrow expressions, word-boundary lip sync, hand gestures, plus steady Portrait mode toggle.
  - Browser `SpeechSynthesis` TTS and Web Speech API STT abstractions, 10-second silence countdown with auto-skip (`/sessions/{id}/skip`), adaptive follow-up questions powered by the Step 9 interview engine, fullscreen focus lock, and tab-switch detection.
- **AI Career Assistant (LangGraph)**: Multi-tool agent with allowlisted career tools, conversation memory, and Server-Sent Events (SSE) streaming.
- **RAG Knowledge Base**: Upload PDF/DOCX/TXT study documents, chunking, keyword/hybrid/semantic retrieval, and grounded Q&A with source citations *(vector embeddings require `GEMINI_API_KEY`)*.
- **Design System**: Editorial light-mode palette built strictly with **Sage Green (`#A3B18A`)**, **Deep Olive (`#3D4A32`)**, and **Soft Cream (`#F6F1E7`)**.

---

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | Next.js 16 (App Router, Turbopack), React 19, TypeScript, Tailwind CSS v4, Lucide Icons, Recharts |
| **Backend** | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, Uvicorn, HTTPX, Argon2, PyJWT |
| **Database** | PostgreSQL (Neon serverless pooler) + `pgvector` (HNSW vector indexes) |
| **AI & Agents** | Groq SDK (`openai/gpt-oss-120b`), LangGraph, LangChain Core, PyMuPDF, python-docx, Google GenAI embeddings (`gemini-embedding-001`, optional) |
| **Job Providers** | Youth4work Public REST API, Jobicy Public REST API v2.4.1 |
| **Testing & CI** | Pytest (118 passed, 1 skipped), offline AI evaluation suite (13/13 modules), ESLint, TypeScript `tsc --noEmit`, GitHub Actions |

---

## Project Structure

```text
careerpilot-ai/
├── backend/
│   ├── app/
│   │   ├── ai/                 # Groq provider, resume intelligence, LangGraph agent, RAG, interviews, evals
│   │   ├── api/
│   │   │   ├── dependencies/   # JWT & optional auth guards
│   │   │   └── routes/         # Auth, resumes, live jobs, discovery, assistant, knowledge, interviews
│   │   ├── core/               # Settings, security, middleware, rate limiting, observability
│   │   ├── db/                 # SQLAlchemy engine & Neon pooler session config
│   │   ├── jobs/               # Youth4work & Jobicy providers, unified discovery, matching
│   │   ├── models/             # ORM models (users, resumes, jobs, interviews, RAG, roadmaps)
│   │   ├── schemas/            # Pydantic request/response contracts
│   │   └── services/           # Business logic & caching orchestration
│   ├── migrations/             # Alembic migrations (0001 -> 0011)
│   ├── tests/                  # Unit, integration, security, and performance tests
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── public/avatars/         # Studio interviewer portraits
│   └── src/
│       ├── app/                # App Router pages (landing, login, register, dashboard/*)
│       ├── components/         # UI primitives, layout shell, jobs, interview, voice avatar
│       ├── lib/                # API client (dedup/TTL cache), auth context, voice services
│       └── types/              # Shared TypeScript API interfaces
├── .github/workflows/          # Backend CI pipeline
├── JOBICY_API_INTEGRATION_DOCUMENTATION.md
├── PERFORMANCE_OPTIMIZATION_REPORT.md
└── README.md
```

---

## Local Setup

### Prerequisites
- **Node.js 20+** and `npm`
- **Python 3.12+**
- **PostgreSQL** database with `pgvector` extension (e.g., Neon)
- **Groq API Key** (required for AI analysis, assistant, and interviews)
- **Gemini API Key** *(optional — only needed for RAG/job vector embeddings)*

### 1. Backend Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `backend/.env` and set your own values (never commit `.env`):

```env
APP_NAME=CareerPilot AI
APP_ENV=development
SECRET_KEY=<generate-a-strong-32+-char-random-secret>
FRONTEND_URL=http://localhost:3000
DATABASE_URL=postgresql://<user>:<password>@<host>/<db>?sslmode=require
GROQ_API_KEY=<your-groq-api-key>
GROQ_MODEL=openai/gpt-oss-120b
# Optional (for vector embeddings only):
GEMINI_API_KEY=
```

Apply database migrations and start the API server:

```powershell
alembic upgrade head
uvicorn app.main:app --reload
```

Backend runs at `http://localhost:8000` (OpenAPI docs at `http://localhost:8000/docs` in development).

### 2. Frontend Setup

```powershell
cd frontend
npm install
copy .env.local.example .env.local
```

Ensure `frontend/.env.local` contains:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Start the dev server:

```powershell
npm run dev
```

Frontend runs at `http://localhost:3000`.

---

## Verification & Testing

```powershell
# Backend tests (isolated SQLite + mocked external APIs)
cd backend
.\.venv\Scripts\python.exe -m pytest tests -q

# Offline AI evaluation suite (13 modules)
.\.venv\Scripts\python.exe -m app.ai.evaluation.run_all

# Frontend checks & production build
cd ..\frontend
npm run lint
npx tsc --noEmit
npm run build
```

---

## Documentation

- [Jobicy & Multi-Provider API Integration](JOBICY_API_INTEGRATION_DOCUMENTATION.md)
- [Performance Optimization Report](PERFORMANCE_OPTIMIZATION_REPORT.md)
- [Groq LLM Migration Notes](backend/GROQ_INTEGRATION_DOCUMENTATION.md)

---

## Security & Privacy Notes

- Never commit `.env`, `.env.local`, API keys, database credentials, or uploaded user resumes.
- External job APIs receive only concise, PII-free role/skill search queries — never full resume text, names, emails, or phone numbers.
- Voice interview camera, microphone preview, and optional screen share remain local inside the browser and are not recorded or uploaded.
- Live speech recognition (`SpeechRecognition`) works best in Chromium-based browsers; manual typing fallback is always available.

## License

Built as a portfolio SaaS project — CareerPilot AI.
