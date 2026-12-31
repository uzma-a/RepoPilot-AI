from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from app.db.models import CodeSymbol, IndexingJob, Repository, Snapshot, SourceFile
from app.db.session import get_engine
from app.ingestion.urls import IngestError, parse_repo_url

router = APIRouter()


class AddRepository(BaseModel):
    url: str = Field(max_length=300)


class JobOut(BaseModel):
    job_id: int
    repository_id: int
    status: str
    stage: str | None
    progress: int
    error: str | None
    snapshot_id: int | None


def out(j: IndexingJob) -> JobOut:
    return JobOut(job_id=j.id, repository_id=j.repository_id, status=j.status, stage=j.stage,
                  progress=j.progress, error=j.error, snapshot_id=j.snapshot_id)


@router.get("/repositories")
def list_repositories() -> list[dict]:
    with Session(get_engine()) as db:
        result = []
        for repo in db.scalars(select(Repository).order_by(Repository.id)):
            stats = db.scalar(select(Snapshot.stats).filter_by(repository_id=repo.id)
                              .order_by(Snapshot.id.desc()).limit(1)) or {}
            result.append({"id": repo.id, "name": f"{repo.owner}/{repo.name}", **{
                k: stats.get(k) for k in ("files", "symbols", "languages")}})
        return result


@router.post("/repositories", status_code=202, response_model=JobOut)
def add_repository(body: AddRepository) -> JobOut:
    try:
        owner, name = parse_repo_url(body.url)
    except IngestError as exc:
        raise HTTPException(422, str(exc))
    url = f"https://github.com/{owner}/{name}"
    with Session(get_engine()) as db:
        db.execute(insert(Repository).values(owner=owner, name=name, url=url, default_branch="",
                                             is_demo=False).on_conflict_do_nothing())
        # The row lock stops two requests from queuing the same work
        repo = db.scalar(select(Repository).filter_by(url=url).with_for_update())
        job = db.scalar(select(IndexingJob).where(
            IndexingJob.repository_id == repo.id, IndexingJob.status.in_(["queued", "running"])))
        if not job:
            job = IndexingJob(repository_id=repo.id)
            db.add(job)
        db.commit()
        return out(job)


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: int) -> JobOut:
    with Session(get_engine()) as db:
        job = db.get(IndexingJob, job_id)
        if not job:
            raise HTTPException(404, "Job not found")
        return out(job)


@router.post("/jobs/{job_id}/retry", response_model=JobOut)
def retry_job(job_id: int) -> JobOut:
    with Session(get_engine()) as db:
        job = db.get(IndexingJob, job_id, with_for_update=True)
        if not job or job.status != "failed":
            raise HTTPException(409, "Only failed jobs can be retried")
        job.status, job.attempts, job.error, job.progress = "queued", 0, None, 0
        db.commit()
        return out(job)


class SymbolOut(BaseModel):
    path: str
    kind: str
    qualified_name: str
    signature: str
    start_line: int
    end_line: int


@router.get("/repositories/{repository_id}/symbols", response_model=list[SymbolOut])
def search_symbols(repository_id: int, q: str = "") -> list[SymbolOut]:
    with Session(get_engine()) as db:
        latest = db.scalar(select(Snapshot.id).filter_by(repository_id=repository_id)
                           .order_by(Snapshot.id.desc()).limit(1))
        if latest is None:
            raise HTTPException(404, "Repository has not been indexed")
        rows = db.execute(select(SourceFile.path, CodeSymbol).join(CodeSymbol, CodeSymbol.file_id == SourceFile.id)
                          .where(SourceFile.snapshot_id == latest,
                                 CodeSymbol.qualified_name.icontains(q, autoescape=True))
                          .order_by(SourceFile.path, CodeSymbol.start_line).limit(100))
        return [SymbolOut(path=path, kind=s.kind, qualified_name=s.qualified_name, signature=s.signature,
                          start_line=s.start_line, end_line=s.end_line) for path, s in rows]
