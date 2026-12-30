# RepoPilot AI

Evidence-grounded code intelligence. Status: repository ingestion works; symbols are parsed; search and cited answers work. Answers send code excerpts to Gemini, so use public repositories only.

## Run
    cp .env.example .env    # set POSTGRES_PASSWORD
    docker compose up --build
Open http://localhost:3000. Health: http://localhost:8000/api/v1/health

## Index a repository
    curl -X POST localhost:8000/api/v1/repositories -H "Content-Type: application/json" \
      -d '{"url":"https://github.com/fastapi/full-stack-fastapi-template"}'
    curl localhost:8000/api/v1/jobs/1

There is no sign-in or rate limit yet, so do not expose port 8000 or 3000.

## Test
Needs a disposable PostgreSQL database: **the migration test drops all tables**.

    cd backend && pip install -r requirements.txt
    DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/testdb python -m pytest

## Components
- API: typed HTTP boundary; `/health` reports each dependency.
- PostgreSQL + Alembic: source of truth, with reversible, reviewed schema changes.
- Qdrant: vector store (used from Phase 3).
- Next.js: proxies `/api` to the backend, so the browser sees one origin.
  The backend address is fixed at build time (`BACKEND_URL`).

## Parser limits
Syntax only: names are not resolved yet. Functions wrapped in a call (`memo(...)`, `forwardRef(...)`) are not listed as symbols.
