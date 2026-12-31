from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db.models import CodeEdge, CodeSymbol, Snapshot, SourceFile
from app.db.session import get_engine
from app.graph.impact import TEST_PATH, changed_lines, dependents, route_of

router = APIRouter()


class Change(BaseModel):
    symbol: str | None = Field(None, max_length=300)
    path: str | None = Field(None, max_length=500)
    diff: str | None = Field(None, max_length=200_000)
    depth: int = Field(3, ge=1, le=5)


@router.post("/repositories/{repository_id}/impact")
def impact(repository_id: int, body: Change) -> dict:
    if not body.symbol and not body.diff:
        raise HTTPException(422, "Give a symbol name or a diff")
    with Session(get_engine()) as db:
        snapshot = db.scalar(select(Snapshot.id).join(SourceFile, SourceFile.snapshot_id == Snapshot.id)
                             .join(CodeSymbol, CodeSymbol.file_id == SourceFile.id)
                             .where(Snapshot.repository_id == repository_id).order_by(Snapshot.id.desc()).limit(1))
        if snapshot is None:
            raise HTTPException(409, "No dependency graph yet. Index the repository again")
        rows = db.execute(select(CodeSymbol, SourceFile.path).join(SourceFile, SourceFile.id == CodeSymbol.file_id)
                          .where(SourceFile.snapshot_id == snapshot)).all()
        contents = dict(db.execute(select(SourceFile.path, SourceFile.content).filter_by(snapshot_id=snapshot)).all())
        edges = db.scalars(select(CodeEdge).filter_by(snapshot_id=snapshot)).all()

        targets = []
        if body.diff:
            for path, lines in changed_lines(body.diff).items():
                for line in lines:  # the innermost symbol containing each changed line
                    holding = [s for s, p in rows if p == path and s.start_line <= line <= s.end_line]
                    if holding:
                        targets.append((path, min(holding, key=lambda s: s.end_line - s.start_line).qualified_name))
        else:
            targets = [(p, s.qualified_name) for s, p in rows
                       if s.qualified_name == body.symbol and body.path in (None, p)]
        targets = sorted(set(targets))
        if not targets:
            raise HTTPException(404, "No indexed symbol matches this change")

        users = dependents(edges, targets, body.depth)
        starts = {(p, s.qualified_name): s.start_line for s, p in rows}
        routes = []
        for path, name in targets + [(u["path"], u["symbol"]) for u in users]:
            if (path, name) in starts and (route := route_of(contents[path], starts[path, name])):
                routes.append({"route": route, "path": path, "symbol": name})
        names = {name.rsplit(".", 1)[-1] for _, name in targets}
        return {
            "changed": [{"path": p, "symbol": s} for p, s in targets],
            "direct": [u for u in users if u["depth"] == 1 and not TEST_PATH.search(u["path"])],
            "indirect": [u for u in users if u["depth"] > 1 and not TEST_PATH.search(u["path"])],
            "routes": routes,
            "tests": [u for u in users if TEST_PATH.search(u["path"])],
            "possible": [{"path": e.path, "symbol": e.source, "line": e.line, "call": e.target} for e in edges
                         if e.confidence == "unresolved" and e.target.rsplit(".", 1)[-1] in names][:50],
            "limitations": "Static analysis, not complete: dynamic calls, unresolved imports, HTTP calls "
                           "from tests or the frontend to routes, and router-level dependencies are not traced.",
        }
