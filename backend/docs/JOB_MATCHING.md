# CareerPilot AI — Intelligent Job Matching, Embeddings & Semantic Search (Step 5)

## 1. Key Concepts

| Search Type | How It Works | Strengths |
| --- | --- | --- |
| **Keyword Search** | Matches exact words (`ILIKE` / SQL filters) | Fast, exact for titles/companies/specific terms |
| **Embeddings** | Dense float vectors (`gemini-embedding-001`, 768 dims) representing text meaning | Captures synonyms and context (`"Freshers Python internship"` ≈ `"Entry-level backend trainee"`) |
| **Vector Similarity** | Cosine distance (`<=>` in pgvector) between query and job vectors | Finds conceptually similar roles even without identical keywords |
| **Semantic Search** | Generates query embedding → retrieves top-K nearest job vectors via pgvector HNSW | Understands natural-language intent |
| **Hybrid Search** | Combines vector similarity with structured rules (skills, experience, education, preferences) | Best balance of meaning, precision, and explainability |

## 2. pgvector Setup

### Option A — Docker Compose (recommended)
`backend/docker-compose.yml` uses `pgvector/pgvector:pg16`, which includes the `vector` extension pre-installed:

```powershell
cd d:\careerpilot-ai\backend
docker compose up -d
```

### Option B — Local PostgreSQL 18 (Windows)
If using a local PostgreSQL installation without `pgvector`, install the matching `pgvector` extension binary for PostgreSQL 18 (`vector.dll`, `vector.control`, and `vector--*.sql` under PostgreSQL `lib/` and `share/extension/`), or run PostgreSQL via the provided Docker Compose file. Then run:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

## 3. Gemini Embedding Configuration (`backend/.env`)

```env
GEMINI_EMBEDDING_MODEL=gemini-embedding-001
GEMINI_EMBEDDING_DIMENSIONS=768
RESUME_EMBEDDING_TASK_TYPE=RETRIEVAL_DOCUMENT
JOB_EMBEDDING_TASK_TYPE=RETRIEVAL_DOCUMENT
QUERY_EMBEDDING_TASK_TYPE=RETRIEVAL_QUERY
EMBEDDING_BATCH_SIZE=20
EMBEDDING_VERSION=v1.0
```

## 4. Hybrid Matching Formula (`scoring_version=hybrid-v1.0`)

All weights are configurable via `.env` and validated to sum to `1.0`:

```text
overall_score =
  (semantic_score   × 0.40) +
  (skill_score      × 0.30) +
  (experience_score × 0.15) +
  (education_score  × 0.05) +
  (preference_score × 0.10)
```

- **Semantic similarity (40%)**: Calibrated cosine similarity `[0, 1] → [0, 100]` between resume and job vectors.
- **Technical skills (30%)**: Weighted coverage (`80%` required + `20%` preferred) with conservative alias matching (e.g., `postgres`↔`postgresql`, `ts`↔`typescript`).
- **Experience (15%)**: Separates full-time roles from internships and academic projects.
- **Education (5%)**: Fair midpoint scoring when education info is absent.
- **Job preferences (10%)**: Optional location, employment type, and salary expectations.

## 5. Migrations, Seeding, Evaluation & Testing

```powershell
cd d:\careerpilot-ai\backend
.\.venv\Scripts\Activate.ps1

# Run all migrations (enables pgvector & creates jobs, embeddings, saved_jobs, job_matches)
alembic upgrade head

# Seed 5 clearly labeled synthetic sample jobs
python -m scripts.seed_sample_jobs

# Automated tests (mocked embeddings, zero paid API calls)
pytest -v

# Offline IR evaluation (Precision@5, Recall@5, MRR, NDCG@5, Skill Accuracy)
python -m app.ai.evaluations.matching_evaluation_runner --mode offline

# Live Gemini embeddings evaluation (requires real GEMINI_API_KEY)
python -m app.ai.evaluations.matching_evaluation_runner --mode live
```
