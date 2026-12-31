from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.search import Query, search
from app.db.models import Repository, Snapshot
from app.db.session import get_engine
from app.generation.answer import SCHEMA, SYSTEM, build_prompt, validate
from app.llm import provider

router = APIRouter()


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    include_tests: bool | None = None  # None: only when the question mentions tests


@router.post("/repositories/{repository_id}/chat")
def chat(repository_id: int, body: Question) -> dict:
    tests = body.include_tests if body.include_tests is not None else "test" in body.question.lower()
    hits = search(repository_id, Query(query=body.question, limit=8, include_tests=tests, rerank=True))
    evidence = {f"E{n}": {"path": h.path, "start_line": h.start_line, "end_line": h.end_line,
                          "code": h.text} for n, h in enumerate(hits, start=1)}
    with Session(get_engine()) as db:
        url = db.get(Repository, repository_id).url
        commit = db.scalar(select(Snapshot.commit_sha).filter_by(repository_id=repository_id)
                           .order_by(Snapshot.id.desc()).limit(1))
    try:
        output, usage = provider.generate_json(SYSTEM, build_prompt(body.question, evidence), SCHEMA)
    except provider.LLMError as exc:
        raise HTTPException(503, str(exc))
    result = validate(output, set(evidence))
    # Paths and line numbers come from our database, never from the model
    sources = {key: {"path": e["path"], "start_line": e["start_line"], "end_line": e["end_line"], "code": e["code"],
                     "url": f"{url}/blob/{commit}/{e['path']}#L{e['start_line']}-L{e['end_line']}"}
               for key, e in evidence.items()}
    return {**result, "sources": sources, "commit": commit, "usage": usage}
