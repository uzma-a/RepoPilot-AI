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

A question goes: dense search (test files excluded unless asked for), cross-encoder rerank, top 8 chunks to the model, then the server validates every cited evidence ID. File paths and line numbers come from the database, never from the model.

## Results
Retrieval only, top 8, on [full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template). The test questions and gold answers were fixed and committed before the run, and no setting was changed afterwards.

| Strategy | Test Recall@8 (18 q) | Test MRR | Dev Recall@8 (14 q) | Test latency |
| --- | --- | --- | --- | --- |
| Fixed chunks + dense (baseline) | 0.681 | 0.590 | 0.679 | 37 ms |
| AST chunks + dense | 0.833 | 0.780 | 0.643 | 36 ms |
| BM25 | 0.389 | 0.303 | 0.464 | 5 ms |
| Hybrid (RRF) | 0.792 | 0.550 | 0.500 | 70 ms |
| Dense, test files excluded | 0.889 | 0.886 | 0.679 | 76 ms |
| **Dense + rerank, tests excluded (used in chat)** | **0.861** | **0.847** | 0.786 | 1.9 s |
| Same with graph expansion | 0.917 | 0.847 | 0.750 | 2.7 s |

**Findings**
- AST chunking beat the fixed-size baseline on the held-out set in both Recall@8 and MRR.
- BM25 and hybrid never beat the matching dense setup.
- Reranking helped on the dev set but **not** on the test set, where plain dense with tests excluded scored higher and was far faster. The chat setting was chosen on dev data and has not been changed to fit the test set.
- Graph expansion had the highest test recall but had lowered it on dev. Each gap is about one question, so the effect is unproven.

**Limits of this evaluation:** one repository and few questions; questions were written with AI help after the system was built, then checked by hand; any overlap with a gold line counts as a hit; answer faithfulness and citation accuracy are not yet measured.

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