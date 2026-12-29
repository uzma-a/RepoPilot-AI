# RepoPilot AI

Evidence-grounded code intelligence. Status: Phase 1 (skeleton) only; no indexing or retrieval yet.

## Run
    cp .env.example .env    # set POSTGRES_PASSWORD
    docker compose up --build
Open http://localhost:3000. Health: http://localhost:8000/api/v1/health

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
