from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.db.models import CodeChunk
from app.indexing import embedder, vectors
from app.indexing.chunking import Chunk


def index_chunks(db: Session, snapshot_id: int, chunks: list[tuple[int, Chunk]]) -> int:
    """Stores chunks and vectors. Returns how many vectors were reused."""
    hashes = [c.content_hash for _, c in chunks]
    previous = dict(db.execute(select(CodeChunk.content_hash, func.max(CodeChunk.id))
                               .where(CodeChunk.content_hash.in_(hashes))
                               .group_by(CodeChunk.content_hash)).all())
    stored = vectors.reusable(list(previous.values()))
    known = {h: stored[i] for h, i in previous.items() if i in stored}
    missing = {c.content_hash: c.text for _, c in chunks if c.content_hash not in known}
    reused = sum(h in known for h in hashes)
    if missing:
        known.update(zip(missing, embedder.embed(list(missing.values()))))
    rows = [CodeChunk(file_id=file_id, scheme=c.scheme, start_line=c.start_line, end_line=c.end_line,
                      symbol=c.symbol, content_hash=c.content_hash) for file_id, c in chunks]
    db.add_all(rows)
    db.flush()
    vectors.replace(snapshot_id, [(r.id, r.scheme, known[r.content_hash]) for r in rows])
    return reused
