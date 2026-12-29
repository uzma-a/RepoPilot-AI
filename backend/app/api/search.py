from typing import Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db.models import CodeChunk, Snapshot, SourceFile
from app.db.session import get_engine
from app.indexing import embedder, vectors
from app.retrieval import bm25

router = APIRouter()


class Query(BaseModel):
    query: str = Field(min_length=3, max_length=1000)
    scheme: Literal["ast", "fixed"] = "ast"
    mode: Literal["dense", "bm25"] = "dense"
    limit: int = Field(5, ge=1, le=20)


class Hit(BaseModel):
    path: str
    start_line: int
    end_line: int
    symbol: str
    score: float
    snippet: str


@router.post("/repositories/{repository_id}/search", response_model=list[Hit])
def search(repository_id: int, body: Query) -> list[Hit]:
    """Dense or BM25 retrieval. Fusion comes next."""
    with Session(get_engine()) as db:
        # Latest snapshot that has chunks: older ones stay searchable while a new one builds
        snapshot = db.scalar(select(Snapshot.id).join(SourceFile, SourceFile.snapshot_id == Snapshot.id)
                             .join(CodeChunk, CodeChunk.file_id == SourceFile.id)
                             .where(Snapshot.repository_id == repository_id)
                             .order_by(Snapshot.id.desc()).limit(1))
        if snapshot is None:
            raise HTTPException(409, "No search index yet. Wait for the indexing job to finish")
        if body.mode == "bm25":
            hits = bm25.search(body.query, snapshot, body.scheme, body.limit)
        else:
            vector = embedder.embed([embedder.QUERY_PREFIX + body.query])[0]
            hits = vectors.search(vector, snapshot, body.scheme, body.limit)
        rows = {c.id: (c, f) for c, f in db.execute(select(CodeChunk, SourceFile).join(
            SourceFile, SourceFile.id == CodeChunk.file_id).where(CodeChunk.id.in_([i for i, _ in hits])))}
        result = []
        for chunk_id, score in hits:
            if chunk_id in rows:
                c, f = rows[chunk_id]
                text = "\n".join(f.content.split("\n")[c.start_line - 1:c.end_line])
                result.append(Hit(path=f.path, start_line=c.start_line, end_line=c.end_line,
                                  symbol=c.symbol, score=score, snippet=text[:400]))
        return result
