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
Recall@8 on 14 questions about [full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template).

| Strategy | Recall@8 | MRR | Avg latency |
| --- | --- | --- | --- |
| Fixed chunks + dense (baseline) | 0.679 | 0.231 | 32 ms |
| AST chunks + dense | 0.643 | 0.431 | 32 ms |
| Hybrid (RRF) | 0.500 | 0.326 | 70 ms |
| Dense, test files excluded | 0.679 | 0.524 | 72 ms |
| **Dense + rerank, tests excluded (used in chat)** | **0.786** | **0.588** | 2.0 s |
| Same with graph expansion | 0.750 | 0.588 | 2.7 s |

**Read these with care.** This is a small *development* set that was also used for tuning, so the numbers are optimistic. A held-out set is still to be done. The gold answers contain no test files, which favours excluding them. Answer quality (faithfulness, citation accuracy) has not been measured. Latency is from a laptop CPU.

What the experiments showed: AST chunking improved ranking (MRR) but not Recall@8 over the baseline; hybrid search did not beat dense; graph expansion did not help on this set.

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