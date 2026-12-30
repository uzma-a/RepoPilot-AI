import logging
import tempfile
import time
from datetime import timedelta
from pathlib import Path
from sqlalchemy import func, or_, and_, select
from sqlalchemy.orm import Session
from app.db.models import CodeEdge, CodeSymbol, IndexingJob, Repository, Snapshot, SourceFile
from app.db.session import get_engine
from app.graph.resolve import build
from app.indexing.chunking import chunk_file
from app.indexing.index import index_chunks
from app.ingestion import filters, git
from app.ingestion.urls import IngestError
from app.parsers.extract import parse

log = logging.getLogger(__name__)
PIPELINE_VERSION, MAX_ATTEMPTS = "4", 3


def claim(db: Session) -> int | None:
    stale = and_(IndexingJob.status == "running", IndexingJob.locked_at < func.now() - timedelta(minutes=15))
    job = db.scalar(select(IndexingJob).where(or_(IndexingJob.status == "queued", stale))
                    .order_by(IndexingJob.id).limit(1).with_for_update(skip_locked=True))
    if not job:
        return None
    if job.attempts >= MAX_ATTEMPTS:
        job.status, job.error = "failed", "Indexing stopped repeatedly"
        db.commit()
        return None
    job.status, job.stage, job.locked_at = "running", "cloning", func.now()
    job.attempts += 1
    db.commit()
    return job.id


def set_stage(job_id: int, stage: str, progress: int) -> None:
    """Own transaction, so progress is visible while indexing is still uncommitted."""
    with Session(get_engine()) as db:
        job = db.get(IndexingJob, job_id)
        job.stage, job.progress, job.locked_at = stage, progress, func.now()
        db.commit()


def process(db: Session, job: IndexingJob) -> None:
    repo = db.get(Repository, job.repository_id)
    repo.default_branch = git.fetch_meta(repo.owner, repo.name)["default_branch"]
    with tempfile.TemporaryDirectory() as tmp:  # the clone is always deleted
        root = Path(tmp) / "repo"
        sha = git.clone(repo.owner, repo.name, root)
        snapshot = db.scalar(select(Snapshot).filter_by(
            repository_id=repo.id, commit_sha=sha, pipeline_version=PIPELINE_VERSION))
        if not snapshot:
            set_stage(job.id, "parsing", 25)
            files, stats = filters.collect_files(root)
            snapshot = Snapshot(repository_id=repo.id, commit_sha=sha, stats=stats,
                                pipeline_version=PIPELINE_VERSION, status="ingested")
            db.add(snapshot)
            db.flush()
            count = errors = 0
            chunks = []
            parsed = {}
            for f in files:
                symbols, refs, had_errors = parse(f["path"], f["content"])
                parsed[f["path"]] = (symbols, refs)
                row = SourceFile(snapshot_id=snapshot.id, parse_status="partial" if had_errors else "ok", **f)
                db.add(row)
                db.flush()
                db.add_all(CodeSymbol(file_id=row.id, **vars(s)) for s in symbols)
                count, errors = count + len(symbols), errors + had_errors
                chunks += [(row.id, c) for c in chunk_file(row.path, row.content, symbols)]
            edges = build(parsed)
            db.add_all(CodeEdge(snapshot_id=snapshot.id, **vars(e)) for e in edges)
            set_stage(job.id, "embedding", 50)
            reused = index_chunks(db, snapshot.id, chunks)
            snapshot.stats = {**stats, "symbols": count, "files_with_syntax_errors": errors,
                              "chunks": len(chunks), "edges": len(edges),
                              "unresolved_edges": sum(e.confidence == "unresolved" for e in edges), "vectors_reused": reused}
    job.snapshot_id, job.status, job.stage, job.progress = snapshot.id, "done", "ingested", 100
    db.commit()


def run_once() -> bool:
    with Session(get_engine()) as db:
        job_id = claim(db)
        if job_id is None:
            return False
        try:
            process(db, db.get(IndexingJob, job_id))
        except Exception as exc:
            db.rollback()
            log.exception("job %s failed", job_id)
            job = db.get(IndexingJob, job_id)
            permanent = isinstance(exc, IngestError)
            job.status = "failed" if permanent or job.attempts >= MAX_ATTEMPTS else "queued"
            job.error = str(exc) if permanent else "Temporary failure while indexing"
            db.commit()
            time.sleep(0 if permanent else 5)
        return True


if __name__ == "__main__":
    logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(name)s %(message)s")
    while True:
        try:
            if not run_once():
                time.sleep(2)
        except Exception:
            log.exception("worker loop error")
            time.sleep(5)
