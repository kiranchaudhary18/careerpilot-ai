# CareerPilot AI — AI Resume Intelligence Engine (Step 4)

This document describes the Gemini LLM integration, resume extraction pipeline, prompt engineering strategy, scoring rubric, token tracking, and evaluation framework implemented inside `backend/`.

## 1. Obtaining & Configuring a Gemini API Key

1. Sign in to Google AI Studio: https://aistudio.google.com/apikey
2. Create an API key (keep it strictly on the backend — **never** expose it to Next.js or commit `.env`).
3. Copy `backend/.env.example` to `backend/.env` and configure:

```env
GEMINI_API_KEY=your_real_key_here
GEMINI_MODEL=gemini-2.5-flash
GEMINI_TEMPERATURE=0.2
GEMINI_MAX_OUTPUT_TOKENS=4096
AI_REQUEST_TIMEOUT=60
MAX_RESUME_TEXT_CHARS=50000
MAX_RESUME_PDF_PAGES=20
```

When `GEMINI_API_KEY` is missing or left at its placeholder value, AI endpoints fail gracefully with `503 Service Unavailable`.

## 2. Architecture (`backend/app/ai/`)

```text
app/ai/
  client.py                    # Official google-genai SDK wrapper, retries, timeouts
  config.py                    # AIConfig & weighted rubric constants
  prompts/
    resume_extraction.py       # Versioned extraction prompt + injection boundaries
    resume_analysis.py         # Versioned analysis, improvement & ATS keyword prompts
  schemas/
    extracted_resume.py        # Strict Pydantic v2 schema (null for missing fields)
    resume_analysis.py         # Strict analysis schema enforcing sum(category_scores)
  services/
    resume_parser.py           # PyMuPDF (PDF) & python-docx (DOCX) extraction
    resume_analyzer.py         # Orchestrates extraction -> analysis + token tracking
  utils/
    token_counter.py           # Extracts real usage_metadata counts + pre-flight estimator
    response_validator.py      # Safe JSON fence stripping + Pydantic validation
  evaluations/
    evaluation_dataset.json    # 5 synthetic test resumes (no real PII)
    evaluation_runner.py       # Offline (free) and live Gemini evaluation runner
```

## 3. Resume Extraction Workflow

- **PDF**: `PyMuPDF` (`fitz`) extracts text page-by-page with section boundary markers (`--- Page N ---`). Corrupted PDFs, password-protected PDFs, empty PDFs, and scanned/image-only PDFs return `422 Unprocessable Content` with a clear message (OCR is not implemented in this phase).
- **DOCX**: `python-docx` extracts paragraphs and table rows in document body order.
- **Safety limits**: Enforces `MAX_RESUME_PDF_PAGES` and `MAX_RESUME_TEXT_CHARS`. Documents exceeding limits fail cleanly with `413` rather than silently truncating content.
- **Privacy**: Extracted resume text is **never logged** and never returned to unauthorized users.

## 4. Prompt Engineering & Security Strategy

- Prompts are **version-controlled** (`resume-extraction-v1.0`, `resume-analysis-v1.0`, `resume-improvement-v1.0`, `resume-ats-keywords-v1.0`) and stored in `resume_analyses.prompt_version`.
- **Grounding**: Explicit instructions forbid inventing missing details or assuming skills from job titles; missing fields must be `null`.
- **Prompt injection defense**: Untrusted resume text is wrapped inside `<untrusted_resume_data>...</untrusted_resume_data>` XML delimiters with explicit instructions never to follow commands embedded inside resumes or disclose system prompts/secrets.
- **Structured output**: Uses `google-genai` `response_mime_type="application/json"` + `response_schema=<PydanticModel>` and re-validates every response through Pydantic v2 before database storage.

## 5. Scoring Rubric (Application-Defined)

Total score: **0–100** (guaranteed equal to the sum of the 6 category scores via Pydantic validator):

| Category | Max Points |
| --- | --- |
| Skills relevance | 25 |
| Experience quality | 20 |
| Projects quality | 20 |
| Education & certifications | 10 |
| Achievements & measurable impact | 15 |
| Clarity & completeness | 10 |

> These weights are CareerPilot AI's transparent internal evaluation rubric — **not** an official ATS standard or guarantee of interview/job selection.

## 6. Token Tracking & Reliability

- Actual `prompt_token_count` and `candidates_token_count` are extracted from `response.usage_metadata` and persisted on `resume_analyses` (`input_token_count`, `output_token_count`). If a provider response omits usage metadata, `None` is stored — counts are never fabricated.
- `estimate_token_count()` (~4 chars/token) exists solely as a conservative heuristic helper.
- Controlled exponential backoff retries transient errors (`429`, `5xx`, timeouts) up to 3 attempts; permanent errors (`400`, `401`, `403`, `404`) fail immediately without retrying.
- Active `processing` checks prevent simultaneous duplicate runs for the same resume.

## 7. API Endpoints

- `POST /api/v1/resumes/{resume_id}/analyze` — Extract, analyze via Gemini, store report (`409` if already analyzed or currently processing).
- `GET /api/v1/resumes/{resume_id}/analysis` — Fetch latest completed analysis report.
- `POST /api/v1/resumes/{resume_id}/re-analyze` — Run a fresh analysis while **preserving all historical reports**.
- `GET /api/v1/resumes/{resume_id}/extracted-data` — Return structured extracted resume data.

## 8. Running Tests & Evaluations

```powershell
cd d:\careerpilot-ai\backend
.\.venv\Scripts\Activate.ps1

# Automated tests (mocked Gemini, zero API credits)
pytest -v

# Offline LLM evaluation (validates dataset schema, accuracy, hallucination checks, injection guards)
python -m app.ai.evaluations.evaluation_runner --mode offline

# Live LLM evaluation (requires valid GEMINI_API_KEY in backend/.env; consumes API credits)
python -m app.ai.evaluations.evaluation_runner --mode live
```
