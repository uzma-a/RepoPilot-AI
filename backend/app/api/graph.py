from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db.models import CodeEdge, Snapshot
from app.db.session import get_engine

router = APIRouter()


@router.get("/repositories/{repository_id}/neighbors")
def neighbors(repository_id: int, symbol: str) -> dict:
    """Direct users and dependencies of a symbol. Not proof of completeness."""
    with Session(get_engine()) as db:
        snapshot = db.scalar(select(Snapshot.id).join(CodeEdge).where(Snapshot.repository_id == repository_id)
                             .order_by(Snapshot.id.desc()).limit(1))
        if snapshot is None:
            raise HTTPException(409, "No dependency graph yet. Index the repository again")
        query = select(CodeEdge).filter_by(snapshot_id=snapshot).order_by(CodeEdge.path, CodeEdge.line)

        def rows(*where) -> list[dict]:
            return [{"type": e.type, "path": e.path, "source": e.source, "target_path": e.target_path,
                     "target": e.target, "confidence": e.confidence, "line": e.line}
                    for e in db.scalars(query.where(*where).limit(100))]

        return {"used_by": rows(CodeEdge.target == symbol, CodeEdge.type != "imports"),
                "uses": rows(CodeEdge.source == symbol),
                "possibly_used_by": rows(CodeEdge.confidence == "unresolved",
                                         CodeEdge.target.endswith("." + symbol, autoescape=True))}
