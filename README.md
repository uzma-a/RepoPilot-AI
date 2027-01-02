# RepoPilot AI

Ask questions about an unfamiliar codebase and get answers backed by file and line citations, or see what a change to a function could affect.

![Cited answer](docs/images/answer.png)
![Change impact](docs/images/impact.png)

## Features
- **Repository indexing:** safe shallow clone, secret and vendor filtering, Tree-sitter parsing for Python and JavaScript/TypeScript, AST-aware chunks.
- **Cited answers:** claims are marked *confirmed* or *hypothesis*; claims without valid evidence are dropped, and the app says when evidence is insufficient.
- **Change impact:** direct and indirect users of a symbol and affected FastAPI routes, including `Depends()` chains.
- **Measured retrieval:** dense, BM25, hybrid (RRF), reranking and graph expansion compared on the same questions.

## Architecture
```mermaid
flowchart LR
  UI[Next.js dashboard] --> API[FastAPI]
  API --> PG[(PostgreSQL)]
  PG --> W[Indexing worker]
  W --> GH[GitHub]
  W --> P[Tree-sitter parse, chunk, graph]
  P --> PG
  P --> Q[(Qdrant)]
  API --> R[Retrieval: dense, BM25, reranker]
  R --> Q
  R --> PG
  API --> LLM[Gemini via provider interface]
```

A question goes: dense search (test files excluded unless asked for), top 8 chunks to the model, then the server validates every cited evidence ID. File paths and line numbers come from the database, never from the model.

## Results
Retrieval only, top 8, on [full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template). Two held-out sets of 18 answerable questions each were fixed and committed before they were run. A separate 14-question dev set was used for tuning.

| Strategy | Test 1 Recall@8 | Test 2 Recall@8 | Mean of tests | Mean MRR |
| --- | --- | --- | --- | --- |
| Fixed chunks + dense (baseline) | 0.681 | 0.417 | 0.549 | 0.493 |
| AST chunks + dense | 0.833 | 0.722 | 0.778 | 0.688 |
| BM25 | 0.389 | 0.444 | 0.417 | 0.268 |
| Hybrid (RRF) | 0.792 | 0.667 | 0.730 | 0.504 |
| **Dense, test files excluded (used in chat)** | 0.889 | 0.778 | **0.833** | **0.793** |
| Dense + rerank, tests excluded | 0.861 | 0.694 | 0.778 | 0.634 |
| Graph expansion (with rerank) | 0.917 | 0.694 | 0.806 | 0.634 |

**Findings**
- AST chunking beat fixed-size chunks on both held-out sets.
- Hybrid search did not beat dense.
- Reranking helped on the dev set but hurt on both test sets, so it was removed from chat. Because that choice used the test results, the chat row is no longer an unbiased estimate.
- Graph expansion added no consistent gain.

**Limits:** one repository; questions written with AI help after the system was built, then checked by hand; any overlap with a gold line counts as a hit.

## Run it
Needs Docker and a [Gemini API key](https://aistudio.google.com/).

    cp .env.example .env      # set POSTGRES_PASSWORD and GEMINI_API_KEY
    docker compose up --build

Open http://localhost:3000 and add a public GitHub repository. API docs: http://localhost:8000/docs. The first run downloads the embedding and reranker models.

Evaluate (the repository must be indexed at the commit in the dataset):

    docker compose exec api python -c "from app.evaluation import run; run.K=8; run.main(1)"

## Security
Repository code is never executed. It is treated as untrusted data, and the model has no tools. Answers send code excerpts to Gemini, so index public repositories only.

## Limitations
- **No sign-in or rate limiting yet:** run it locally; do not expose it to the internet.
- The graph is static: dynamic calls, router-level dependencies and HTTP calls from tests or the frontend are not traced, and app-level route prefixes are not shown.
- Python and JavaScript/TypeScript only. Functions wrapped in `memo(...)` or `forwardRef(...)` are not listed.

## Tests
CI runs the backend tests against PostgreSQL and builds the frontend. The migration test **drops all tables**, so point `DATABASE_URL` at a disposable database.