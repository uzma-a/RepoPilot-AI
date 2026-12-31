"""Strategy C: give some result slots to graph neighbors of the best hits."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db.models import CodeChunk, CodeEdge, SourceFile
from app.retrieval import rerank

Key = tuple[str, str]  # path, symbol


def neighbor_keys(edges, seeds: set[Key]) -> set[Key]:
    """One hop both ways over calls, dependencies and inheritance. Unresolved edges are ignored."""
    found: set[Key] = set()
    for e in edges:
        if e.type == "imports" or not e.target_path or not e.source:
            continue
        source, target = (e.path, e.source), (e.target_path, e.target)
        if source in seeds:
            found.add(target)
        if target in seeds:
            found.add(source)
    return found - seeds


def expand(db: Session, snapshot: int, query: str, hits: list, rows: dict, skip: set[int], limit: int) -> list:
    """Same result count as without the graph, so comparisons stay fair."""
    reserve = max(1, limit // 4)
    seeds = hits[: limit - reserve]
    keys = neighbor_keys(db.scalars(select(CodeEdge).filter_by(snapshot_id=snapshot)),
                         {(rows[i][1].path, rows[i][0].symbol) for i, _ in seeds if rows[i][0].symbol})
    used, candidates = {i for i, _ in seeds} | skip, {}
    for chunk, file in db.execute(select(CodeChunk, SourceFile).join(SourceFile, SourceFile.id == CodeChunk.file_id)
                                  .where(SourceFile.snapshot_id == snapshot, CodeChunk.scheme == "ast")
                                  .order_by(CodeChunk.id)):
        key = (file.path, chunk.symbol)
        if key in keys and chunk.id not in used and key not in candidates:
            candidates[key] = (chunk, file)
    added = []
    if candidates:
        passages = [f"{f.path} {c.symbol}\n" + "\n".join(f.content.split("\n")[c.start_line - 1:c.end_line])
                    for c, f in candidates.values()]
        ranked = sorted(zip(candidates.values(), rerank.score(query, passages)), key=lambda x: -x[1])
        for (chunk, file), score in ranked[:reserve]:
            rows[chunk.id] = (chunk, file)
            added.append((chunk.id, score))
    rest = [h for h in hits[len(seeds):] if h[0] not in {i for i, _ in added}]
    return (seeds + added + rest)[:limit]
