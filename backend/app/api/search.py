import re
from typing import Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db.models import CodeChunk, Snapshot, SourceFile
from app.db.session import get_engine
from app.indexing import embedder, vectors
from app.retrieval import bm25, rerank
from app.retrieval.expand import expand
from app.retrieval.fusion import rrf

router = APIRouter()
TEST_PATH = re.compile(r"(^|/)tests?/|(^|/)test_|\.(spec|test)\.")


class Query(BaseModel):
    query: str = Field(min_length=3, max_length=1000)
    scheme: Literal["ast", "fixed"] = "ast"
    mode: Literal["dense", "bm25", "hybrid"] = "dense"  # best recall on the dev set
    include_tests: bool = True
    graph: bool = False  # add graph neighbors of the best hits (AST chunks only)
    rerank: bool = False
    limit: int = Field(5, ge=1, le=20)


class Hit(BaseModel):
    path: str
    start_line: int
    end_line: int
    symbol: str
    score: float
    snippet: str
    text: str = Field(exclude=True)  # full chunk, for answer generation only


@router.post("/repositories/{repository_id}/search", response_model=list[Hit])
def search(repository_id: int, body: Query) -> list[Hit]:
    """Dense, BM25 or RRF hybrid retrieval, with optional reranking."""
    with Session(get_engine()) as db:
        # Latest snapshot that has chunks: older ones stay searchable while a new one builds
        snapshot = db.scalar(select(Snapshot.id).join(SourceFile, SourceFile.snapshot_id == Snapshot.id)
                             .join(CodeChunk, CodeChunk.file_id == SourceFile.id)
                             .where(Snapshot.repository_id == repository_id)
                             .order_by(Snapshot.id.desc()).limit(1))
        if snapshot is None:
            raise HTTPException(409, "No search index yet. Wait for the indexing job to finish")
        # Fusion and reranking need more candidates than are finally returned
        pool = 30 if body.mode == "hybrid" or body.rerank or body.graph else body.limit

        skip: set[int] = set()
        if not body.include_tests:
            paths = db.execute(select(CodeChunk.id, SourceFile.path).join(
                SourceFile, SourceFile.id == CodeChunk.file_id).where(SourceFile.snapshot_id == snapshot))
            skip = {i for i, path in paths if TEST_PATH.search(path)}
        fetch = pool * 4 if skip else pool  # so enough results survive the filter

        def keep(found: list[tuple[int, float]]) -> list[tuple[int, float]]:
            return [(i, s) for i, s in found if i not in skip][:pool]

        def dense() -> list[tuple[int, float]]:
            vector = embedder.embed([embedder.QUERY_PREFIX + body.query])[0]
            return keep(vectors.search(vector, snapshot, body.scheme, fetch))

        def lexical() -> list[tuple[int, float]]:
            return keep(bm25.search(body.query, snapshot, body.scheme, fetch))

        if body.mode == "hybrid":
            hits = rrf([[i for i, _ in dense()], [i for i, _ in lexical()]])[:pool]
        else:
            hits = dense() if body.mode == "dense" else lexical()
        rows = {c.id: (c, f) for c, f in db.execute(select(CodeChunk, SourceFile).join(
            SourceFile, SourceFile.id == CodeChunk.file_id).where(CodeChunk.id.in_([i for i, _ in hits])))}
        result = []
        hits = [(i, s) for i, s in hits if i in rows]
        if body.rerank and hits:
            passages = []
            for i, _ in hits:
                c, f = rows[i]
                body_text = "\n".join(f.content.split("\n")[c.start_line - 1:c.end_line])
                passages.append(f"{f.path} {c.symbol}\n{body_text}" if c.scheme == "ast" else body_text)
            scores = rerank.score(body.query, passages)
            hits = sorted(zip([i for i, _ in hits], scores), key=lambda x: -x[1])
        if body.graph and body.scheme == "ast":
            hits = expand(db, snapshot, body.query, hits, rows, skip, body.limit)
        for chunk_id, score in hits[:body.limit]:
            c, f = rows[chunk_id]
            text = "\n".join(f.content.split("\n")[c.start_line - 1:c.end_line])
            result.append(Hit(path=f.path, start_line=c.start_line, end_line=c.end_line,
                              symbol=c.symbol, score=score, snippet=text[:400], text=text))
        return result
